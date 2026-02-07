from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc
from typing import List, Optional
from app.db.session import get_db
from app.models.report import Report
from app.models.user import User
from app.api import deps
from fastapi.templating import Jinja2Templates
from pathlib import Path
from pydantic import BaseModel
from app.models.dataset import DatasetContribution
import shutil
import os
import json
from app.utils.data_utils import save_community_image, normalize_label, MAPPING_FILE, APP_DIR

router = APIRouter()
APP_DIR = Path(__file__).resolve().parent.parent.parent
templates = Jinja2Templates(directory="app/templates")

class ReportCorrection(BaseModel):
    plant_name: str
    disease_name: str

@router.get("/reports")
def xem_lich_su_kham(
    request: Request, 
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_current_user)
):
    if not current_user:
        return RedirectResponse(url="/login")
    reports = db.query(Report).filter(Report.user_id == current_user.id).order_by(desc(Report.created_at)).all()
    return templates.TemplateResponse(
        "history.html", 
        {"request": request, "reports": reports, "user": current_user}
    )

@router.get("/reports_data")
def api_get_reports(
    skip: int = 0, 
    limit: int = 100, 
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_current_user)
):
    if not current_user:
        return []
    reports = db.query(Report).filter(Report.user_id == current_user.id)\
                .order_by(desc(Report.created_at))\
                .offset(skip).limit(limit).all()
    result = []
    for r in reports:
        disease_name = r.disease_name or "Chưa xác định"
        result.append({
            "id": r.id,
            "image_path": r.image_path or "/static/images/placeholder.jpg",
            "disease_name": disease_name,
            "confidence": r.confidence or 0.0,
            "treatment_summary": r.treatment_summary or "",
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "user_id": r.user_id,
            "yolo_time": r.yolo_time,
            "total_time": r.total_time
        })
    return result

@router.get("/report/{report_id}")
def xem_chi_tiet_report(request: Request, report_id: int, db: Session = Depends(get_db)):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        return templates.TemplateResponse("404.html", {"request": request}, status_code=404)
    return templates.TemplateResponse(
        "report_detail.html", 
        {"request": request, "report": report}
    )

@router.api_route("/report/delete/{report_id}", methods=["POST", "DELETE"])
def delete_my_report(
    request: Request,
    report_id: int, 
    db: Session = Depends(get_db), 
    current_user: User = Depends(deps.get_current_active_user)
):
    report = db.query(Report).filter(Report.id == report_id, Report.user_id == current_user.id).first()
    if report:
        db.delete(report)
        db.commit()
        if request.method == "POST":
            return RedirectResponse(url="/api/reports", status_code=status.HTTP_303_SEE_OTHER)
        return {"detail": "Report deleted successfully"}
    raise HTTPException(status_code=404, detail="Report not found")

@router.post("/report/correct/{report_id}")
async def correct_my_report(
    report_id: int,
    correction: ReportCorrection,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_user)
):
    report = db.query(Report).filter(Report.id == report_id, Report.user_id == current_user.id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    # 1. Update report
    old_disease = report.disease_name
    display_name = f"{correction.plant_name}: {correction.disease_name}"
    report.disease_name = display_name
    
    # Avoid infinite recursion of "Đã sửa đổi" prefix
    clean_old_treatment = report.treatment_summary or ""
    
    # Kiểm tra xem label mới đã có phác đồ chưa
    new_treatment = None
    try:
        plant_label = normalize_label(correction.plant_name)
        disease_label = normalize_label(correction.disease_name)
        label = plant_label if (not disease_label or plant_label == disease_label) else f"{plant_label}__{disease_label}"
        
        if MAPPING_FILE.exists():
            with open(MAPPING_FILE, "r", encoding="utf-8") as f:
                mapping = json.load(f)
                if label in mapping and isinstance(mapping[label], dict):
                    new_treatment = mapping[label].get("treatment")
    except Exception as e:
        print(f"Error checking mapping: {e}")

    if not new_treatment or new_treatment == "Đang cập nhật...":
        new_treatment = "Đang cập nhật phác đồ điều trị từ AI..."

    if "**Đã sửa đổi bởi người dùng.**" not in clean_old_treatment:
        report.treatment_summary = f"**Đã sửa đổi bởi người dùng.**\n(Chẩn đoán gốc: {old_disease})\n\n{new_treatment}"
    else:
        # Nếu đã có tiền tố, chỉ thay thế phần nội dung sau tiền tố
        report.treatment_summary = f"**Đã sửa đổi bởi người dùng.**\n(Chẩn đoán gốc: {old_disease})\n\n{new_treatment}"
    
    report.is_incorrect = 1
    
    # 2. Add to Community Dataset for training
    
    filename = Path(report.image_path).name
    
    # Possible absolute paths for the source image
    possible_paths = [
        APP_DIR / "static" / "uploads" / filename,
        APP_DIR.parent / "data_community" / "images" / "train" / Path(report.image_path).parent.name / filename,
        APP_DIR.parent / "data_community" / "images" / "val" / Path(report.image_path).parent.name / filename
    ]
    
    image_bytes = None
    for p in possible_paths:
        if p.exists():
            try:
                with open(p, "rb") as f:
                    image_bytes = f.read()
                break
            except:
                continue
    
    if image_bytes:
        saved_path = save_community_image(image_bytes, correction.plant_name, correction.disease_name, source="correction")
        if saved_path:
            contribution = DatasetContribution(
                user_id=current_user.id,
                file_path=saved_path,
                description=f"Correction from Report #{report.id}: {display_name}",
                status="approved"
            )
            db.add(contribution)
            
            # Update correction label in report for tracking
            plant_label = normalize_label(correction.plant_name)
            disease_label = normalize_label(correction.disease_name)
            if not disease_label or plant_label == disease_label:
                full_label = plant_label
            else:
                full_label = f"{plant_label}__{disease_label}"
            report.correction_label = full_label

    db.commit()
    return {"success": True, "message": "Cảm ơn bạn! Báo cáo đã được cập nhật và lưu để cải thiện AI."}
