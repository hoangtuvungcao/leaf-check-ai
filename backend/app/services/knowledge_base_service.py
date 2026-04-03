from __future__ import annotations

"""Dich vu kho tri thuc benh cay.

Single source of truth moi la DB. File JSON chi con la snapshot/seed de:
- bootstrap lan dau
- giu tuong thich voi cac script cu
"""

import json
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.models.knowledge import KnowledgeEntry, KnowledgeEnrichmentJob, KnowledgeVersion
from app.utils.time_utils import utc_now
from app.utils.data_utils import (
    MAPPING_FILE,
    PLACEHOLDER_TREATMENTS,
    build_class_label,
    canonicalize_class_label,
    label_to_display_name,
    normalize_label,
)


PLACEHOLDER_DESCRIPTIONS = {
    "Không có mô tả.",
}


class KnowledgeBaseService:
    def _tokenize_search_text(self, text: str) -> set[str]:
        return {token for token in normalize_label(text).split("_") if len(token) > 1}

    def _load_seed_snapshot(self) -> dict[str, dict[str, Any]]:
        if not MAPPING_FILE.exists():
            return {}
        try:
            with open(MAPPING_FILE, "r", encoding="utf-8") as file_obj:
                payload = json.load(file_obj)
        except Exception:
            return {}

        normalized: dict[str, dict[str, Any]] = {}
        for raw_label, raw_value in payload.items():
            label = canonicalize_class_label(raw_label)
            if isinstance(raw_value, dict):
                normalized[label] = {
                    "name": raw_value.get("name") or label_to_display_name(label),
                    "description": raw_value.get("description", "Không có mô tả."),
                    "treatment": raw_value.get("treatment", "Đang cập nhật..."),
                }
            else:
                normalized[label] = {
                    "name": str(raw_value).strip() or label_to_display_name(label),
                    "description": "Không có mô tả.",
                    "treatment": "Đang cập nhật...",
                }
        return normalized

    def _create_seed_version(self, db: Session) -> KnowledgeVersion:
        version = KnowledgeVersion(
            version_tag=f"seed-{utc_now().strftime('%Y%m%d%H%M%S')}",
            source="seed_json",
            status="active",
            notes="Khởi tạo từ disease_mapping.json",
            activated_at=utc_now(),
        )
        db.add(version)
        db.flush()
        for label, info in self._load_seed_snapshot().items():
            plant_name, disease_name = self.split_display_name(info.get("name") or label_to_display_name(label))
            db.add(
                KnowledgeEntry(
                    version_id=version.id,
                    label=label,
                    plant_name=plant_name,
                    disease_name=disease_name,
                    display_name=info.get("name") or label_to_display_name(label),
                    description=info.get("description", "Không có mô tả."),
                    treatment=info.get("treatment", "Đang cập nhật..."),
                    source="seed_json",
                    status="active",
                )
            )
        db.commit()
        db.refresh(version)
        return version

    def get_active_version(self, db: Session, *, bootstrap_if_missing: bool = True) -> KnowledgeVersion | None:
        version = (
            db.query(KnowledgeVersion)
            .filter(KnowledgeVersion.status == "active")
            .order_by(KnowledgeVersion.id.desc())
            .first()
        )
        if version is None and bootstrap_if_missing:
            version = self._create_seed_version(db)
        return version

    def get_latest_draft_version(self, db: Session) -> KnowledgeVersion | None:
        return (
            db.query(KnowledgeVersion)
            .filter(KnowledgeVersion.status == "draft")
            .order_by(KnowledgeVersion.id.desc())
            .first()
        )

    def _clone_active_to_draft(self, db: Session, *, source: str) -> KnowledgeVersion:
        active_version = self.get_active_version(db)
        draft_version = KnowledgeVersion(
            version_tag=f"draft-{utc_now().strftime('%Y%m%d%H%M%S')}",
            source=source,
            status="draft",
            notes=f"Draft cloned from active version #{active_version.id if active_version else 'none'}",
        )
        db.add(draft_version)
        db.flush()

        if active_version is not None:
            active_entries = (
                db.query(KnowledgeEntry)
                .filter(
                    KnowledgeEntry.version_id == active_version.id,
                    KnowledgeEntry.status == "active",
                )
                .order_by(KnowledgeEntry.id.asc())
                .all()
            )
            for entry in active_entries:
                db.add(
                    KnowledgeEntry(
                        version_id=draft_version.id,
                        label=entry.label,
                        plant_name=entry.plant_name,
                        disease_name=entry.disease_name,
                        display_name=entry.display_name,
                        description=entry.description,
                        treatment=entry.treatment,
                        source=entry.source,
                        status=entry.status,
                    )
                )
        db.commit()
        db.refresh(draft_version)
        return draft_version

    def get_writable_version(self, db: Session, *, source: str) -> KnowledgeVersion:
        draft = self.get_latest_draft_version(db)
        if draft is not None:
            return draft
        return self._clone_active_to_draft(db, source=source)

    def activate_version(self, db: Session, version: KnowledgeVersion) -> KnowledgeVersion:
        db.query(KnowledgeVersion).filter(KnowledgeVersion.status == "active").update(
            {"status": "archived"},
            synchronize_session=False,
        )
        version.status = "active"
        version.activated_at = utc_now()
        db.commit()
        db.refresh(version)
        self.export_active_snapshot(db)
        return version

    def split_display_name(self, display_name: str) -> tuple[str, str]:
        raw = (display_name or "").strip()
        if ":" in raw:
            plant_name, disease_name = raw.split(":", 1)
            return plant_name.strip(), disease_name.strip()
        normalized = canonicalize_class_label(raw)
        if "__" in normalized:
            plant_label, disease_label = normalized.split("__", 1)
            return plant_label.replace("_", " ").title(), disease_label.replace("_", " ").title()
        return raw, raw

    def export_active_snapshot(self, db: Session, *, path: Path | None = None) -> dict[str, dict[str, Any]]:
        active_version = self.get_active_version(db)
        if active_version is None:
            payload: dict[str, dict[str, Any]] = {}
        else:
            entries = (
                db.query(KnowledgeEntry)
                .filter(
                    KnowledgeEntry.version_id == active_version.id,
                    KnowledgeEntry.status == "active",
                )
                .order_by(KnowledgeEntry.label.asc())
                .all()
            )
            payload = {
                entry.label: {
                    "name": entry.display_name or label_to_display_name(entry.label),
                    "description": entry.description or "Không có mô tả.",
                    "treatment": entry.treatment or "Đang cập nhật...",
                }
                for entry in entries
            }

        target = path or MAPPING_FILE
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8") as file_obj:
            json.dump(payload, file_obj, ensure_ascii=False, indent=4)
        return payload

    def get_mapping(self, db: Session, *, bootstrap_if_missing: bool = True) -> dict[str, dict[str, Any]]:
        active_version = self.get_active_version(db, bootstrap_if_missing=bootstrap_if_missing)
        if active_version is None:
            return {}

        entries = (
            db.query(KnowledgeEntry)
            .filter(
                KnowledgeEntry.version_id == active_version.id,
                KnowledgeEntry.status == "active",
            )
            .order_by(KnowledgeEntry.label.asc())
            .all()
        )
        return {
            entry.label: {
                "name": entry.display_name or label_to_display_name(entry.label),
                "description": entry.description or "Không có mô tả.",
                "treatment": entry.treatment or "Đang cập nhật...",
            }
            for entry in entries
        }

    def get_metadata(self, db: Session) -> dict[str, list[str]]:
        mapping = self.get_mapping(db)
        plants = sorted(
            {
                info["name"].split(":", 1)[0].strip()
                for info in mapping.values()
                if info.get("name")
            }
        )
        diseases = sorted(
            {
                info["name"].split(":", 1)[1].strip()
                for info in mapping.values()
                if info.get("name") and ":" in info["name"]
            }
        )
        return {"plants": plants, "diseases": diseases}

    def get_or_create_entry(
        self,
        db: Session,
        *,
        plant_name: str,
        disease_name: str,
        source: str,
        enqueue_enrichment: bool = False,
    ) -> KnowledgeEntry:
        version = self.get_writable_version(db, source=source)
        assert version is not None

        label = build_class_label(plant_name, disease_name)
        display_name = f"{plant_name.strip()}: {disease_name.strip()}"
        entry = (
            db.query(KnowledgeEntry)
            .filter(
                KnowledgeEntry.version_id == version.id,
                KnowledgeEntry.label == label,
            )
            .first()
        )
        if entry is None:
            entry = KnowledgeEntry(
                version_id=version.id,
                label=label,
                plant_name=plant_name.strip(),
                disease_name=disease_name.strip(),
                display_name=display_name,
                description=f"Dữ liệu cộng đồng cho {display_name}.",
                treatment="Đang cập nhật phác đồ điều trị từ AI...",
                source=source,
                status="active",
            )
            db.add(entry)
            db.commit()
            db.refresh(entry)
        else:
            changed = False
            if not entry.plant_name:
                entry.plant_name = plant_name.strip()
                changed = True
            if not entry.disease_name:
                entry.disease_name = disease_name.strip()
                changed = True
            if not entry.display_name:
                entry.display_name = display_name
                changed = True
            if changed:
                db.commit()
                db.refresh(entry)

        if enqueue_enrichment:
            self.enqueue_enrichment_job(db, entry)
        elif version.status == "draft":
            self.activate_version(db, version)
        return entry

    def enqueue_enrichment_job(self, db: Session, entry: KnowledgeEntry) -> KnowledgeEnrichmentJob:
        pending_job = (
            db.query(KnowledgeEnrichmentJob)
            .filter(
                KnowledgeEnrichmentJob.knowledge_entry_id == entry.id,
                KnowledgeEnrichmentJob.status.in_(("pending", "running", "retry")),
            )
            .order_by(KnowledgeEnrichmentJob.id.desc())
            .first()
        )
        if pending_job is not None:
            return pending_job

        job = KnowledgeEnrichmentJob(
            knowledge_entry_id=entry.id,
            status="pending",
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        return job

    def search_entries(self, db: Session, query: str, *, limit: int = 5) -> list[KnowledgeEntry]:
        normalized_query = normalize_label(query)
        query_tokens = self._tokenize_search_text(query)
        if not query_tokens:
            return []

        scored: list[tuple[int, KnowledgeEntry]] = []
        mapping = self.get_mapping(db)
        active_version = self.get_active_version(db)
        if active_version is None:
            return []

        entry_by_label = {
            entry.label: entry
            for entry in db.query(KnowledgeEntry)
            .filter(
                KnowledgeEntry.version_id == active_version.id,
                KnowledgeEntry.status == "active",
            )
            .all()
        }
        for label, info in mapping.items():
            label_tokens = self._tokenize_search_text(label)
            name_tokens = self._tokenize_search_text(info.get("name", ""))
            description_tokens = self._tokenize_search_text(info.get("description", ""))
            treatment_tokens = self._tokenize_search_text(info.get("treatment", ""))

            overlap_label = len(query_tokens & label_tokens)
            overlap_name = len(query_tokens & name_tokens)
            overlap_description = len(query_tokens & description_tokens)
            overlap_treatment = len(query_tokens & treatment_tokens)

            score = (
                overlap_label * 12
                + overlap_name * 10
                + overlap_description * 3
                + overlap_treatment * 2
            )

            normalized_name = normalize_label(info.get("name", ""))
            if normalized_name and normalized_name in normalized_query:
                score += 18
            if label in normalized_query:
                score += 20
            if "__" in label:
                plant_label, disease_label = label.split("__", 1)
                if plant_label in normalized_query:
                    score += 8
                if disease_label in normalized_query:
                    score += 24

            if not score:
                continue

            if not (
                overlap_label
                or overlap_name
                or overlap_description >= 2
                or overlap_treatment >= 2
            ):
                continue

            entry = entry_by_label.get(label)
            if entry is not None:
                scored.append((score, entry))
        scored.sort(key=lambda item: (-item[0], item[1].label))
        return [entry for _, entry in scored[:limit]]

    def list_entries_for_plant(self, db: Session, plant_name: str, *, limit: int = 5) -> list[KnowledgeEntry]:
        normalized_plant = normalize_label(plant_name)
        if not normalized_plant:
            return []

        active_version = self.get_active_version(db)
        if active_version is None:
            return []

        entries = (
            db.query(KnowledgeEntry)
            .filter(
                KnowledgeEntry.version_id == active_version.id,
                KnowledgeEntry.status == "active",
            )
            .order_by(KnowledgeEntry.label.asc())
            .all()
        )

        matched_entries: list[tuple[int, KnowledgeEntry]] = []
        for entry in entries:
            entry_plant = normalize_label(entry.plant_name or "")
            entry_label = canonicalize_class_label(entry.label or "")
            if not entry_plant:
                continue

            score = 0
            if entry_plant == normalized_plant:
                score += 10
            elif normalized_plant in entry_plant or entry_plant in normalized_plant:
                score += 6
            if entry_label.startswith(f"{normalized_plant}__"):
                score += 8
            if not score:
                continue

            if self.has_grounded_content(entry):
                score += 2
            matched_entries.append((score, entry))

        matched_entries.sort(key=lambda item: (-item[0], item[1].label))
        return [entry for _, entry in matched_entries[:limit]]

    def render_entry_markdown(self, entry: KnowledgeEntry) -> str:
        return (
            f"**CHẨN ĐOÁN/THÔNG TIN THAM CHIẾU: {entry.display_name}**\n\n"
            f"**Mô tả:**\n{entry.description or 'Không có mô tả.'}\n\n"
            f"**Phác đồ điều trị:**\n{entry.treatment or 'Đang cập nhật...'}"
        )

    def has_grounded_content(self, entry: KnowledgeEntry) -> bool:
        treatment = (entry.treatment or "").strip()
        description = (entry.description or "").strip()
        return (
            bool(treatment)
            and treatment not in PLACEHOLDER_TREATMENTS
            and description not in PLACEHOLDER_DESCRIPTIONS
        )


knowledge_base_service = KnowledgeBaseService()
