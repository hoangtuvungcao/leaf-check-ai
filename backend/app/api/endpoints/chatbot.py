import asyncio
import time
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.api import deps
from app.core.config import cai_dat
from app.db.session import get_db
from app.models.user import User
from app.schemas.chatbot import ChatResponse, TinNhanChat
from app.services.chat_session_service import chat_session_service
from app.services.chatbot_service import chatbot_service
from app.services.diagnosis_service import diagnosis_service
from app.services.settings_service import settings_service
from app.utils.observability import elapsed_ms, structured_log

router = APIRouter()

THU_MUC_TAI_LEN = cai_dat.UPLOAD_DIR

@router.post("/message", response_model=ChatResponse)
async def nhan_tin_nhan(
    data: TinNhanChat,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_current_user),
):
    started_at = time.monotonic()
    try:
        payload = chatbot_service.answer_message(
            db,
            message=data.tin_nhan,
            session_id=data.session_id,
            user_id=current_user.id if current_user else None,
            history=data.lich_su,
        )
        structured_log(
            "chat_message_completed",
            session_id=payload.get("session_id"),
            user_id=current_user.id if current_user else None,
            route=(payload.get("route") or {}).get("route"),
            focus=(payload.get("route") or {}).get("focus"),
            latency_ms=elapsed_ms(started_at),
            generation=(payload.get("route") or {}).get("generation"),
        )
        return ChatResponse(
            success=True,
            message=payload["message"],
            session_id=payload.get("session_id"),
            sources=payload.get("sources"),
            route=payload.get("route"),
        )
    except Exception as e:
        structured_log(
            "chat_message_failed",
            user_id=current_user.id if current_user else None,
            latency_ms=elapsed_ms(started_at),
            error=str(e),
        )
        return ChatResponse(
            success=False,
            message="",
            session_id=data.session_id,
            error=f"Lỗi khi xử lý tin nhắn: {str(e)}"
        )

@router.post("/analyze-with-yolo", response_model=ChatResponse)
async def phan_tich_anh_voi_yolo(
    file: UploadFile = File(...),
    session_id: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_current_user)
):
    started_at = time.monotonic()
    try:
        if not file.content_type or not file.content_type.startswith("image/"):
            return ChatResponse(success=False, message="", error="File không hợp lệ. Vui lòng upload ảnh.")

        du_lieu_anh = await file.read()
        if len(du_lieu_anh) > cai_dat.MAX_UPLOAD_IMAGE_BYTES:
            return ChatResponse(
                success=False,
                message="",
                error=f"Ảnh vượt quá giới hạn {cai_dat.MAX_UPLOAD_IMAGE_BYTES // (1024 * 1024)}MB.",
            )

        loop = asyncio.get_event_loop()
        effective_settings = settings_service.get_effective(db)
        diagnosis_run = await loop.run_in_executor(
            None,
            lambda: diagnosis_service.analyze_image_bytes(
                du_lieu_anh,
                source="chat",
                confidence_threshold=effective_settings.confidence_threshold,
                upload_dir=THU_MUC_TAI_LEN,
            ),
        )
        phan_tich = await loop.run_in_executor(
            None,
            chatbot_service.build_diagnosis_message,
            diagnosis_run.result,
        )
        session = chat_session_service.get_or_create_session(
            db,
            session_id=session_id,
            user_id=current_user.id if current_user else None,
        )
        chat_session_service.add_message(
            db,
            session=session,
            role="user",
            content="Hãy phân tích bệnh và đưa ra phác đồ điều trị cho ảnh này.",
            message_type="image",
            image_label=file.filename,
        )
        chat_session_service.add_message(
            db,
            session=session,
            role="assistant",
            content=phan_tich,
        )
        try:
            diagnosis_service.save_report(
                db,
                diagnosis_run,
                current_user=current_user,
                treatment_summary=phan_tich,
            )
        except Exception as db_e:
            db.rollback()
            print(f"Lỗi lưu report chatbot: {db_e}")
        return ChatResponse(
            success=True,
            message=phan_tich,
            session_id=session.id,
            route={
                "route": "diagnosis",
                "reason": "image_analysis_yolo",
                "focus": "diagnosis",
                "cache_hit": False,
                "cacheable": False,
            },
        )
    except Exception as e:
        structured_log(
            "chat_image_failed",
            user_id=current_user.id if current_user else None,
            latency_ms=elapsed_ms(started_at),
            error=str(e),
        )
        return ChatResponse(
            success=False,
            message="",
            session_id=session_id,
            error=f"Lỗi khi phân tích ảnh: {str(e)}"
        )
    finally:
        if 'session' in locals():
            structured_log(
                "chat_image_completed",
                session_id=session.id,
                user_id=current_user.id if current_user else None,
                latency_ms=elapsed_ms(started_at),
                report_id=getattr(diagnosis_run.result, "report_id", None) if 'diagnosis_run' in locals() else None,
                decision=diagnosis_run.result.decision if 'diagnosis_run' in locals() else None,
                review_required=diagnosis_run.result.review_required if 'diagnosis_run' in locals() else None,
                confidence=diagnosis_run.result.confidence if 'diagnosis_run' in locals() else None,
                review_reason=diagnosis_run.result.review_reason if 'diagnosis_run' in locals() else None,
                quality_issues=diagnosis_run.result.quality_check.issues if 'diagnosis_run' in locals() and diagnosis_run.result.quality_check else [],
            )
