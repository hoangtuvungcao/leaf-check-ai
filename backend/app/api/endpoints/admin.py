import json
import time
from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import RedirectResponse, JSONResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, desc
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.db.session import SessionLocal, get_db
from app.api import deps
from app.models.dataset import DatasetContribution
from app.models.report import Report
from app.models.setting import SystemSetting
from app.models.training import TrainingRun
from app.models.user import User
from app.core.config import cai_dat
from app.services.ai_service import bo_phan_loai
from app.utils.observability import get_runtime_observability_snapshot
from app.services.review_service import review_service
from app.services.settings_service import settings_service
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

def _resolve_training_status(run: TrainingRun | None) -> str:
    if run is None:
        return "idle"
    return run.status or "idle"


def _build_training_status_payload(db: Session) -> dict:
    latest_run = training_service.get_latest_run(db)
    status_str = _resolve_training_status(latest_run)
    latest_report = training_service.get_latest_report()
    audit_report = None
    if cai_dat.DATA_AUDIT_REPORT_PATH.exists():
        try:
            with open(cai_dat.DATA_AUDIT_REPORT_PATH, "r", encoding="utf-8") as file_obj:
                audit_report = json.load(file_obj)
        except Exception:
            audit_report = None
    effective_settings = settings_service.get_effective(db)
    last_success_at = training_service.get_last_success_at(db)
    next_run_at = training_service.get_next_run_at(db)
    review_summary = review_service.pending_queue_summary(db)
    queue_lag_ms = None
    if latest_run and latest_run.requested_at and latest_run.started_at:
        queue_lag_ms = int((latest_run.started_at - latest_run.requested_at).total_seconds() * 1000)
    latest_metrics = ((latest_report or {}).get("evaluation", {}) or {})
    candidate_metrics = latest_metrics.get("candidate") or {}
    current_metrics = latest_metrics.get("current_production") or {}
    runtime_observability = get_runtime_observability_snapshot()

    return {
        "status": status_str,
        "progress": round(float(latest_run.progress), 2) if latest_run else 0,
        "logs": training_service.get_recent_logs(db, latest_run),
        "report": latest_report,
        "run": {
            "id": latest_run.id if latest_run else None,
            "status": latest_run.status if latest_run else None,
            "trigger_source": latest_run.trigger_source if latest_run else None,
            "progress": round(float(latest_run.progress), 2) if latest_run else 0,
            "current_stage": latest_run.current_stage if latest_run else None,
            "summary": latest_run.summary if latest_run else None,
            "error_message": latest_run.error_message if latest_run else None,
            "requested_at": latest_run.requested_at.isoformat() if latest_run and latest_run.requested_at else None,
            "started_at": latest_run.started_at.isoformat() if latest_run and latest_run.started_at else None,
            "completed_at": latest_run.completed_at.isoformat() if latest_run and latest_run.completed_at else None,
            "epochs": latest_run.epochs if latest_run else None,
            "batch_size": latest_run.batch_size if latest_run else None,
            "report_path": latest_run.report_path if latest_run else None,
            "model_path": latest_run.model_path if latest_run else None,
            "cancel_requested": latest_run.cancel_requested if latest_run else False,
        },
        "health": {
            "model_ready": bo_phan_loai.model is not None,
            "model_path": str(bo_phan_loai.model_path) if bo_phan_loai.model_path else None,
            "model_error": bo_phan_loai.model_load_error,
            "require_model_on_startup": cai_dat.REQUIRE_MODEL_ON_STARTUP,
            "audit_report_path": str(cai_dat.DATA_AUDIT_REPORT_PATH),
            "training_report_path": str(cai_dat.TRAINING_REPORT_PATH),
            "active_model": {
                "path": str(bo_phan_loai.model_path) if bo_phan_loai.model_path else None,
                "ready": bo_phan_loai.model is not None,
            },
            "quality_gate": {
                "confidence_threshold": effective_settings.confidence_threshold,
                "margin_threshold": cai_dat.CLASSIFICATION_MARGIN_THRESHOLD,
                "min_width": cai_dat.QUALITY_MIN_WIDTH,
                "min_height": cai_dat.QUALITY_MIN_HEIGHT,
                "min_brightness": cai_dat.QUALITY_MIN_BRIGHTNESS,
                "max_brightness": cai_dat.QUALITY_MAX_BRIGHTNESS,
                "min_contrast": cai_dat.QUALITY_MIN_CONTRAST,
                "min_edge_score": cai_dat.QUALITY_MIN_EDGE_SCORE,
                "stability_confidence_trigger": cai_dat.PREDICTION_STABILITY_TRIGGER_CONFIDENCE,
                "stability_margin_trigger": cai_dat.PREDICTION_STABILITY_TRIGGER_MARGIN,
            },
        },
        "scheduler": {
            "enabled": effective_settings.auto_train_enabled,
            "last_success_at": last_success_at.isoformat() if last_success_at else None,
            "next_run_at": next_run_at.isoformat() if next_run_at else None,
            "interval_hours": effective_settings.training_interval_hours,
            "worker_poll_seconds": cai_dat.TRAINING_WORKER_POLL_SECONDS,
        },
        "metrics": {
            "queue_lag_ms": queue_lag_ms,
            "promotion_metric": (latest_report or {}).get("promotion", {}).get("metric") if latest_report else None,
            "candidate_test_macro_f1": (candidate_metrics.get("test") or {}).get("macro_f1"),
            "current_test_macro_f1": (current_metrics.get("test") or {}).get("macro_f1"),
        },
        "audit_summary": {
            "class_count": audit_report.get("class_count") if audit_report else None,
            "unique_images": audit_report.get("unique_images") if audit_report else None,
            "duplicate_groups": audit_report.get("duplicate_groups") if audit_report else None,
            "broken_files": len(audit_report.get("broken_files", [])) if audit_report else None,
            "imbalance_ratio": audit_report.get("imbalance_ratio") if audit_report else None,
            "rare_classes": audit_report.get("rare_classes") if audit_report else None,
        },
        "review_queue": review_summary,
        "observability": runtime_observability,
    }

@router.get("/")
def admin_dashboard(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user),
):
    total_users = db.query(User).count()
    total_reports = db.query(Report).count()
    total_datasets = db.query(DatasetContribution).count()
    recent_reports = db.query(Report).order_by(desc(Report.created_at)).limit(10).all()
    top_contributors = db.query(
        User.full_name, func.count(DatasetContribution.id).label('count')
    ).join(
        DatasetContribution,
        DatasetContribution.user_id == User.id,
    ).group_by(User.id).order_by(desc('count')).limit(5).all()
    top_reporters = db.query(
        User.full_name, func.count(Report.id).label('count')
    ).join(Report).group_by(User.id).order_by(desc('count')).limit(5).all()
    settings = settings_service.get_or_create(db)
    training_status = _build_training_status_payload(db)
    return templates.TemplateResponse(
        "admin/dashboard.html",
        {
            "request": request,
            "user": current_user,
            "stats": {
                "users": total_users,
                "reports": total_reports,
                "datasets": total_datasets,
            },
            "recent_reports": recent_reports,
            "top_contributors": top_contributors,
            "top_reporters": top_reporters,
            "settings": settings,
            "training_state": training_status,
        },
    )

@router.get("/api/dashboard")
def get_admin_dashboard_data(
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user),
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
    ).join(
        DatasetContribution,
        DatasetContribution.user_id == User.id,
    ).group_by(User.id).order_by(desc('count')).limit(5).all()
    top_reporters = db.query(
        User.full_name, func.count(Report.id).label('count')
    ).join(Report).group_by(User.id).order_by(desc('count')).limit(5).all()
    settings = settings_service.get_or_create(db)
    return {
        "stats": {
            "users": total_users,
            "reports": total_reports,
            "datasets": total_datasets,
        },
        "recent_reports": recent_reports,
        "top_contributors": [{"full_name": c.full_name, "count": c.count} for c in top_contributors],
        "top_reporters": [{"full_name": c.full_name, "count": c.count} for c in top_reporters],
        "settings": settings,
        "training_state": _build_training_status_payload(db),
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
    current_user: User = Depends(deps.get_current_admin_user),
):
    settings = settings_service.get_or_create(db)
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
    current_user: User = Depends(deps.get_current_admin_user),
):
    settings = settings_service.get_or_create(db)
    settings.confidence_threshold = settings_in.confidence_threshold
    settings.auto_train_enabled = settings_in.auto_train_enabled
    settings.training_interval_hours = settings_in.training_interval_hours
    settings.epochs = settings_in.epochs
    settings.batch_size = settings_in.batch_size
    db.commit()
    return {"status": "success", "message": "Cài đặt đã được cập nhật"}

@router.post("/train/start")
async def start_training(
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user),
):
    settings = db.query(SystemSetting).first()
    epochs = settings.epochs if settings else cai_dat.DEFAULT_EPOCHS
    batch_size = settings.batch_size if settings else cai_dat.DEFAULT_BATCH_SIZE
    run = training_service.enqueue_training(
        db,
        trigger_source="manual",
        requested_by_user_id=current_user.id,
        epochs=epochs,
        batch_size=batch_size,
    )
    if run is None:
        return JSONResponse(
            {"status": "error", "message": "Đã có run đang chờ hoặc đang huấn luyện"},
            status_code=400,
        )
    return JSONResponse(
        {
            "status": "success",
            "message": f"Đã tạo training run #{run.id}. Worker sẽ xử lý ngay khi online.",
            "run_id": run.id,
        }
    )

@router.post("/train/stop")
def stop_training(
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user),
):
    run = training_service.request_stop(db)
    if run is None:
        return JSONResponse(
            {"status": "error", "message": "Không có training run đang chờ hoặc đang chạy"},
            status_code=400,
        )
    return JSONResponse(
        {
            "status": "success",
            "message": f"Đã gửi yêu cầu dừng cho training run #{run.id}",
            "run_id": run.id,
        }
    )

@router.get("/train/status")
def get_training_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user),
):
    return JSONResponse(_build_training_status_payload(db))


@router.get("/train/stream")
def stream_training_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user),
):
    del db
    del current_user

    def event_generator():
        last_payload = None
        while True:
            local_db = SessionLocal()
            try:
                payload = _build_training_status_payload(local_db)
                serialized = json.dumps(payload, ensure_ascii=False)
                if serialized != last_payload:
                    yield f"data: {serialized}\n\n"
                    last_payload = serialized
            finally:
                local_db.close()
            time.sleep(1)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

@router.post("/delete_report/{report_id}")
def delete_report(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user),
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
    current_user: User = Depends(deps.get_current_admin_user),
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
    current_user: User = Depends(deps.get_current_admin_user),
):
    db.query(Report).filter(Report.user_id == user_id).delete()
    db.commit()
    return RedirectResponse(url="/admin", status_code=status.HTTP_302_FOUND)
