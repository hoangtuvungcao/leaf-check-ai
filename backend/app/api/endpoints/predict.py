from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from sqlalchemy.orm import Session
import shutil
import time
from pathlib import Path
from app.schemas.response import PredictionResponse
from app.services.ai_service import bo_phan_loai
from app.db.session import get_db
from app.models.report import Report
from app.models.user import User
from app.api import deps
from typing import Optional
import asyncio

import json

router = APIRouter()


THU_MUC_TAI_LEN = Path("app/static/uploads")
THU_MUC_TAI_LEN.mkdir(parents=True, exist_ok=True)

@router.post("/predict", response_model=PredictionResponse)
async def nhan_dien_benh_la(
    file: UploadFile = File(...), 
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_current_user)
):
    start_total = time.time()
    
    if not file.content_type.startswith("image/"):
        return PredictionResponse(
            success=False, 
            error="File không hợp lệ. Vui lòng upload ảnh."
        )

    duong_dan_file = THU_MUC_TAI_LEN / file.filename
    try:
        with duong_dan_file.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
         return PredictionResponse(
             success=False, 
             error=f"Lỗi khi lưu file: {str(e)}"
         )

    try:
        with open(duong_dan_file, "rb") as f:
            du_lieu_anh = f.read()
            
        loop = asyncio.get_event_loop()
        ket_qua = await loop.run_in_executor(None, bo_phan_loai.du_doan, du_lieu_anh)
        
        image_url_frontend = f"/static/uploads/{file.filename}"
        ket_qua.image_url = image_url_frontend

        try:
            new_report = Report(
                image_path=image_url_frontend,
                disease_name=ket_qua.name,
                confidence=ket_qua.confidence,
                treatment_summary=ket_qua.treatment,
                user_id=current_user.id if current_user else None,
                yolo_time=ket_qua.yolo_time,
                total_time=round(time.time() - start_total, 3)
            )
            db.add(new_report)
            db.commit()
            db.refresh(new_report)
            ket_qua.report_id = new_report.id
        except Exception as db_e:
            print(f"Lỗi lưu report vào DB: {db_e}")

        ket_qua.total_time = round(time.time() - start_total, 3)
        return PredictionResponse(success=True, data=ket_qua)

    except Exception as e:
        return PredictionResponse(
            success=False, 
            error=f"Lỗi xử lý AI: {str(e)}"
        )
