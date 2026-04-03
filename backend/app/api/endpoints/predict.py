import asyncio
import time
from typing import Optional

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.api import deps
from app.core.config import cai_dat
from app.db.session import get_db
from app.models.user import User
from app.schemas.response import PredictionResponse
from app.services.diagnosis_service import diagnosis_service
from app.services.settings_service import settings_service
from app.utils.observability import elapsed_ms, structured_log

router = APIRouter()

THU_MUC_TAI_LEN = cai_dat.UPLOAD_DIR

@router.post("/predict", response_model=PredictionResponse)
async def nhan_dien_benh_la(
    file: UploadFile = File(...), 
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_current_user)
):
    started_at = time.monotonic()
    if not file.content_type or not file.content_type.startswith("image/"):
        return PredictionResponse(
            success=False,
            error="File không hợp lệ. Vui lòng upload ảnh."
        )

    try:
        du_lieu_anh = await file.read()
        if not du_lieu_anh:
            return PredictionResponse(success=False, error="Ảnh rỗng hoặc không hợp lệ.")
        if len(du_lieu_anh) > cai_dat.MAX_UPLOAD_IMAGE_BYTES:
            return PredictionResponse(
                success=False,
                error=f"Ảnh vượt quá giới hạn {cai_dat.MAX_UPLOAD_IMAGE_BYTES // (1024 * 1024)}MB."
            )

        loop = asyncio.get_event_loop()
        effective_settings = settings_service.get_effective(db)
        diagnosis_run = await loop.run_in_executor(
            None,
            lambda: diagnosis_service.analyze_image_bytes(
                du_lieu_anh,
                source="predict",
                confidence_threshold=effective_settings.confidence_threshold,
                upload_dir=THU_MUC_TAI_LEN,
            ),
        )
        try:
            diagnosis_service.save_report(
                db,
                diagnosis_run,
                current_user=current_user,
            )
        except Exception as db_e:
            db.rollback()
            print(f"Lỗi lưu report vào DB: {db_e}")

        return PredictionResponse(success=True, data=diagnosis_run.result)

    except Exception as e:
        structured_log(
            "predict_failed",
            user_id=current_user.id if current_user else None,
            latency_ms=elapsed_ms(started_at),
            error=str(e),
        )
        return PredictionResponse(
            success=False,
            error=f"Lỗi xử lý AI: {str(e)}"
        )
    finally:
        if "diagnosis_run" in locals():
            structured_log(
                "predict_completed",
                user_id=current_user.id if current_user else None,
                report_id=diagnosis_run.result.report_id,
                decision=diagnosis_run.result.decision,
                confidence=diagnosis_run.result.confidence,
                review_required=diagnosis_run.result.review_required,
                review_reason=diagnosis_run.result.review_reason,
                top_predictions=[candidate.model_dump() for candidate in diagnosis_run.result.top_predictions],
                quality_acceptable=diagnosis_run.result.quality_check.acceptable if diagnosis_run.result.quality_check else None,
                quality_issues=diagnosis_run.result.quality_check.issues if diagnosis_run.result.quality_check else [],
                latency_ms=elapsed_ms(started_at),
                yolo_ms=int(round((diagnosis_run.result.yolo_time or 0.0) * 1000)),
            )
