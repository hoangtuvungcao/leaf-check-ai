from __future__ import annotations

"""Review queue cho dong gop cong dong va correction truoc khi vao training."""

from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.models.dataset import DatasetContribution
from app.models.feedback import Feedback
from app.utils.data_utils import resolve_backend_storage_path, save_normalized_image
from app.core.config import cai_dat
from app.utils.time_utils import utc_now


class ReviewService:
    def _approved_target_dir(self, contribution: DatasetContribution) -> Path:
        label = contribution.class_label or "unknown"
        return cai_dat.COMMUNITY_TRAIN_DIR / label

    def approve_contribution(
        self,
        db: Session,
        contribution: DatasetContribution,
        *,
        reviewer_id: int,
        review_note: str | None = None,
    ) -> DatasetContribution:
        source_path = resolve_backend_storage_path(contribution.file_path)
        if not source_path.exists():
            raise FileNotFoundError(f"Không tìm thấy file chờ duyệt: {source_path}")

        image_bytes = source_path.read_bytes()
        approved_path = save_normalized_image(
            image_bytes,
            self._approved_target_dir(contribution),
            source=contribution.source or "review",
        )
        contribution.status = "approved"
        contribution.approved_file_path = str(approved_path)
        contribution.review_note = review_note
        contribution.reviewed_by_user_id = reviewer_id
        contribution.reviewed_at = utc_now()
        db.commit()
        db.refresh(contribution)
        return contribution

    def reject_contribution(
        self,
        db: Session,
        contribution: DatasetContribution,
        *,
        reviewer_id: int,
        review_note: str | None = None,
    ) -> DatasetContribution:
        contribution.status = "rejected"
        contribution.review_note = review_note
        contribution.reviewed_by_user_id = reviewer_id
        contribution.reviewed_at = utc_now()
        db.commit()
        db.refresh(contribution)
        return contribution

    def approve_feedback(
        self,
        db: Session,
        feedback: Feedback,
        *,
        reviewer_id: int,
        review_note: str | None = None,
    ) -> Feedback:
        feedback.status = "approved"
        feedback.review_note = review_note
        feedback.reviewed_by_user_id = reviewer_id
        feedback.reviewed_at = utc_now()
        feedback.is_verified = True
        db.commit()
        db.refresh(feedback)
        if feedback.dataset_contribution is not None:
            self.approve_contribution(
                db,
                feedback.dataset_contribution,
                reviewer_id=reviewer_id,
                review_note=review_note,
            )
        return feedback

    def reject_feedback(
        self,
        db: Session,
        feedback: Feedback,
        *,
        reviewer_id: int,
        review_note: str | None = None,
    ) -> Feedback:
        feedback.status = "rejected"
        feedback.review_note = review_note
        feedback.reviewed_by_user_id = reviewer_id
        feedback.reviewed_at = utc_now()
        feedback.is_verified = False
        db.commit()
        db.refresh(feedback)
        if feedback.dataset_contribution is not None:
            self.reject_contribution(
                db,
                feedback.dataset_contribution,
                reviewer_id=reviewer_id,
                review_note=review_note,
            )
        return feedback

    def pending_queue_summary(self, db: Session) -> dict[str, Any]:
        pending_contributions = db.query(DatasetContribution).filter(DatasetContribution.status == "pending").count()
        pending_feedbacks = db.query(Feedback).filter(Feedback.status == "pending").count()
        return {
            "pending_contributions": pending_contributions,
            "pending_feedbacks": pending_feedbacks,
        }


review_service = ReviewService()
