import os
import sys
import json
from pathlib import Path

# Thêm đường dẫn backend vào sys.path để import được app
backend_dir = Path(__file__).resolve().parent.parent
sys.path.append(str(backend_dir))

from app.db.session import SessionLocal
from app.models.report import Report
from app.models.user import User
from app.models.dataset import DatasetContribution
from app.utils.data_utils import MAPPING_FILE

def sync_reports():
    print("---  Bắt đầu đồng bộ hóa phác đồ điều trị từ mapping file ---")
    
    if not MAPPING_FILE.exists():
        print(f" Không tìm thấy file mapping tại {MAPPING_FILE}")
        return

    with open(MAPPING_FILE, "r", encoding="utf-8") as f:
        mapping = json.load(f)

    db = SessionLocal()
    try:
        # Lấy tất cả các báo cáo đang chờ cập nhật hoặc có placeholder
        placeholders = [
            "Đã đóng góp dữ liệu mới.",
            "Đang cập nhật phác đồ điều trị từ AI...",
            "Đang cập nhật..."
        ]
        
        # Query reports that have a placeholder in treatment_summary
        reports = db.query(Report).all()
        updated_count = 0
        
        for report in reports:
            needs_update = False
            current_treatment = report.treatment_summary or ""
            
            # Kiểm tra xem report có đang chứa placeholder không
            for p in placeholders:
                if p in current_treatment:
                    needs_update = True
                    break
            
            if needs_update:
                # Tìm label tương ứng trong mapping
                # Chúng ta cần tìm label nào có "name" khớp với report.disease_name
                target_label = None
                target_info = None
                
                dn = report.disease_name.strip()
                
                for label, info in mapping.items():
                    if isinstance(info, dict) and info.get("name", "").strip() == dn:
                        if info.get("treatment") and info["treatment"].strip() not in placeholders:
                            target_label = label
                            target_info = info
                            break
                
                if target_info:
                    new_treatment = target_info["treatment"]
                    
                    if "Đang cập nhật phác đồ điều trị từ AI..." in current_treatment:
                        report.treatment_summary = current_treatment.replace(
                            "Đang cập nhật phác đồ điều trị từ AI...",
                            new_treatment
                        )
                    elif "Đang cập nhật..." in current_treatment:
                        report.treatment_summary = current_treatment.replace(
                            "Đang cập nhật...",
                            new_treatment
                        )
                    elif "Đã đóng góp dữ liệu mới." in current_treatment:
                        report.treatment_summary = current_treatment.replace(
                            "Đã đóng góp dữ liệu mới.",
                            new_treatment
                        )
                    else:
                        # Trường hợp placeholder đơn thuần hoặc không rõ kiểu replace
                        report.treatment_summary = new_treatment
                        
                    updated_count += 1
                    print(f"Đã cập nhật Report #{report.id}: {dn}")

        if updated_count > 0:
            db.commit()
            print(f"--- Thành công: Đã cập nhật {updated_count} báo cáo ---")
        else:
            print("--- Không tìm thấy báo cáo nào cần cập nhật ---")
            
    except Exception as e:
        print(f"Lỗi: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    sync_reports()
