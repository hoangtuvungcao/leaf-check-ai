import unicodedata
import re
import os
from pathlib import Path
from PIL import Image
import io
import time
import shutil
import random
import glob
import uuid
import json

# Xác định đường dẫn gốc (từ file này: app/utils/data_utils.py -> app/utils -> app -> backend)
# Backend Dir là cha của app
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
DATA_COMMUNITY_DIR = BACKEND_DIR / "data_community"
IMAGES_TRAIN_DIR = DATA_COMMUNITY_DIR / "images" / "train"
IMAGES_VAL_DIR = DATA_COMMUNITY_DIR / "images" / "val"
MAPPING_FILE = BACKEND_DIR / "app" / "core" / "disease_mapping.json"
APP_DIR = BACKEND_DIR / "app"

def _background_ai_update(label: str, display_name: str):
    # Hàm chạy ngầm để lấy thông tin từ AI
    try:
        # Đợi 2 giây để đảm bảo request chính đã commit database
        import time
        time.sleep(2)
        
        from app.services.gemini_service import chuyen_gia
        import json
        
        print(f"--- [Background AI] Đang lấy thông tin chuyên sâu cho: {display_name} (label: {label}) ---")
        ai_info = chuyen_gia.lay_thong_tin_chuan(label, display_name)
        
        if ai_info:
            # 1. Cập nhật mapping file
            with open(MAPPING_FILE, "r", encoding="utf-8") as f:
                mapping = json.load(f)
            
            mapping[label] = ai_info
            
            with open(MAPPING_FILE, "w", encoding="utf-8") as f:
                json.dump(mapping, f, ensure_ascii=False, indent=4)
            print(f"--- [Background AI] Đã cập nhật xong mapping cho {label} ---")

            # 2. Cập nhật các bản ghi Report trong Database mang label này
            try:
                from app.db.session import SessionLocal
                from app.models.report import Report
                
                db = SessionLocal()
                # Chuẩn hóa display_name để so khớp (trim khoảng trắng)
                dn = display_name.strip()
                
                # Tìm các report có disease_name khớp với display_name này 
                # (Tối ưu: Chỉ quét các bản ghi mang placeholder đặc trưng)
                placeholders = [
                    "Đã đóng góp dữ liệu mới.",
                    "Đang cập nhật phác đồ điều trị từ AI...",
                    "Đang cập nhật..."
                ]
                
                reports_to_update = db.query(Report).filter(
                    Report.disease_name == dn,
                    Report.treatment_summary.in_(placeholders) | 
                    Report.treatment_summary.like("%Đang cập nhật phác đồ điều trị từ AI...%")
                ).all()
                
                print(f"--- [Background AI] Tìm thấy {len(reports_to_update)} báo cáo cần cập nhật cho [{dn}] ---")
                
                if reports_to_update:
                    new_treatment = ai_info.get("treatment", "Không có thông tin điều trị.")
                    for report in reports_to_update:
                        if report.treatment_summary and "Đang cập nhật phác đồ điều trị từ AI..." in report.treatment_summary:
                            # Giữ lại tiền tố "Đã sửa đổi bởi người dùng" nếu có
                            report.treatment_summary = report.treatment_summary.replace(
                                "Đang cập nhật phác đồ điều trị từ AI...",
                                new_treatment
                            )
                        else:
                            report.treatment_summary = new_treatment
                    db.commit()
                    print(f"--- [Background AI] Đã cập nhật xong phác đồ cho {len(reports_to_update)} báo cáo ---")
                db.close()
            except Exception as db_e:
                print(f"Lỗi khi cập nhật database trong background: {db_e}")
        else:
            print(f"--- [Background AI] Không lấy được thông tin từ AI cho {display_name} ---")

    except Exception as e:
        print(f"Lỗi khi chạy AI: {e}")

def update_disease_mapping(label: str, display_name: str):
    # Cập nhật mapping cơ bản lập tức để Backend có tên hiển thị ngay
    import json
    import threading

    if not MAPPING_FILE.exists():
        mapping = {}
    else:
        try:
            with open(MAPPING_FILE, "r", encoding="utf-8") as f:
                mapping = json.load(f)
        except Exception:
            mapping = {}

    needs_ai = False
    
    if label not in mapping or isinstance(mapping[label], str):
        # Tạo placeholder lập tức
        mapping[label] = {
            "name": display_name,
            "description": f"Dữ liệu cộng đồng cho {display_name}.",
            "treatment": "Đang cập nhật phác đồ điều trị từ AI..."
        }
        needs_ai = True
        with open(MAPPING_FILE, "w", encoding="utf-8") as f:
            json.dump(mapping, f, ensure_ascii=False, indent=4)
    elif mapping[label].get("treatment") in ["Đang cập nhật...", "Đang cập nhật phác đồ điều trị từ AI...", "Đã đóng góp dữ liệu mới."]:
        needs_ai = True

    # Nếu cần thông tin chuyên sâu, chạy ngầm để không bắt người dùng đợi
    if needs_ai:
        thread = threading.Thread(target=_background_ai_update, args=(label, display_name))
        thread.start()

def ensure_directories():
    #Đảm bảo các thư mục cần thiết tồn tại
    IMAGES_TRAIN_DIR.mkdir(parents=True, exist_ok=True)

def normalize_label(text: str) -> str:
    #Chuyển đổi tên cây/bệnh tiếng Việt sang label chuẩn cho folder.
    #Ví dụ: "Cây Xoài - Bệnh Thán Thư" -> "cay_xoai_benh_than_thu"
    if not text:
        return "unknown"
    
    # 0. Thay thế các ký tự đặc biệt Tiếng Việt không thể tách dấu bằng NFKD
    text = text.replace('đ', 'd').replace('Đ', 'D')
    
    # 1. Unicode Normalize (NFKD) để tách dấu
    text = unicodedata.normalize('NFKD', text)
    # 2. Encode sang ASCII, bỏ qua lỗi (mất dấu)
    text = text.encode('ascii', 'ignore').decode('utf-8')
    # 3. Lowercase
    text = text.lower()
    # 4. Thay thế ký tự không phải chữ/số bằng _
    text = re.sub(r'[^a-z0-9]+', '_', text)
    # 5. Xóa _ ở đầu/cuối
    text = text.strip('_')
    
    return text

def save_community_image(image_bytes: bytes, plant_name: str, disease_name: str, source: str = "upload") -> str:
    #Lưu ảnh vào folder data_community/images/train/<label>/
    #Sử dụng UUID để đảm bảo không bị trùng tên khi có nhiều concurrent requests.
    #Trả về đường dẫn tuyệt đối của file.
    ensure_directories()
    
    # Validation cơ bản
    if len(image_bytes) < 100: # File quá nhỏ (rác)
        print("Error: Image too small")
        return None
        
    # Tạo label chuẩn
    plant_label = normalize_label(plant_name)
    disease_label = normalize_label(disease_name)
    
    # Nếu plant và disease giống nhau hoặc disease rỗng, dùng plant
    if not disease_label or plant_label == disease_label:
        full_label = plant_label
    else:
        full_label = f"{plant_label}__{disease_label}"
    
    # Tạo folder class (cả train và val)
    class_dir = IMAGES_TRAIN_DIR / full_label
    class_dir.mkdir(exist_ok=True, parents=True)
    
    # Tạo folder val tương ứng để cấu trúc hoàn chỉnh
    val_class_dir = IMAGES_VAL_DIR / full_label
    val_class_dir.mkdir(exist_ok=True, parents=True)
    
    # Tạo tên file: uuid_source.jpg (UUID đảm bảo duy nhất 100%)
    unique_id = uuid.uuid4().hex
    filename = f"{unique_id}_{source}.jpg"
    file_path = class_dir / filename
    
    # Lưu ảnh
    try:
        image = Image.open(io.BytesIO(image_bytes))
        # Convert to RGB if RGBA (để lưu JPG)
        if image.mode in ("RGBA", "P"):
            image = image.convert("RGB")
            
        image.save(file_path, "JPEG", quality=90)
        print(f" Saved community image to {file_path}")
        
        # Tự động cập nhật mapping
        display_name = f"{plant_name}: {disease_name}"
        update_disease_mapping(full_label, display_name)
        
        return str(file_path)
    except Exception as e:
        print(f"Error saving image: {e}")
        return None
