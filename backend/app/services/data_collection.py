from __future__ import annotations

from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.models.dataset import DatasetContribution
from app.models.feedback import Feedback
from app.models.report import Report
from app.services.knowledge_base_service import knowledge_base_service
from app.utils.data_utils import (
    BACKEND_DIR,
    canonicalize_class_label,
    label_to_display_name,
    load_disease_mapping,
    resolve_backend_storage_path,
    save_labelled_image,
    save_community_image,
)


class DataCollectionService:
    def add_dataset_contribution(
        self,
        db: Session,
        *,
        image_bytes: bytes,
        plant_name: str,
        disease_name: str,
        user_id: int | None,
        source: str,
        description: str,
        status: str = "pending",
        report_id: int | None = None,
        feedback_id: int | None = None,
    ) -> tuple[str, DatasetContribution]:
        class_label = canonicalize_class_label(f"{plant_name}__{disease_name}")
        saved_path = save_community_image(
            image_bytes,
            plant_name,
            disease_name,
            source=source,
            split="pending" if status == "pending" else "train",
        )
        knowledge_base_service.get_or_create_entry(
            db,
            plant_name=plant_name,
            disease_name=disease_name,
            source=source,
            enqueue_enrichment=True,
        )
        contribution = DatasetContribution(
            user_id=user_id,
            report_id=report_id,
            feedback_id=feedback_id,
            file_path=saved_path,
            plant_name=plant_name.strip(),
            disease_name=disease_name.strip(),
            class_label=class_label,
            source=source,
            description=description,
            status=status,
        )
        db.add(contribution)
        db.flush()
        return saved_path, contribution

    def resolve_report_image_bytes(self, report: Report) -> Optional[bytes]:
        filename = Path(report.image_path or "").name
        if not filename:
            return None

        possible_paths = [
            resolve_backend_storage_path(report.image_path or ""),
            BACKEND_DIR / "data_community" / "images" / "train" / Path(report.image_path).parent.name / filename,
            BACKEND_DIR / "data_community" / "images" / "val" / Path(report.image_path).parent.name / filename,
        ]
        for path in possible_paths:
            if path.exists():
                return path.read_bytes()
        return None

    def get_known_treatment(self, plant_name: str, disease_name: str) -> str:
        label = canonicalize_class_label(f"{plant_name}__{disease_name}")
        mapping = load_disease_mapping()
        entry = mapping.get(label)
        if isinstance(entry, dict):
            treatment = entry.get("treatment")
            if treatment:
                return treatment
        return "Đang cập nhật phác đồ điều trị từ AI..."

    def save_feedback(
        self,
        db: Session,
        image_path_relative: str,
        ai_pred: str,
        user_correct: str,
        plant_name: str | None = None,
        disease_name: str | None = None,
        report_id: int | None = None,
    ) -> Feedback:
        normalized_label = canonicalize_class_label(user_correct)
        display_name = label_to_display_name(normalized_label)
        resolved_plant_name = plant_name
        resolved_disease_name = disease_name
        if (not resolved_plant_name or not resolved_disease_name) and ":" in display_name:
            resolved_plant_name, resolved_disease_name = [item.strip() for item in display_name.split(":", 1)]

        feedback = Feedback(
            report_id=report_id,
            image_path=image_path_relative,
            ai_prediction=ai_pred,
            user_correction=display_name,
            plant_name=resolved_plant_name,
            disease_name=resolved_disease_name,
            class_label=normalized_label,
            status="pending",
            is_verified=False,
        )
        db.add(feedback)
        db.flush()

        source_path = resolve_backend_storage_path(image_path_relative)
        if source_path.exists():
            image_bytes = source_path.read_bytes()
            _, contribution = self.add_dataset_contribution(
                db,
                image_bytes=image_bytes,
                plant_name=resolved_plant_name or display_name,
                disease_name=resolved_disease_name or display_name,
                user_id=None,
                source="feedback",
                description=f"Feedback cho report #{report_id or 'n/a'}: {display_name}",
                status="pending",
                report_id=report_id,
                feedback_id=feedback.id,
            )
            feedback.dataset_contribution = contribution
        db.commit()
        db.refresh(feedback)
        return feedback


data_collector = DataCollectionService()
