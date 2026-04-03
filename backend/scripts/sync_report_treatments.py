from __future__ import annotations

import json

try:
    from scripts._runtime import ensure_backend_path
except ModuleNotFoundError:
    from _runtime import ensure_backend_path


ensure_backend_path()

from app.db.session import SessionLocal
from app.utils.data_utils import MAPPING_FILE
from app.models.report import Report


PLACEHOLDER_TREATMENTS = {
    "Đã đóng góp dữ liệu mới.",
    "Đang cập nhật phác đồ điều trị từ AI...",
    "Đang cập nhật...",
}


def sync_reports() -> int:
    print("---  Bắt đầu đồng bộ hóa phác đồ điều trị từ mapping file ---")

    if not MAPPING_FILE.exists():
        print(f" Không tìm thấy file mapping tại {MAPPING_FILE}")
        return 1

    with open(MAPPING_FILE, "r", encoding="utf-8") as f:
        mapping = json.load(f)

    db = SessionLocal()
    try:
        # Query reports that have a placeholder in treatment_summary
        reports = db.query(Report).all()
        updated_count = 0

        for report in reports:
            current_treatment = report.treatment_summary or ""
            if not any(placeholder in current_treatment for placeholder in PLACEHOLDER_TREATMENTS):
                continue

            disease_name = report.disease_name.strip()
            target_info = None

            for info in mapping.values():
                if isinstance(info, dict) and info.get("name", "").strip() == disease_name:
                    treatment = info.get("treatment", "").strip()
                    if treatment and treatment not in PLACEHOLDER_TREATMENTS:
                        target_info = info
                        break

            if not target_info:
                continue

            new_treatment = target_info["treatment"]

            if "Đang cập nhật phác đồ điều trị từ AI..." in current_treatment:
                report.treatment_summary = current_treatment.replace(
                    "Đang cập nhật phác đồ điều trị từ AI...",
                    new_treatment,
                )
            elif "Đang cập nhật..." in current_treatment:
                report.treatment_summary = current_treatment.replace(
                    "Đang cập nhật...",
                    new_treatment,
                )
            elif "Đã đóng góp dữ liệu mới." in current_treatment:
                report.treatment_summary = current_treatment.replace(
                    "Đã đóng góp dữ liệu mới.",
                    new_treatment,
                )
            else:
                report.treatment_summary = new_treatment

            updated_count += 1
            print(f"Đã cập nhật Report #{report.id}: {disease_name}")

        if updated_count > 0:
            db.commit()
            print(f"--- Thành công: Đã cập nhật {updated_count} báo cáo ---")
        else:
            print("--- Không tìm thấy báo cáo nào cần cập nhật ---")

    except Exception as error:
        print(f"Lỗi: {error}")
        db.rollback()
        return 1
    finally:
        db.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(sync_reports())
