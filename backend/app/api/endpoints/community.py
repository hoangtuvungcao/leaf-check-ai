from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from sqlalchemy.orm import Session
from app.utils.data_utils import save_community_image
from app.api import deps
from app.db.session import get_db
from app.models.dataset import DatasetContribution
from app.models.user import User
from typing import Optional
from pathlib import Path
import os
import json
from app.utils.data_utils import DATA_COMMUNITY_DIR, IMAGES_TRAIN_DIR, MAPPING_FILE, normalize_label
from app.models.report import Report

router = APIRouter()

@router.post("/upload")
async def upload_community_data(
    file: UploadFile = File(...),
    plant_name: str = Form(...),
    disease_name: str = Form(...),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(deps.get_current_user)
):
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
    try:
        image_bytes = await file.read()
        saved_path = save_community_image(image_bytes, plant_name, disease_name, source="community")
        if not saved_path:
            raise HTTPException(status_code=500, detail="Failed to save image")
        contribution = DatasetContribution(
            user_id=current_user.id if current_user else None,
            file_path=saved_path,
            description=f"Cây: {plant_name}, Bệnh: {disease_name}",
            status="approved"
        )
        db.add(contribution)
        display_name = f"{plant_name}: {disease_name}"
        try:
            rel_path = f"/media/{Path(saved_path).relative_to(DATA_COMMUNITY_DIR).as_posix()}"
        except:
            rel_path = saved_path

        # Kiểm tra xem đã có thông tin mapping chưa để lấy phác đồ ngay
        treatment = "Đang cập nhật phác đồ điều trị từ AI..."
        try:
            plant_label = normalize_label(plant_name)
            disease_label = normalize_label(disease_name)
            if not disease_label or plant_label == disease_label:
                label = plant_label
            else:
                label = f"{plant_label}__{disease_label}"
                
            if MAPPING_FILE.exists():
                with open(MAPPING_FILE, "r", encoding="utf-8") as f:
                    mapping = json.load(f)
                    if label in mapping and isinstance(mapping[label], dict):
                        m_treatment = mapping[label].get("treatment")
                        if m_treatment and m_treatment not in ["Đang cập nhật...", "Đã đóng góp dữ liệu mới.", "Đang cập nhật phác đồ điều trị từ AI..."]:
                            treatment = m_treatment
        except:
            pass

        new_report = Report(
            image_path=rel_path,
            disease_name=display_name,
            confidence=1.0,
            treatment_summary=treatment,
            user_id=current_user.id if current_user else None
        )
        db.add(new_report)
        db.commit()
        return {"success": True, "message": "Đóng góp thành công! Dữ liệu đã được thêm vào lịch sử và kho training."}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error: {e}")

@router.get("/list")
async def list_community_data():
    try:
        results = []
        if not IMAGES_TRAIN_DIR.exists():
             return []
        for class_dir in IMAGES_TRAIN_DIR.iterdir():
            if class_dir.is_dir():
                label = class_dir.name
                for img_file in class_dir.glob("*.[jJ][pP][gG]"):
                     url = f"/media/images/train/{label}/{img_file.name}"
                     results.append({
                         "url": url,
                         "label": label,
                         "filename": img_file.name
                     })
        return results
    except Exception as e:
        print(f"Error listing community data: {e}")
        return []

@router.get("/metadata")
async def get_community_metadata():
    try:
        plants = set()
        diseases = set()
        if MAPPING_FILE.exists():
            with open(MAPPING_FILE, "r", encoding="utf-8") as f:
                mapping = json.load(f)
                for info in mapping.values():
                    if isinstance(info, dict) and "name" in info:
                        display_name = info["name"]
                        if ":" in display_name:
                            p, d = display_name.split(":", 1)
                            plants.add(p.strip())
                            diseases.add(d.strip())
                        else:
                            plants.add(display_name.strip())
        return {
            "plants": sorted(list(plants)),
            "diseases": sorted(list(diseases))
        }
    except Exception as e:
        print(f"Error getting metadata: {e}")
        return {"plants": [], "diseases": []}

@router.delete("/delete")
async def delete_community_image(
    file_path: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_admin_user)
):
    try:
        if file_path.startswith("/media/"):
            rel_path = file_path.replace("/media/", "", 1)
            abs_path = DATA_COMMUNITY_DIR / rel_path
        else:
            abs_path = Path(file_path)
        if abs_path.exists():
            os.remove(abs_path)
            return {"success": True, "message": "Đã xóa ảnh thành công."}
        else:
            raise HTTPException(status_code=404, detail=f"Không tìm thấy file tại {abs_path}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi xóa: {e}")
