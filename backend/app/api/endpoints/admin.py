from fastapi import APIRouter, Depends, Request, Form, status, BackgroundTasks
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from pathlib import Path
from datetime import datetime
import asyncio
from app.db.session import get_db
from app.api import deps
from app.models.user import User
from app.models.report import Report
from app.models.dataset import DatasetContribution
from app.models.setting import SystemSetting
from pydantic import BaseModel
from app.services.training_service import training_service

class SettingsUpdate(BaseModel):
    confidence_threshold: float
    auto_train_enabled: bool
    training_interval_hours: int
    epochs: int
    batch_size: int

router = APIRouter()

APP_DIR = Path(__file__).resolve().parent.parent.parent
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))

GLOBAL_LOGS = []
def log_callback(msg):
    GLOBAL_LOGS.append(msg)
    if len(GLOBAL_LOGS) > 100:
        GLOBAL_LOGS.pop(0)

training_service.set_log_callback(log_callback)

@router.get("/")
def admin_dashboard(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user)
):
    total_users = db.query(User).count()
    total_reports = db.query(Report).count()
    total_datasets = db.query(DatasetContribution).count()
    recent_reports = db.query(Report).order_by(desc(Report.created_at)).limit(10).all()
    top_contributors = db.query(
        User.full_name, func.count(DatasetContribution.id).label('count')
    ).join(DatasetContribution).group_by(User.id).order_by(desc('count')).limit(5).all()
    top_reporters = db.query(
        User.full_name, func.count(Report.id).label('count')
    ).join(Report).group_by(User.id).order_by(desc('count')).limit(5).all()
    settings = db.query(SystemSetting).first()
    if not settings:
        settings = SystemSetting()
        db.add(settings)
        db.commit()
    status_str = "training" if training_service.is_training else "idle"
    if not training_service.is_training and GLOBAL_LOGS:
        last_log = GLOBAL_LOGS[-1].lower()
        if "thành công" in last_log or "successfully" in last_log:
            status_str = "completed"
        elif "thất bại" in last_log or "lỗi" in last_log or "failed" in last_log or "error" in last_log:
            status_str = "failed"
    return templates.TemplateResponse(
        "admin/dashboard.html",
        {
            "request": request,
            "user": current_user,
            "stats": {
                "users": total_users,
                "reports": total_reports,
                "datasets": total_datasets
            },
            "recent_reports": recent_reports,
            "top_contributors": top_contributors,
            "top_reporters": top_reporters,
            "settings": settings,
            "training_state": {
                "status": status_str,
                "progress": 0,
                "logs": GLOBAL_LOGS
            }
        }
    )

@router.get("/api/dashboard")
def get_admin_dashboard_data(
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user)
):
    total_users = db.query(User).count()
    total_reports = db.query(Report).count()
    total_datasets = db.query(DatasetContribution).count()
    recent_reports_data = db.query(Report).order_by(desc(Report.created_at)).limit(10).all()
    recent_reports = []
    for r in recent_reports_data:
        recent_reports.append({
            "id": r.id,
            "created_at": r.created_at,
            "disease_name": r.disease_name,
            "image_path": r.image_path,
            "confidence": r.confidence,
            "treatment_summary": r.treatment_summary,
            "user_id": r.user_id,
            "user_name": r.owner.full_name if r.owner else "Khách"
        })
    top_contributors = db.query(
        User.full_name, func.count(DatasetContribution.id).label('count')
    ).join(DatasetContribution).group_by(User.id).order_by(desc('count')).limit(5).all()
    top_reporters = db.query(
        User.full_name, func.count(Report.id).label('count')
    ).join(Report).group_by(User.id).order_by(desc('count')).limit(5).all()
    settings = db.query(SystemSetting).first()
    if not settings:
        settings = SystemSetting()
        db.add(settings)
        db.commit()
    return {
        "stats": {
            "users": total_users,
            "reports": total_reports,
            "datasets": total_datasets
        },
        "recent_reports": recent_reports,
        "top_contributors": [{"full_name": c.full_name, "count": c.count} for c in top_contributors],
        "top_reporters": [{"full_name": c.full_name, "count": c.count} for c in top_reporters],
        "settings": settings
    }

@router.post("/settings/update")
def update_settings(
    request: Request,
    confidence_threshold: float = Form(...),
    auto_train_enabled: bool = Form(False),
    training_interval_hours: int = Form(...),
    epochs: int = Form(...),
    batch_size: int = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user)
):
    settings = db.query(SystemSetting).first()
    if not settings:
        settings = SystemSetting()
        db.add(settings)
    settings.confidence_threshold = confidence_threshold
    settings.auto_train_enabled = auto_train_enabled
    settings.training_interval_hours = training_interval_hours
    settings.epochs = epochs
    settings.batch_size = batch_size
    db.commit()
    return RedirectResponse(url="/admin", status_code=status.HTTP_302_FOUND)

@router.post("/api/settings/update")
def update_settings_api(
    settings_in: SettingsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user)
):
    settings = db.query(SystemSetting).first()
    if not settings:
        settings = SystemSetting()
        db.add(settings)
    settings.confidence_threshold = settings_in.confidence_threshold
    settings.auto_train_enabled = settings_in.auto_train_enabled
    settings.training_interval_hours = settings_in.training_interval_hours
    settings.epochs = settings_in.epochs
    settings.batch_size = settings_in.batch_size
    db.commit()
    return {"status": "success", "message": "Cài đặt đã được cập nhật"}

@router.post("/train/start")
async def start_training(
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user)
):
    if training_service.is_training:
         return JSONResponse({"status": "error", "message": "Quá trình huấn luyện đang diễn ra"}, status_code=400)
    settings = db.query(SystemSetting).first()
    epochs = settings.epochs if settings else 10
    batch_size = settings.batch_size if settings else 16
    GLOBAL_LOGS.clear()
    success = training_service.trigger_training(epochs=epochs, batch_size=batch_size, manual=True)
    if success:
        return JSONResponse({"status": "success", "message": "Đã bắt đầu quy trình huấn luyện"})
    return JSONResponse({"status": "error", "message": "Không thể bắt đầu huấn luyện"}, status_code=500)

@router.post("/train/stop")
def stop_training(
    current_user: User = Depends(deps.get_current_admin_user)
):
    if not training_service.is_training:
        return JSONResponse({"status": "error", "message": "Không có quá trình huấn luyện nào đang chạy"}, status_code=400)
    success = training_service.stop_training()
    if success:
        return JSONResponse({"status": "success", "message": "Đã gửi yêu cầu dừng huấn luyện"})
    return JSONResponse({"status": "error", "message": "Không thể dừng huấn luyện"}, status_code=500)

@router.get("/train/status")
def get_training_status(current_user: User = Depends(deps.get_current_admin_user)):
    status_str = "training" if training_service.is_training else "idle"
    if not training_service.is_training and GLOBAL_LOGS:
        last_log = GLOBAL_LOGS[-1].lower()
        if "thành công" in last_log or "successfully" in last_log:
            status_str = "completed"
        elif "thất bại" in last_log or "lỗi" in last_log or "failed" in last_log or "error" in last_log:
            status_str = "failed"
    return JSONResponse({
        "status": status_str,
        "progress": 0,
        "logs": GLOBAL_LOGS
    })

@router.post("/delete_report/{report_id}")
def delete_report(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user)
):
    report = db.query(Report).filter(Report.id == report_id).first()
    if report:
        db.delete(report)
        db.commit()
    return RedirectResponse(url="/admin", status_code=status.HTTP_302_FOUND)

@router.delete("/api/delete_report/{report_id}")
def delete_report_api(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user)
):
    report = db.query(Report).filter(Report.id == report_id).first()
    if report:
        db.delete(report)
        db.commit()
        return {"status": "success", "message": "Đã xóa báo cáo"}
    return JSONResponse({"status": "error", "message": "Không tìm thấy báo cáo"}, status_code=404)

@router.post("/delete_user_history/{user_id}")
def delete_user_history(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user)
):
    db.query(Report).filter(Report.user_id == user_id).delete()
    db.commit()
    return RedirectResponse(url="/admin", status_code=status.HTTP_302_FOUND)
