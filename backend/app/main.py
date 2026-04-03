from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.api import deps
from app.api.api import api_router
from app.core.config import cai_dat
from app.db.session import Base, engine, get_db
from app import models as _models  # noqa: F401
from app.models.user import User
from app.services.ai_service import bo_phan_loai
from app.services.gemini_service import chuyen_gia
from app.services.settings_service import settings_service
from app.services.training_service import training_service
from scripts.schema_sync import run_schema_sync

THU_MUC_GOC = Path(__file__).resolve().parent

app = FastAPI(
    title="Leaf-Check AI",
    description="Ứng dụng nhận diện bệnh hại lá cây - CLB Tin học TNU",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://bacsycay.click/",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(THU_MUC_GOC / "static")), name="static")
app.mount(
    "/media",
    StaticFiles(directory=str(THU_MUC_GOC.parent / "data_community")),
    name="media",
)

cac_template = Jinja2Templates(directory=str(THU_MUC_GOC / "templates"))

Base.metadata.create_all(bind=engine)
run_schema_sync()


@app.on_event("startup")
async def startup_event() -> None:
    cai_dat.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    bo_phan_loai.ensure_model_ready(raise_on_error=cai_dat.REQUIRE_MODEL_ON_STARTUP)


app.include_router(api_router, prefix="/api")

from app.api.endpoints import auth, admin

app.include_router(auth.router, tags=["auth"])
app.include_router(admin.router, prefix="/admin", tags=["admin"])


@app.get("/")
async def trang_chu(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_current_user),
):
    return cac_template.TemplateResponse(
        "index.html",
        {"request": request, "title": "Leaf-Check AI - Trang chủ", "user": current_user},
    )


@app.get("/contribute")
async def trang_dong_gop(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_current_user),
):
    return cac_template.TemplateResponse(
        "contribute.html",
        {
            "request": request,
            "title": "Đóng góp dữ liệu - Leaf-Check AI",
            "user": current_user,
        },
    )


@app.get("/downloads")
async def trang_tai_ve(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_current_user),
):
    return cac_template.TemplateResponse(
        "downloads.html",
        {"request": request, "title": "Tải app Android - Leaf-Check AI", "user": current_user},
    )


@app.get("/download/apk")
async def download_apk():
    duong_dan_apk = THU_MUC_GOC / "static" / "downloads" / "leaf_check_ai.apk"
    if duong_dan_apk.exists():
        from fastapi.responses import FileResponse

        return FileResponse(
            path=duong_dan_apk,
            filename="leaf_check_ai.apk",
            media_type="application/vnd.android.package-archive",
        )
    return {"error": "File không tồn tại"}


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return RedirectResponse(url="/static/favicon.svg", status_code=307)


@app.get("/health")
def kiem_tra_suc_khoe(db: Session = Depends(get_db)):
    latest_report = training_service.get_latest_report()
    latest_run = training_service.get_latest_run(db)
    next_run_at = training_service.get_next_run_at(db)
    effective_settings = settings_service.get_effective(db)
    return {
        "status": "ok",
        "message": "Hệ thống đang hoạt động",
        "model_ready": bo_phan_loai.model is not None,
        "model_path": str(bo_phan_loai.model_path) if bo_phan_loai.model_path else None,
        "model_error": bo_phan_loai.model_load_error,
        "gemini_available": chuyen_gia.is_available,
        "latest_training_report_path": str(cai_dat.TRAINING_REPORT_PATH),
        "latest_training_report_generated_at": latest_report.get("generated_at") if latest_report else None,
        "training_run": {
            "id": latest_run.id if latest_run else None,
            "status": latest_run.status if latest_run else "idle",
            "progress": round(float(latest_run.progress), 2) if latest_run else 0,
        },
        "scheduler": {
            "enabled": effective_settings.auto_train_enabled,
            "next_run_at": next_run_at.isoformat() if next_run_at else None,
        },
    }
