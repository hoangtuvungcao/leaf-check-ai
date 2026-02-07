from fastapi import FastAPI, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path
from sqlalchemy.orm import Session
from typing import Optional
from app.db.session import get_db
from app.models.user import User
from app.api import deps
from app.db.session import engine, Base
from app.api.api import api_router
from app.services.training_service import start_scheduler
from app.models.user import User
from app.models.report import Report
from app.models.dataset import DatasetContribution
from app.models.setting import SystemSetting

THU_MUC_GOC = Path(__file__).resolve().parent

app = FastAPI(
    title="Leaf-Check AI",
    description="Ứng dụng nhận diện bệnh hại lá cây - CLB Tin học TNU",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://bacsycay.click/",
        "http://localhost:5000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(THU_MUC_GOC / "static")), name="static")
app.mount("/media", StaticFiles(directory=str(THU_MUC_GOC.parent / "data_community")), name="media")

cac_template = Jinja2Templates(directory=str(THU_MUC_GOC / "templates"))

Base.metadata.create_all(bind=engine)

@app.on_event("startup")
async def startup_event():
    start_scheduler()

app.include_router(api_router, prefix="/api")

from app.api.endpoints import auth, admin
app.include_router(auth.router, tags=["auth"])
app.include_router(admin.router, prefix="/admin", tags=["admin"])

@app.get("/")
async def trang_chu(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_current_user)
):
    return cac_template.TemplateResponse(
        "index.html", 
        {"request": request, "title": "Leaf-Check AI - Trang chủ", "user": current_user}
    )

@app.get("/contribute")
async def trang_dong_gop(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_current_user)
):
    return cac_template.TemplateResponse(
        "contribute.html", 
        {"request": request, "title": "Đóng góp dữ liệu - Leaf-Check AI", "user": current_user}
    )

@app.get("/downloads")
async def trang_tai_ve(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_current_user)
):
    return cac_template.TemplateResponse(
        "downloads.html", 
        {"request": request, "title": "Tải app Android - Leaf-Check AI", "user": current_user}
    )

@app.get("/download/apk")
async def download_apk():
    duong_dan_apk = THU_MUC_GOC / "static" / "downloads" / "leaf_check_ai.apk"
    if duong_dan_apk.exists():
        from fastapi.responses import FileResponse
        return FileResponse(
            path=duong_dan_apk,
            filename="leaf_check_ai.apk",
            media_type="application/vnd.android.package-archive"
        )
    return {"error": "File không tồn tại"}

@app.get("/health")
def kiem_tra_suc_khoe():
    return {
        "status": "ok", 
        "message": "Hệ thống đang hoạt động"
    }
