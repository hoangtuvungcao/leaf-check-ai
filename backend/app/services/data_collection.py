import shutil
from pathlib import Path
from sqlalchemy.orm import Session
from app.models.feedback import Feedback
import uuid
import json

COMMUNITY_DATA_DIR = Path("data_community")
TRAIN_DIR = COMMUNITY_DATA_DIR / "train"
MAPPING_FILE = Path(__file__).resolve().parent.parent / "core" / "disease_mapping.json"

TRAIN_DIR.mkdir(parents=True, exist_ok=True)

class DataCollectionService:
    def save_feedback(self, db: Session, image_path_relative: str, ai_pred: str, user_correct: str, report_id: int = None):
        feedback = Feedback(
            report_id=report_id,
            image_path=image_path_relative,
            ai_prediction=ai_pred,
            user_correction=user_correct,
            is_verified=True
        )
        db.add(feedback)
        db.commit()
        db.refresh(feedback)
        internal_name = user_correct.strip().replace(" ", "_")
        class_folder = TRAIN_DIR / internal_name
        class_folder.mkdir(parents=True, exist_ok=True)
        if MAPPING_FILE.exists():
            try:
                with open(MAPPING_FILE, "r", encoding="utf-8") as f:
                    mapping = json.load(f)
                if internal_name not in mapping:
                    mapping[internal_name] = user_correct.strip()
                    with open(MAPPING_FILE, "w", encoding="utf-8") as f:
                        json.dump(mapping, f, ensure_ascii=False, indent=4)
            except Exception as e:
                print(f"Lỗi khi cập nhật mapping JSON: {e}")
        backend_root = Path(__file__).resolve().parent.parent.parent
        src_path = backend_root / image_path_relative.lstrip("/") 
        if src_path.exists():
            ext = src_path.suffix
            new_filename = f"{uuid.uuid4()}{ext}"
            dest_path = class_folder / new_filename
            shutil.copy2(src_path, dest_path)
        return feedback

data_collector = DataCollectionService()
