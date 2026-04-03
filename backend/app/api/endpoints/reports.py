from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app.api import deps
from app.db.session import get_db
from app.models.report import Report
from app.models.user import User
from app.services.data_collection import data_collector
from app.services.knowledge_base_service import knowledge_base_service
from app.utils.data_utils import build_class_label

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
        label = build_class_label(correction.plant_name, correction.disease_name)
        mapping = knowledge_base_service.get_mapping(db)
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
    
    # 2. Add to review queue để admin duyệt trước khi đưa vào training
    
    image_bytes = data_collector.resolve_report_image_bytes(report)
    if image_bytes:
        feedback = data_collector.save_feedback(
            db,
            image_path_relative=report.image_path,
            ai_pred=old_disease,
            user_correct=f"{correction.plant_name}__{correction.disease_name}",
            plant_name=correction.plant_name,
            disease_name=correction.disease_name,
            report_id=report.id,
        )
        if feedback:
            report.correction_label = build_class_label(correction.plant_name, correction.disease_name)

    db.commit()
    return {
        "success": True,
        "message": "Cảm ơn bạn. Báo cáo đã được cập nhật và chuyển vào hàng chờ duyệt dữ liệu.",
    }
