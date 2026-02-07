from fastapi import APIRouter, UploadFile, File, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.api import deps
from app.models.user import User
from app.models.report import Report
import shutil
import time
from pathlib import Path
from typing import List, Dict, Optional
from app.services.gemini_service import chuyen_gia
from app.services.ai_service import bo_phan_loai
from app.schemas.chatbot import TinNhanChat, ChatResponse
import asyncio

router = APIRouter()

THU_MUC_TAI_LEN = Path("app/static/uploads")
THU_MUC_TAI_LEN.mkdir(parents=True, exist_ok=True)

@router.post("/message", response_model=ChatResponse)
async def nhan_tin_nhan(data: TinNhanChat):
    try:
        loop = asyncio.get_event_loop()
        cau_tra_loi = await loop.run_in_executor(
            None, 
            chuyen_gia.tro_chuyen,
            data.tin_nhan,
            data.lich_su
        )
        return ChatResponse(success=True, message=cau_tra_loi)
    except Exception as e:
        return ChatResponse(
            success=False,
            message="",
            error=f"Lỗi khi xử lý tin nhắn: {str(e)}"
        )

@router.post("/analyze-with-yolo", response_model=ChatResponse)
async def phan_tich_anh_voi_yolo(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_current_user)
):
    start_total = time.time()
    try:
        du_lieu_anh = await file.read()
        duong_dan_file = THU_MUC_TAI_LEN / file.filename
        with duong_dan_file.open("wb") as buffer:
             buffer.write(du_lieu_anh)
        image_url_frontend = f"/static/uploads/{file.filename}"
        loop = asyncio.get_event_loop()
        ket_qua_yolo = await loop.run_in_executor(None, bo_phan_loai.du_doan, du_lieu_anh)
        if ket_qua_yolo.treatment and "Đang cập nhật" not in ket_qua_yolo.treatment:
            phan_tich = (
                f"**CHẨN ĐOÁN: {ket_qua_yolo.name}**\n\n"
                f"**Mô tả:**\n{ket_qua_yolo.description}\n\n"
                f"**Phác đồ điều trị:**\n{ket_qua_yolo.treatment}\n\n"
                f"*(Thông tin từ kho dữ liệu chuẩn)*"
            )
        else:
            phan_tich = await loop.run_in_executor(
                None,
                chuyen_gia.phan_tich_anh_va_benh,
                ket_qua_yolo
            )
        try:
            new_report = Report(
                image_path=image_url_frontend,
                disease_name=ket_qua_yolo.name,
                confidence=ket_qua_yolo.confidence,
                treatment_summary=phan_tich, 
                user_id=current_user.id if current_user else None,
                yolo_time=ket_qua_yolo.yolo_time,
                total_time=round(time.time() - start_total, 3)
            )
            db.add(new_report)
            db.commit()
        except Exception as db_e:
            print(f"Lỗi lưu report chatbot: {db_e}")
        return ChatResponse(success=True, message=phan_tich)
    except Exception as e:
        return ChatResponse(
            success=False,
            message="",
            error=f"Lỗi khi phân tích ảnh: {str(e)}"
        )
