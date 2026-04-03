from __future__ import annotations

"""Dich vu huan luyen trung tam.

File nay quan ly:
- queue training run trong DB
- event log va artifact cho tung run
- worker loop de pick run queued
- pipeline audit -> split -> train -> evaluate -> promote
"""

import json
import math
import os
import shutil
import statistics
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from PIL import Image, UnidentifiedImageError
from sqlalchemy.orm import Session
from ultralytics import YOLO

from app.core.config import cai_dat
from app.db.session import SessionLocal
from app.models.dataset import DatasetContribution
from app.models.feedback import Feedback
from app.models.setting import SystemSetting
from app.models.training import TrainingArtifact, TrainingEvent, TrainingRun
from app.services.settings_service import settings_service
from app.utils.data_utils import (
    canonicalize_class_label,
    ensure_directories,
    ensure_mapping_entry,
    fingerprint_file,
    iter_image_files,
    label_to_display_name,
    load_disease_mapping,
    save_disease_mapping,
)
from app.utils.observability import structured_log
from app.utils.time_utils import ensure_utc, utc_now
from app.utils.torch_compat import enable_torch_checkpoint_compat

enable_torch_checkpoint_compat()

MODEL_DIR = cai_dat.MODEL_DIR
FINAL_MODEL_PATH = cai_dat.TRAINED_MODEL_PATH
INCREMENTAL_MODEL_PATH = cai_dat.INCREMENTAL_MODEL_PATH
PREPARED_DATASET_DIR = cai_dat.PREPARED_DATASET_DIR
PREPARED_TRAIN_DIR = PREPARED_DATASET_DIR / "train"
PREPARED_VAL_DIR = PREPARED_DATASET_DIR / "val"
PREPARED_TEST_DIR = PREPARED_DATASET_DIR / "test"
MANIFEST_PATH = cai_dat.SPLIT_MANIFEST_PATH
AUDIT_REPORT_PATH = cai_dat.DATA_AUDIT_REPORT_PATH
TRAINING_REPORT_PATH = cai_dat.TRAINING_REPORT_PATH
RAW_DATA_SOURCES = (
    ("base_train", cai_dat.BASE_TRAIN_DIR),
    ("community_train", cai_dat.COMMUNITY_TRAIN_DIR),
    ("community_val", cai_dat.COMMUNITY_VAL_DIR),
)
ACTIVE_RUN_STATUSES = {"queued", "running", "cancel_requested"}


def normalize_filename(filename: str) -> str:
    safe = filename.replace(" ", "_")
    safe = "".join(char for char in safe if char.isalnum() or char in {"_", "-", "."})
    return safe or "image.jpg"


class TrainingService:
    def __init__(self) -> None:
        self.log_callback = None

    def set_log_callback(self, callback) -> None:
        self.log_callback = callback

    @property
    def is_training(self) -> bool:
        db = SessionLocal()
        try:
            return self.get_active_run(db) is not None
        finally:
            db.close()

    def log(
        self,
        message: str,
        *,
        db: Session | None = None,
        run: TrainingRun | None = None,
        level: str = "info",
    ) -> None:
        print(message)
        if self.log_callback:
            self.log_callback(message)
        if db is not None and run is not None:
            db.add(TrainingEvent(run_id=run.id, level=level, message=message))
            db.commit()

    def get_latest_report(self) -> dict[str, Any] | None:
        if not TRAINING_REPORT_PATH.exists():
            return None
        try:
            with open(TRAINING_REPORT_PATH, "r", encoding="utf-8") as file_obj:
                return json.load(file_obj)
        except Exception:
            return None

    def get_latest_run(self, db: Session) -> TrainingRun | None:
        return db.query(TrainingRun).order_by(TrainingRun.id.desc()).first()

    def get_active_run(self, db: Session) -> TrainingRun | None:
        return (
            db.query(TrainingRun)
            .filter(TrainingRun.status.in_(ACTIVE_RUN_STATUSES))
            .order_by(TrainingRun.id.desc())
            .first()
        )

    def get_recent_logs(self, db: Session, run: TrainingRun | None, limit: int = 100) -> list[str]:
        if run is None:
            return []
        events = (
            db.query(TrainingEvent)
            .filter(TrainingEvent.run_id == run.id)
            .order_by(TrainingEvent.id.asc())
            .limit(limit)
            .all()
        )
        return [event.message for event in events]

    def get_last_success_at(self, db: Session) -> datetime | None:
        settings = settings_service.get_or_create(db)
        if settings.last_trained_at:
            return settings.last_trained_at
        last_completed = (
            db.query(TrainingRun)
            .filter(TrainingRun.status == "completed", TrainingRun.completed_at.is_not(None))
            .order_by(TrainingRun.completed_at.desc())
            .first()
        )
        return last_completed.completed_at if last_completed else None

    def get_next_run_at(self, db: Session) -> datetime | None:
        effective_settings = settings_service.get_effective(db)
        if not effective_settings.auto_train_enabled:
            return None
        last_success_at = ensure_utc(self.get_last_success_at(db))
        if last_success_at is None:
            return utc_now()
        return last_success_at + timedelta(hours=effective_settings.training_interval_hours)

    def enqueue_training(
        self,
        db: Session,
        *,
        trigger_source: str,
        requested_by_user_id: int | None = None,
        epochs: int | None = None,
        batch_size: int | None = None,
    ) -> TrainingRun | None:
        if self.get_active_run(db) is not None:
            return None

        effective_settings = settings_service.get_effective(db)
        run = TrainingRun(
            status="queued",
            trigger_source=trigger_source,
            requested_by_user_id=requested_by_user_id,
            progress=0.0,
            current_stage="queued",
            summary="Đang chờ worker nhận job huấn luyện.",
            epochs=epochs or effective_settings.epochs,
            batch_size=batch_size or effective_settings.batch_size,
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        self.log(
            f"[Queue] Training run #{run.id} queued via {trigger_source}.",
            db=db,
            run=run,
        )
        structured_log(
            "training_run_queued",
            run_id=run.id,
            trigger_source=trigger_source,
            requested_by_user_id=requested_by_user_id,
            epochs=run.epochs,
            batch_size=run.batch_size,
        )
        return run

    def trigger_training(
        self,
        epochs: int | None = None,
        batch_size: int | None = None,
        manual: bool = False,
    ) -> bool:
        db = SessionLocal()
        try:
            return (
                self.enqueue_training(
                    db,
                    trigger_source="manual" if manual else "manual_api",
                    epochs=epochs,
                    batch_size=batch_size,
                )
                is not None
            )
        finally:
            db.close()

    def stop_training(self) -> bool:
        db = SessionLocal()
        try:
            return self.request_stop(db) is not None
        finally:
            db.close()

    def request_stop(self, db: Session) -> TrainingRun | None:
        run = self.get_active_run(db)
        if run is None:
            return None

        run.cancel_requested = True
        if run.status == "queued":
            run.status = "canceled"
            run.progress = 0.0
            run.current_stage = "canceled"
            run.summary = "Run bị hủy trước khi worker bắt đầu."
            run.completed_at = utc_now()
        else:
            run.status = "cancel_requested"
            run.summary = "Đã nhận yêu cầu dừng. Worker sẽ dừng an toàn."
        db.commit()
        db.refresh(run)
        self.log(f"[Queue] Stop requested for training run #{run.id}.", db=db, run=run)
        return run

    def claim_next_queued_run(self, db: Session) -> TrainingRun | None:
        run = (
            db.query(TrainingRun)
            .filter(TrainingRun.status == "queued")
            .order_by(TrainingRun.requested_at.asc(), TrainingRun.id.asc())
            .first()
        )
        if run is None:
            return None

        run.status = "running"
        run.started_at = utc_now()
        run.progress = 1.0
        run.current_stage = "starting"
        run.summary = "Worker đã nhận run và bắt đầu chuẩn bị dữ liệu."
        db.commit()
        db.refresh(run)
        self.log(f"[Worker] Claimed training run #{run.id}.", db=db, run=run)
        queue_lag_ms = None
        if run.requested_at and run.started_at:
            queue_lag_ms = int((run.started_at - run.requested_at).total_seconds() * 1000)
        structured_log("training_run_claimed", run_id=run.id, queue_lag_ms=queue_lag_ms)
        return run

    def ensure_auto_training_run(self, db: Session) -> TrainingRun | None:
        effective_settings = settings_service.get_effective(db)
        if not effective_settings.auto_train_enabled:
            return None
        if self.get_active_run(db) is not None:
            return None

        next_run_at = self.get_next_run_at(db)
        if next_run_at is None or ensure_utc(next_run_at) > utc_now():
            return None

        return self.enqueue_training(
            db,
            trigger_source="auto",
            epochs=effective_settings.epochs,
            batch_size=effective_settings.batch_size,
        )

    def update_run_progress(
        self,
        db: Session,
        run: TrainingRun,
        *,
        progress: float,
        stage: str,
        summary: str | None = None,
    ) -> TrainingRun:
        run.progress = max(0.0, min(float(progress), 100.0))
        run.current_stage = stage
        if summary is not None:
            run.summary = summary
        if run.status == "cancel_requested":
            pass
        elif run.status not in {"failed", "completed", "canceled"}:
            run.status = "running"
        db.commit()
        db.refresh(run)
        return run

    def finalize_run(
        self,
        db: Session,
        run: TrainingRun,
        *,
        status: str,
        progress: float,
        stage: str,
        summary: str,
        error_message: str | None = None,
        report_path: str | None = None,
        model_path: str | None = None,
    ) -> TrainingRun:
        run.status = status
        run.progress = max(0.0, min(float(progress), 100.0))
        run.current_stage = stage
        run.summary = summary
        run.error_message = error_message
        run.report_path = report_path
        run.model_path = model_path
        run.completed_at = utc_now()
        db.commit()
        db.refresh(run)
        return run

    def register_artifact(
        self,
        db: Session,
        run: TrainingRun,
        *,
        artifact_type: str,
        path: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        db.add(
            TrainingArtifact(
                run_id=run.id,
                artifact_type=artifact_type,
                path=path,
                metadata_json=json.dumps(metadata, ensure_ascii=False) if metadata else None,
            )
        )
        db.commit()

    def _is_stop_requested(self, run_id: int) -> bool:
        db = SessionLocal()
        try:
            run = db.query(TrainingRun).filter(TrainingRun.id == run_id).first()
            return bool(run and run.cancel_requested)
        finally:
            db.close()

    def _load_manifest(self) -> dict[str, Any]:
        if not MANIFEST_PATH.exists():
            return {"entries": {}}
        try:
            with open(MANIFEST_PATH, "r", encoding="utf-8") as file_obj:
                manifest = json.load(file_obj)
                if isinstance(manifest, dict):
                    manifest.setdefault("entries", {})
                    return manifest
        except Exception as error:
            print(f"[Data] Could not read split manifest: {error}")
        return {"entries": {}}

    def _save_json(self, path: Path, payload: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as file_obj:
            json.dump(payload, file_obj, ensure_ascii=False, indent=4)

    def _copy_or_link(self, source: Path, destination: Path) -> None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            destination.unlink()
        try:
            os.link(source, destination)
        except OSError:
            shutil.copy2(source, destination)

    def _preferred_record(self, current: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
        current_priority = current["priority"]
        candidate_priority = candidate["priority"]
        if candidate_priority > current_priority:
            return candidate
        if candidate_priority < current_priority:
            return current
        if str(candidate["source"]) > str(current["source"]):
            return candidate
        return current

    def _inspect_image(self, image_path: Path) -> dict[str, Any]:
        try:
            with Image.open(image_path) as image:
                image.verify()
            with Image.open(image_path) as image:
                width, height = image.size
                mode = image.mode
            return {
                "is_valid": True,
                "width": width,
                "height": height,
                "mode": mode,
            }
        except (UnidentifiedImageError, OSError, ValueError) as error:
            return {
                "is_valid": False,
                "error": str(error),
            }

    def _collect_source_records(self) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
        collected: dict[str, dict[str, Any]] = {}
        mapping = load_disease_mapping()
        mapping_changed = False
        broken_files: list[dict[str, str]] = []
        duplicate_groups: dict[str, list[dict[str, str]]] = defaultdict(list)
        conflicting_duplicates: list[dict[str, Any]] = []
        counts_by_source: dict[str, Counter[str]] = defaultdict(Counter)
        dimension_samples: dict[str, list[tuple[int, int]]] = defaultdict(list)

        for priority, (source_name, root_dir) in enumerate(RAW_DATA_SOURCES):
            if not root_dir.exists():
                continue

            for class_dir in sorted(path for path in root_dir.iterdir() if path.is_dir()):
                label = canonicalize_class_label(class_dir.name)
                if label == "unknown":
                    continue

                if label not in mapping:
                    ensure_mapping_entry(label, label_to_display_name(label), mapping=mapping)
                    mapping_changed = True

                for image_path in iter_image_files(class_dir):
                    inspection = self._inspect_image(image_path)
                    if not inspection["is_valid"]:
                        broken_files.append(
                            {
                                "source": source_name,
                                "label": label,
                                "path": str(image_path),
                                "error": inspection["error"],
                            }
                        )
                        continue

                    counts_by_source[source_name][label] += 1
                    dimension_samples[label].append((inspection["width"], inspection["height"]))
                    fingerprint = fingerprint_file(image_path)
                    candidate = {
                        "fingerprint": fingerprint,
                        "label": label,
                        "source": str(image_path.resolve()),
                        "source_name": image_path.name,
                        "dataset_source": source_name,
                        "priority": priority,
                        "width": inspection["width"],
                        "height": inspection["height"],
                    }
                    duplicate_groups[fingerprint].append(
                        {
                            "label": label,
                            "source": source_name,
                            "path": str(image_path),
                        }
                    )

                    current = collected.get(fingerprint)
                    if current is None:
                        collected[fingerprint] = candidate
                        continue

                    if current["label"] != candidate["label"]:
                        chosen = self._preferred_record(current, candidate)
                        dropped = current if chosen is candidate else candidate
                        conflicting_duplicates.append(
                            {
                                "fingerprint": fingerprint,
                                "kept_label": chosen["label"],
                                "kept_path": chosen["source"],
                                "dropped_label": dropped["label"],
                                "dropped_path": dropped["source"],
                            }
                        )
                        collected[fingerprint] = chosen
                        continue

                    collected[fingerprint] = self._preferred_record(current, candidate)

        if mapping_changed:
            save_disease_mapping(mapping)

        final_counts = Counter(record["label"] for record in collected.values())
        duplicate_count = sum(1 for items in duplicate_groups.values() if len(items) > 1)
        rare_classes = {
            label: count
            for label, count in final_counts.items()
            if count < cai_dat.MIN_TRAIN_SAMPLES_PER_CLASS
        }
        skew_ratio = (
            max(final_counts.values()) / min(final_counts.values())
            if len(final_counts) > 1 and min(final_counts.values())
            else None
        )
        dimensions_summary = {
            label: {
                "sample_count": len(sizes),
                "min_width": min(size[0] for size in sizes),
                "max_width": max(size[0] for size in sizes),
                "min_height": min(size[1] for size in sizes),
                "max_height": max(size[1] for size in sizes),
            }
            for label, sizes in dimension_samples.items()
            if sizes
        }

        audit_report = {
            "generated_at": utc_now().isoformat(),
            "unique_images": len(collected),
            "class_count": len(final_counts),
            "duplicate_groups": duplicate_count,
            "conflicting_duplicates": conflicting_duplicates,
            "broken_files": broken_files,
            "counts_by_label": dict(sorted(final_counts.items())),
            "counts_by_source": {
                source: dict(counter) for source, counter in counts_by_source.items()
            },
            "rare_classes": dict(sorted(rare_classes.items())),
            "imbalance_ratio": skew_ratio,
            "dimensions_summary": dimensions_summary,
        }
        self._save_json(AUDIT_REPORT_PATH, audit_report)
        return collected, audit_report

    def _calculate_split_targets(self, total: int) -> tuple[int, int]:
        target_test = 0
        if total >= cai_dat.MIN_SAMPLES_FOR_TEST_SPLIT:
            target_test = min(
                max(1, int(round(total * cai_dat.TRAIN_TEST_RATIO))),
                max(0, total - 2),
            )

        target_val = 0
        if total >= cai_dat.MIN_SAMPLES_FOR_VAL_SPLIT:
            max_val = max(0, total - target_test - 1)
            target_val = min(
                max(1, int(round(total * cai_dat.TRAIN_VAL_RATIO))),
                max_val,
            )

        return target_val, target_test

    def _assign_splits(
        self,
        records_by_label: dict[str, list[dict[str, Any]]],
        previous_entries: dict[str, dict[str, Any]],
    ) -> dict[str, dict[str, Any]]:
        assignments: dict[str, dict[str, Any]] = {}

        for label, records in records_by_label.items():
            sorted_records = sorted(records, key=lambda item: item["fingerprint"])
            total = len(sorted_records)
            target_val, target_test = self._calculate_split_targets(total)

            test_fingerprints: list[str] = []
            val_fingerprints: list[str] = []
            train_fingerprints: list[str] = []
            new_candidates: list[str] = []

            for record in sorted_records:
                previous = previous_entries.get(record["fingerprint"])
                if previous and previous.get("label") == label:
                    previous_split = previous.get("split")
                    if previous_split == "test":
                        test_fingerprints.append(record["fingerprint"])
                    elif previous_split == "val":
                        val_fingerprints.append(record["fingerprint"])
                    else:
                        train_fingerprints.append(record["fingerprint"])
                else:
                    new_candidates.append(record["fingerprint"])

            for fingerprint in new_candidates:
                if len(test_fingerprints) < target_test:
                    test_fingerprints.append(fingerprint)
                elif len(val_fingerprints) < target_val:
                    val_fingerprints.append(fingerprint)
                else:
                    train_fingerprints.append(fingerprint)

            while len(test_fingerprints) > target_test:
                train_fingerprints.append(test_fingerprints.pop())
            while len(val_fingerprints) > target_val:
                train_fingerprints.append(val_fingerprints.pop())

            while len(test_fingerprints) < target_test and len(train_fingerprints) > 1:
                test_fingerprints.append(train_fingerprints.pop(0))
            while len(val_fingerprints) < target_val and len(train_fingerprints) > 1:
                val_fingerprints.append(train_fingerprints.pop(0))

            while not train_fingerprints and test_fingerprints:
                train_fingerprints.append(test_fingerprints.pop())
            while not train_fingerprints and val_fingerprints:
                train_fingerprints.append(val_fingerprints.pop())

            for record in sorted_records:
                fingerprint = record["fingerprint"]
                if fingerprint in test_fingerprints:
                    split = "test"
                elif fingerprint in val_fingerprints:
                    split = "val"
                else:
                    split = "train"
                assignments[fingerprint] = {
                    "label": label,
                    "split": split,
                    "source": record["source"],
                    "source_name": record["source_name"],
                    "dataset_source": record["dataset_source"],
                    "width": record["width"],
                    "height": record["height"],
                }

        return assignments

    def _calculate_rebalance_target(self, train_counts: dict[str, int]) -> int:
        if not train_counts:
            return 0
        counts = sorted(train_counts.values())
        if cai_dat.REBALANCE_TARGET == "max":
            return max(counts)
        return max(cai_dat.MIN_TRAIN_SAMPLES_PER_CLASS, int(statistics.median(counts)))

    def _materialize_prepared_dataset(
        self,
        assignments: dict[str, dict[str, Any]],
    ) -> dict[str, dict[str, int]]:
        shutil.rmtree(PREPARED_DATASET_DIR, ignore_errors=True)
        PREPARED_TRAIN_DIR.mkdir(parents=True, exist_ok=True)
        PREPARED_VAL_DIR.mkdir(parents=True, exist_ok=True)
        PREPARED_TEST_DIR.mkdir(parents=True, exist_ok=True)

        summary: dict[str, dict[str, int]] = defaultdict(
            lambda: {"train": 0, "val": 0, "test": 0, "oversampled": 0}
        )
        train_files_by_label: dict[str, list[Path]] = defaultdict(list)
        all_labels = sorted({entry["label"] for entry in assignments.values()})

        for label in all_labels:
            (PREPARED_TRAIN_DIR / label).mkdir(parents=True, exist_ok=True)
            (PREPARED_VAL_DIR / label).mkdir(parents=True, exist_ok=True)
            (PREPARED_TEST_DIR / label).mkdir(parents=True, exist_ok=True)
            summary[label]

        for fingerprint, entry in assignments.items():
            source_path = Path(entry["source"])
            if not source_path.exists():
                continue

            split = entry["split"]
            label = entry["label"]
            summary[label][split] += 1
            if split == "train":
                destination_root = PREPARED_TRAIN_DIR
            elif split == "val":
                destination_root = PREPARED_VAL_DIR
            else:
                destination_root = PREPARED_TEST_DIR
            destination_name = f"{fingerprint[:16]}_{normalize_filename(entry['source_name'])}"
            destination_path = destination_root / label / destination_name
            self._copy_or_link(source_path, destination_path)
            if split == "train":
                train_files_by_label[label].append(destination_path)

        if cai_dat.ENABLE_REBALANCING and train_files_by_label:
            train_counts = {label: len(paths) for label, paths in train_files_by_label.items()}
            rebalance_target = self._calculate_rebalance_target(train_counts)
            for label, train_paths in train_files_by_label.items():
                current_count = len(train_paths)
                desired_count = min(
                    rebalance_target,
                    max(current_count, current_count * cai_dat.MAX_OVERSAMPLE_FACTOR),
                )
                oversample_needed = max(0, desired_count - current_count)
                if oversample_needed == 0 or current_count == 0:
                    continue

                for index in range(oversample_needed):
                    source_path = train_paths[index % current_count]
                    destination_path = source_path.with_name(
                        f"{source_path.stem}_rebalance_{index}{source_path.suffix}"
                    )
                    self._copy_or_link(source_path, destination_path)
                    summary[label]["train"] += 1
                    summary[label]["oversampled"] += 1

        return summary

    def prepare_training_dataset(self) -> dict[str, Any]:
        ensure_directories()
        previous_manifest = self._load_manifest()
        source_records, audit_report = self._collect_source_records()
        if not source_records:
            raise RuntimeError("Không tìm thấy ảnh hợp lệ để huấn luyện.")

        records_by_label: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for record in source_records.values():
            records_by_label[record["label"]].append(record)

        trainable_records_by_label: dict[str, list[dict[str, Any]]] = {}
        excluded_classes: dict[str, int] = {}
        minimum_samples = max(cai_dat.MIN_SAMPLES_FOR_TEST_SPLIT, 3)

        for label, records in records_by_label.items():
            if len(records) >= minimum_samples:
                trainable_records_by_label[label] = records
            else:
                excluded_classes[label] = len(records)

        if excluded_classes:
            audit_report["excluded_from_training"] = dict(sorted(excluded_classes.items()))
            self._save_json(AUDIT_REPORT_PATH, audit_report)

        active_classes = [label for label, records in trainable_records_by_label.items() if records]
        if len(active_classes) < 2:
            raise RuntimeError("Cần ít nhất 2 lớp khác nhau để huấn luyện.")

        assignments = self._assign_splits(
            trainable_records_by_label,
            previous_manifest.get("entries", {}),
        )
        summary = self._materialize_prepared_dataset(assignments)

        manifest = {
            "version": 2,
            "seed": cai_dat.TRAINING_SPLIT_SEED,
            "generated_at": utc_now().isoformat(),
            "entries": assignments,
            "summary": summary,
            "audit_report_path": str(AUDIT_REPORT_PATH),
        }
        self._save_json(MANIFEST_PATH, manifest)

        train_count = sum(class_stats["train"] for class_stats in summary.values())
        val_count = sum(class_stats["val"] for class_stats in summary.values())
        test_count = sum(class_stats["test"] for class_stats in summary.values())
        oversampled_count = sum(class_stats["oversampled"] for class_stats in summary.values())

        return {
            "classes": len(summary),
            "train_count": train_count,
            "val_count": val_count,
            "test_count": test_count,
            "oversampled_count": oversampled_count,
            "summary": summary,
            "audit_report": audit_report,
            "excluded_classes": excluded_classes,
            "assignments": assignments,
        }

    def _mark_review_items_trained(
        self,
        db: Session,
        run: TrainingRun,
        assignments: dict[str, dict[str, Any]],
    ) -> None:
        source_paths = {
            str(Path(entry["source"]).resolve())
            for entry in assignments.values()
            if entry.get("dataset_source", "").startswith("community_")
        }
        if not source_paths:
            return

        contributions = (
            db.query(DatasetContribution)
            .filter(
                DatasetContribution.status == "approved",
                DatasetContribution.approved_file_path.is_not(None),
            )
            .all()
        )
        trained_feedback_ids: set[int] = set()
        now = utc_now()
        for contribution in contributions:
            approved_path = contribution.approved_file_path
            if not approved_path:
                continue
            try:
                resolved = str(Path(approved_path).resolve())
            except Exception:
                resolved = approved_path
            if resolved not in source_paths:
                continue
            contribution.trained_run_id = run.id
            contribution.trained_at = now
            if contribution.feedback_id:
                trained_feedback_ids.add(contribution.feedback_id)

        if trained_feedback_ids:
            feedbacks = db.query(Feedback).filter(Feedback.id.in_(trained_feedback_ids)).all()
            for feedback in feedbacks:
                feedback.is_trained = True
                feedback.trained_run_id = run.id
                feedback.trained_at = now
        db.commit()

    def _select_training_weights(self) -> str:
        if FINAL_MODEL_PATH.exists():
            return str(FINAL_MODEL_PATH)
        if INCREMENTAL_MODEL_PATH.exists():
            return str(INCREMENTAL_MODEL_PATH)
        return cai_dat.YOLO_TRAIN_BASE_MODEL

    def _training_kwargs(self) -> dict[str, Any]:
        return {
            "imgsz": 224,
            "project": str(MODEL_DIR),
            "name": "incremental_run",
            "exist_ok": True,
            "verbose": True,
            "hsv_h": cai_dat.AUG_HSV_H,
            "hsv_s": cai_dat.AUG_HSV_S,
            "hsv_v": cai_dat.AUG_HSV_V,
            "degrees": cai_dat.AUG_DEGREES,
            "translate": cai_dat.AUG_TRANSLATE,
            "scale": cai_dat.AUG_SCALE,
            "shear": cai_dat.AUG_SHEAR,
            "fliplr": cai_dat.AUG_FLIPLR,
            "flipud": cai_dat.AUG_FLIPUD,
            "mixup": cai_dat.AUG_MIXUP,
            "erasing": cai_dat.AUG_ERASING,
        }

    def _evaluate_split(self, model: YOLO, split_dir: Path, labels: list[str]) -> dict[str, Any]:
        label_to_index = {label: index for index, label in enumerate(labels)}
        confusion = [[0 for _ in labels] for _ in labels]
        misclassified_samples: list[dict[str, Any]] = []
        total = 0
        correct = 0

        for label in labels:
            class_dir = split_dir / label
            for image_path in iter_image_files(class_dir):
                try:
                    with Image.open(image_path) as image:
                        results = model(image, verbose=False)
                    probs = results[0].probs
                    predicted_index = probs.top1 if probs is not None else None
                    predicted_confidence = float(probs.top1conf) if probs is not None else 0.0
                    if predicted_index is None:
                        continue
                    predicted_label = canonicalize_class_label(results[0].names[predicted_index])
                except Exception as error:
                    misclassified_samples.append(
                        {
                            "image": str(image_path),
                            "true_label": label,
                            "predicted_label": "error",
                            "confidence": 0.0,
                            "error": str(error),
                        }
                    )
                    continue

                true_index = label_to_index[label]
                predicted_target = predicted_label if predicted_label in label_to_index else label
                predicted_target_index = label_to_index[predicted_target]
                confusion[true_index][predicted_target_index] += 1
                total += 1
                if predicted_label == label:
                    correct += 1
                else:
                    misclassified_samples.append(
                        {
                            "image": str(image_path),
                            "true_label": label,
                            "predicted_label": predicted_label,
                            "confidence": predicted_confidence,
                        }
                    )

        per_class_metrics = []
        macro_precision = 0.0
        macro_recall = 0.0
        macro_f1 = 0.0
        valid_class_count = 0

        for index, label in enumerate(labels):
            tp = confusion[index][index]
            fn = sum(confusion[index]) - tp
            fp = sum(row[index] for row in confusion) - tp
            support = sum(confusion[index])
            if support == 0:
                continue
            precision = tp / (tp + fp) if (tp + fp) else 0.0
            recall = tp / (tp + fn) if (tp + fn) else 0.0
            f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
            macro_precision += precision
            macro_recall += recall
            macro_f1 += f1
            valid_class_count += 1
            per_class_metrics.append(
                {
                    "label": label,
                    "display_name": label_to_display_name(label),
                    "support": support,
                    "precision": round(precision, 6),
                    "recall": round(recall, 6),
                    "f1": round(f1, 6),
                }
            )

        if valid_class_count:
            macro_precision /= valid_class_count
            macro_recall /= valid_class_count
            macro_f1 /= valid_class_count

        return {
            "sample_count": total,
            "accuracy": round((correct / total) if total else 0.0, 6),
            "macro_precision": round(macro_precision, 6),
            "macro_recall": round(macro_recall, 6),
            "macro_f1": round(macro_f1, 6),
            "confusion_matrix": confusion,
            "labels": labels,
            "per_class_metrics": per_class_metrics,
            "misclassified_samples": misclassified_samples[:50],
        }

    def evaluate_model(self, model_path: Path, dataset_summary: dict[str, dict[str, int]]) -> dict[str, Any]:
        labels = sorted(dataset_summary.keys())
        model = YOLO(str(model_path))
        return {
            "model_path": str(model_path),
            "val": self._evaluate_split(model, PREPARED_VAL_DIR, labels),
            "test": self._evaluate_split(model, PREPARED_TEST_DIR, labels),
        }

    def _select_primary_holdout_split(self, evaluation: dict[str, Any]) -> str:
        return "test" if evaluation["test"]["sample_count"] > 0 else "val"

    def _extract_metric(self, evaluation: dict[str, Any], metric_name: str) -> float:
        split_name = self._select_primary_holdout_split(evaluation)
        return float(evaluation[split_name].get(metric_name, 0.0))

    def _should_promote(
        self,
        candidate_eval: dict[str, Any],
        current_eval: dict[str, Any] | None,
    ) -> tuple[bool, str]:
        promotion_metric = cai_dat.TRAINING_PROMOTION_METRIC
        candidate_score = self._extract_metric(candidate_eval, promotion_metric)
        if current_eval is None:
            return True, f"Không có production model, promote theo {promotion_metric}={candidate_score:.4f}"

        current_score = self._extract_metric(current_eval, promotion_metric)
        score_delta = candidate_score - current_score
        if score_delta > cai_dat.MODEL_PROMOTION_MIN_DELTA:
            return (
                True,
                f"Candidate tốt hơn production theo {promotion_metric}: {candidate_score:.4f} > {current_score:.4f}",
            )

        if math.isclose(score_delta, 0.0, abs_tol=cai_dat.MODEL_PROMOTION_MIN_DELTA):
            candidate_accuracy = self._extract_metric(candidate_eval, "accuracy")
            current_accuracy = self._extract_metric(current_eval, "accuracy")
            if candidate_accuracy >= current_accuracy:
                return (
                    True,
                    f"Candidate ngang {promotion_metric} và không kém accuracy: "
                    f"{candidate_accuracy:.4f} >= {current_accuracy:.4f}",
                )

        return (
            False,
            f"Candidate không vượt production theo {promotion_metric}: "
            f"{candidate_score:.4f} <= {current_score:.4f}",
        )

    def _build_training_report(
        self,
        *,
        dataset_info: dict[str, Any],
        train_results: Any,
        candidate_eval: dict[str, Any],
        current_eval: dict[str, Any] | None,
        promoted: bool,
        promotion_reason: str,
        epochs: int,
        batch_size: int,
    ) -> dict[str, Any]:
        return {
            "generated_at": utc_now().isoformat(),
            "dataset": {
                "classes": dataset_info["classes"],
                "train_count": dataset_info["train_count"],
                "val_count": dataset_info["val_count"],
                "test_count": dataset_info["test_count"],
                "oversampled_count": dataset_info["oversampled_count"],
                "summary": dataset_info["summary"],
                "audit_report_path": str(AUDIT_REPORT_PATH),
            },
            "training": {
                "epochs": epochs,
                "batch_size": batch_size,
                "base_weights": self._select_training_weights(),
                "top1": round(float(getattr(train_results, "top1", 0.0) or 0.0), 6),
                "augmentation": self._training_kwargs(),
            },
            "evaluation": {
                "candidate": candidate_eval,
                "current_production": current_eval,
            },
            "promotion": {
                "promoted": promoted,
                "reason": promotion_reason,
                "metric": cai_dat.TRAINING_PROMOTION_METRIC,
            },
        }

    def execute_run(self, run_id: int) -> bool:
        db = SessionLocal()
        run = db.query(TrainingRun).filter(TrainingRun.id == run_id).first()
        if run is None:
            db.close()
            return False

        try:
            self.update_run_progress(
                db,
                run,
                progress=5,
                stage="preparing_dataset",
                summary="Đang audit và chuẩn bị tập dữ liệu train/val/test.",
            )
            self.log("=" * 50, db=db, run=run)
            self.log(f"STARTING TRAINING RUN #{run.id} at {datetime.now()}", db=db, run=run)
            self.log("=" * 50, db=db, run=run)

            dataset_info = self.prepare_training_dataset()
            self.log(
                (
                    f"[Data] Using prepared dataset: {dataset_info['classes']} classes, "
                    f"{dataset_info['train_count']} train, {dataset_info['val_count']} val, "
                    f"{dataset_info['test_count']} test."
                ),
                db=db,
                run=run,
            )
            if dataset_info["audit_report"]["broken_files"]:
                self.log(
                    f"[Audit] Found {len(dataset_info['audit_report']['broken_files'])} broken files.",
                    db=db,
                    run=run,
                )
            if dataset_info["audit_report"]["duplicate_groups"]:
                self.log(
                    f"[Audit] Found {dataset_info['audit_report']['duplicate_groups']} duplicate groups.",
                    db=db,
                    run=run,
                )

            if self._is_stop_requested(run.id):
                self.finalize_run(
                    db,
                    run,
                    status="canceled",
                    progress=5,
                    stage="canceled",
                    summary="Run bị hủy trong giai đoạn chuẩn bị dữ liệu.",
                )
                self.log(f"[Run] Training run #{run.id} canceled before fit.", db=db, run=run)
                return False

            self.update_run_progress(
                db,
                run,
                progress=20,
                stage="training",
                summary="Đang huấn luyện candidate model.",
            )
            model = YOLO(self._select_training_weights())

            def on_train_batch_start(trainer) -> None:
                if self._is_stop_requested(run.id):
                    raise RuntimeError("STOP_REQUESTED")

            model.add_callback("on_train_batch_start", on_train_batch_start)

            try:
                results = model.train(
                    data=str(PREPARED_DATASET_DIR),
                    epochs=run.epochs or cai_dat.DEFAULT_EPOCHS,
                    batch=run.batch_size or cai_dat.DEFAULT_BATCH_SIZE,
                    **self._training_kwargs(),
                )
            except RuntimeError as error:
                if str(error) == "STOP_REQUESTED":
                    self.finalize_run(
                        db,
                        run,
                        status="canceled",
                        progress=30,
                        stage="canceled",
                        summary="Worker đã dừng run theo yêu cầu người dùng.",
                    )
                    self.log(f"[Run] Training run #{run.id} stopped by request.", db=db, run=run)
                    return False
                raise

            new_best = MODEL_DIR / "incremental_run" / "weights" / "best.pt"
            if not new_best.exists():
                raise RuntimeError("Không tìm thấy trọng số best.pt sau khi train.")

            self.update_run_progress(
                db,
                run,
                progress=75,
                stage="evaluating_candidate",
                summary="Đang đánh giá candidate model trên holdout.",
            )
            candidate_eval = self.evaluate_model(new_best, dataset_info["summary"])
            current_eval = None
            if FINAL_MODEL_PATH.exists():
                self.update_run_progress(
                    db,
                    run,
                    progress=85,
                    stage="evaluating_production",
                    summary="Đang so sánh candidate với production model hiện tại.",
                )
                current_eval = self.evaluate_model(FINAL_MODEL_PATH, dataset_info["summary"])

            promoted, promotion_reason = self._should_promote(candidate_eval, current_eval)
            report = self._build_training_report(
                dataset_info=dataset_info,
                train_results=results,
                candidate_eval=candidate_eval,
                current_eval=current_eval,
                promoted=promoted,
                promotion_reason=promotion_reason,
                epochs=run.epochs or cai_dat.DEFAULT_EPOCHS,
                batch_size=run.batch_size or cai_dat.DEFAULT_BATCH_SIZE,
            )
            self._save_json(TRAINING_REPORT_PATH, report)
            self.register_artifact(
                db,
                run,
                artifact_type="training_report",
                path=str(TRAINING_REPORT_PATH),
                metadata={
                    "promoted": promoted,
                    "metric": cai_dat.TRAINING_PROMOTION_METRIC,
                },
            )
            self.register_artifact(
                db,
                run,
                artifact_type="candidate_model",
                path=str(new_best),
            )

            primary_split = self._select_primary_holdout_split(candidate_eval)
            self.log(
                (
                    f"[Eval] Candidate {primary_split} accuracy={candidate_eval[primary_split]['accuracy']:.4f}, "
                    f"macro_f1={candidate_eval[primary_split]['macro_f1']:.4f}"
                ),
                db=db,
                run=run,
            )
            if current_eval is not None:
                self.log(
                    (
                        f"[Eval] Current {primary_split} accuracy={current_eval[primary_split]['accuracy']:.4f}, "
                        f"macro_f1={current_eval[primary_split]['macro_f1']:.4f}"
                    ),
                    db=db,
                    run=run,
                )

            final_model_path = str(FINAL_MODEL_PATH) if FINAL_MODEL_PATH.exists() else None
            self.update_run_progress(
                db,
                run,
                progress=95,
                stage="promoting",
                summary="Đang áp dụng rule promote/reject cho candidate model.",
            )
            if promoted:
                FINAL_MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(new_best, FINAL_MODEL_PATH)
                from app.services.ai_service import bo_phan_loai

                bo_phan_loai.reload_model()
                final_model_path = str(FINAL_MODEL_PATH)
                self.register_artifact(
                    db,
                    run,
                    artifact_type="production_model",
                    path=str(FINAL_MODEL_PATH),
                )
                self.log(f"[Model] Promoted new model to {FINAL_MODEL_PATH}", db=db, run=run)
            else:
                self.log(f"[Model] Candidate rejected. {promotion_reason}", db=db, run=run)

            settings = settings_service.get_or_create(db)
            settings.last_trained_at = utc_now()
            db.commit()
            self._mark_review_items_trained(db, run, dataset_info["assignments"])

            self.finalize_run(
                db,
                run,
                status="completed",
                progress=100,
                stage="completed",
                summary=promotion_reason,
                report_path=str(TRAINING_REPORT_PATH),
                model_path=final_model_path,
            )
            self.log(f"[Run] Training run #{run.id} completed.", db=db, run=run)
            structured_log(
                "training_run_completed",
                run_id=run.id,
                promoted=promoted,
                promotion_reason=promotion_reason,
                candidate_metric=self._extract_metric(candidate_eval, cai_dat.TRAINING_PROMOTION_METRIC),
                current_metric=self._extract_metric(current_eval, cai_dat.TRAINING_PROMOTION_METRIC) if current_eval else None,
                train_count=dataset_info["train_count"],
                val_count=dataset_info["val_count"],
                test_count=dataset_info["test_count"],
                oversampled_count=dataset_info["oversampled_count"],
            )
            return True
        except Exception as error:
            self.finalize_run(
                db,
                run,
                status="failed",
                progress=run.progress,
                stage="failed",
                summary="Training run thất bại.",
                error_message=str(error),
                report_path=str(TRAINING_REPORT_PATH) if TRAINING_REPORT_PATH.exists() else None,
                model_path=run.model_path,
            )
            self.log(f"TRAINING ERROR: {error}", db=db, run=run, level="error")
            structured_log(
                "training_run_failed",
                run_id=run.id,
                error=str(error),
                progress=run.progress,
                stage=run.current_stage,
            )
            return False
        finally:
            db.close()

    def run_next_queued_run(self) -> TrainingRun | None:
        db = SessionLocal()
        try:
            run = self.claim_next_queued_run(db)
            run_id = run.id if run else None
        finally:
            db.close()

        if run_id is None:
            return None

        self.execute_run(run_id)
        db = SessionLocal()
        try:
            return db.query(TrainingRun).filter(TrainingRun.id == run_id).first()
        finally:
            db.close()

    def run_worker_loop(self, poll_seconds: int | None = None) -> None:
        interval = max(1, poll_seconds or cai_dat.TRAINING_WORKER_POLL_SECONDS)
        print(f"[Worker] Training worker started. Poll interval: {interval}s")
        while True:
            try:
                db = SessionLocal()
                try:
                    self.ensure_auto_training_run(db)
                finally:
                    db.close()

                run = self.run_next_queued_run()
                if run is None:
                    time.sleep(interval)
            except KeyboardInterrupt:
                print("[Worker] Received interrupt signal. Exiting.")
                raise
            except Exception as error:
                print(f"[Worker] Loop error: {error}")
                time.sleep(interval)


training_service = TrainingService()
