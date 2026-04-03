import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.api import deps
from app.db.session import get_db
from app.models.dataset import DatasetContribution
from app.models.feedback import Feedback
from app.models.report import Report
from app.models.user import User
from app.services.data_collection import data_collector
from app.services.knowledge_base_service import knowledge_base_service
from app.services.review_service import review_service
from app.utils.data_utils import (
    DATA_COMMUNITY_DIR,
    resolve_backend_storage_path,
)

router = APIRouter()


class ReviewAction(BaseModel):
    review_note: str = ""

@router.post("/upload")
async def upload_community_data(
    file: UploadFile = File(...),
    plant_name: str = Form(...),
    disease_name: str = Form(...),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_current_user)
):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
    try:
        image_bytes = await file.read()
        saved_path, contribution = data_collector.add_dataset_contribution(
            db,
            image_bytes=image_bytes,
            plant_name=plant_name,
            disease_name=disease_name,
            user_id=current_user.id if current_user else None,
            source="community",
            description=f"Cây: {plant_name}, Bệnh: {disease_name}",
        )
        display_name = f"{plant_name}: {disease_name}"
        try:
            rel_path = f"/media/{Path(saved_path).relative_to(DATA_COMMUNITY_DIR).as_posix()}"
        except Exception:
            rel_path = saved_path

        treatment = data_collector.get_known_treatment(plant_name, disease_name)
        new_report = Report(
            image_path=rel_path,
            disease_name=display_name,
            confidence=1.0,
            treatment_summary=treatment,
            user_id=current_user.id if current_user else None
        )
        db.add(new_report)
        db.commit()
        return {
            "success": True,
            "message": "Đóng góp đã được ghi nhận và chuyển vào hàng chờ duyệt.",
            "contribution_id": contribution.id,
            "status": contribution.status,
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error: {e}")

@router.get("/list")
async def list_community_data(db: Session = Depends(get_db)):
    try:
        results = []
        contributions = (
            db.query(DatasetContribution)
            .filter(DatasetContribution.status == "approved")
            .order_by(DatasetContribution.id.desc())
            .all()
        )
        for contribution in contributions:
            actual_path = contribution.approved_file_path or contribution.file_path
            if not actual_path:
                continue
            try:
                rel_path = resolve_backend_storage_path(actual_path).relative_to(DATA_COMMUNITY_DIR).as_posix()
                url = f"/media/{rel_path}"
            except Exception:
                url = actual_path
            results.append(
                {
                    "id": contribution.id,
                    "url": url,
                    "label": contribution.class_label or "",
                    "filename": resolve_backend_storage_path(actual_path).name,
                    "status": contribution.status,
                    "source": contribution.source,
                    "plant_name": contribution.plant_name,
                    "disease_name": contribution.disease_name,
                }
            )
        return results
    except Exception as e:
        print(f"Error listing community data: {e}")
        return []

@router.get("/metadata")
async def get_community_metadata(db: Session = Depends(get_db)):
    try:
        return knowledge_base_service.get_metadata(db)
    except Exception as e:
        print(f"Error getting metadata: {e}")
        return {"plants": [], "diseases": []}


@router.get("/review/list")
async def list_pending_reviews(
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user),
):
    contributions = (
        db.query(DatasetContribution)
        .filter(DatasetContribution.status == "pending")
        .order_by(DatasetContribution.created_at.desc(), DatasetContribution.id.desc())
        .all()
    )
    feedbacks = (
        db.query(Feedback)
        .filter(Feedback.status == "pending")
        .order_by(Feedback.created_at.desc(), Feedback.id.desc())
        .all()
    )
    return {
        "summary": review_service.pending_queue_summary(db),
        "contributions": [
            {
                "id": item.id,
                "file_path": item.file_path,
                "plant_name": item.plant_name,
                "disease_name": item.disease_name,
                "class_label": item.class_label,
                "source": item.source,
                "description": item.description,
                "created_at": item.created_at.isoformat() if item.created_at else None,
                "feedback_id": item.feedback_id,
                "report_id": item.report_id,
            }
            for item in contributions
        ],
        "feedbacks": [
            {
                "id": item.id,
                "report_id": item.report_id,
                "image_path": item.image_path,
                "ai_prediction": item.ai_prediction,
                "user_correction": item.user_correction,
                "plant_name": item.plant_name,
                "disease_name": item.disease_name,
                "class_label": item.class_label,
                "created_at": item.created_at.isoformat() if item.created_at else None,
                "dataset_contribution_id": item.dataset_contribution.id if item.dataset_contribution else None,
            }
            for item in feedbacks
        ],
    }


@router.post("/review/contribution/{contribution_id}/approve")
async def approve_contribution(
    contribution_id: int,
    action: ReviewAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user),
):
    contribution = db.query(DatasetContribution).filter(DatasetContribution.id == contribution_id).first()
    if contribution is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy contribution")
    approved = review_service.approve_contribution(
        db,
        contribution,
        reviewer_id=current_user.id,
        review_note=action.review_note or None,
    )
    return {"success": True, "status": approved.status, "id": approved.id}


@router.post("/review/contribution/{contribution_id}/reject")
async def reject_contribution(
    contribution_id: int,
    action: ReviewAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user),
):
    contribution = db.query(DatasetContribution).filter(DatasetContribution.id == contribution_id).first()
    if contribution is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy contribution")
    rejected = review_service.reject_contribution(
        db,
        contribution,
        reviewer_id=current_user.id,
        review_note=action.review_note or None,
    )
    return {"success": True, "status": rejected.status, "id": rejected.id}


@router.post("/review/feedback/{feedback_id}/approve")
async def approve_feedback(
    feedback_id: int,
    action: ReviewAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user),
):
    feedback = db.query(Feedback).filter(Feedback.id == feedback_id).first()
    if feedback is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy feedback")
    approved = review_service.approve_feedback(
        db,
        feedback,
        reviewer_id=current_user.id,
        review_note=action.review_note or None,
    )
    return {"success": True, "status": approved.status, "id": approved.id}


@router.post("/review/feedback/{feedback_id}/reject")
async def reject_feedback(
    feedback_id: int,
    action: ReviewAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user),
):
    feedback = db.query(Feedback).filter(Feedback.id == feedback_id).first()
    if feedback is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy feedback")
    rejected = review_service.reject_feedback(
        db,
        feedback,
        reviewer_id=current_user.id,
        review_note=action.review_note or None,
    )
    return {"success": True, "status": rejected.status, "id": rejected.id}

@router.delete("/delete")
async def delete_community_image(
    file_path: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user)
):
    try:
        abs_path = resolve_backend_storage_path(file_path)
        contribution = (
            db.query(DatasetContribution)
            .filter(
                (DatasetContribution.file_path == str(abs_path))
                | (DatasetContribution.approved_file_path == str(abs_path))
            )
            .first()
        )
        if contribution is not None:
            db.delete(contribution)
            db.commit()
        if abs_path.exists():
            os.remove(abs_path)
            return {"success": True, "message": "Đã xóa ảnh thành công."}
        else:
            raise HTTPException(status_code=404, detail=f"Không tìm thấy file tại {abs_path}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi xóa: {e}")
