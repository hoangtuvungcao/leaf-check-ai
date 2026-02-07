import subprocess
import os
import sys
import threading
import shutil
import json
import random
from pathlib import Path
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime
from ultralytics import YOLO

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
DATA_COMMUNITY = BACKEND_DIR / "data_community"
IMAGES_DIR = DATA_COMMUNITY / "images"
COMMUNITY_TRAIN_DIR = IMAGES_DIR / "train"
COMMUNITY_VAL_DIR = IMAGES_DIR / "val"
MAPPING_FILE = BACKEND_DIR / "app" / "core" / "disease_mapping.json"
MODEL_DIR = BACKEND_DIR / "model_weights"

BASE_MODEL_PATH = MODEL_DIR / "incremental_run" / "weights" / "best.pt"
FINAL_MODEL_PATH = MODEL_DIR / "yolo_leaf_model.pt"

class TrainingService:
    def __init__(self):
        self.is_training = False
        self.stop_requested = False
        self.log_callback = None
    
    def set_log_callback(self, callback):
        self.log_callback = callback

    def log(self, message):
        print(message)
        if self.log_callback:
            self.log_callback(message)

    def stop_training(self):
        if self.is_training:
            self.stop_requested = True
            self.log("Stop request received. Attempting to stop gracefully...")
            return True
        return False

    def _normalize_class_name(self, cls_name):
        return cls_name.lower().strip()

    def _organize_data_and_mapping(self):
        self.log("[Auto] Syncing Data & Mapping...")
        mapping = {}
        if MAPPING_FILE.exists():
            try:
                with open(MAPPING_FILE, 'r', encoding='utf-8') as f:
                    mapping = json.load(f)
            except Exception as e:
                self.log(f"   Error loading mapping: {e}")
        if not COMMUNITY_TRAIN_DIR.exists():
            COMMUNITY_TRAIN_DIR.mkdir(parents=True, exist_ok=True)
        for key in mapping.keys():
            normalized_key = self._normalize_class_name(key)
            class_dir = COMMUNITY_TRAIN_DIR / normalized_key
            if not class_dir.exists():
                class_dir.mkdir(exist_ok=True)
        classes = set(mapping.keys())
        for item in COMMUNITY_TRAIN_DIR.iterdir():
            if item.is_dir():
                normalized_name = self._normalize_class_name(item.name)
                if item.name != normalized_name:
                    new_path = COMMUNITY_TRAIN_DIR / normalized_name
                    if new_path.exists():
                        for file in item.iterdir():
                            shutil.move(str(file), str(new_path / file.name))
                        item.rmdir()
                    else:
                        item.rename(new_path)
                if normalized_name not in mapping:
                    name_parts = normalized_name.split('__')
                    plant = name_parts[0].replace('_', ' ').title()
                    disease = name_parts[1].replace('_', ' ').title() if len(name_parts) > 1 else 'Disease'
                    mapping[normalized_name] = {
                        "name": f"{plant}: {disease}",
                        "description": f"Dữ liệu cộng đồng mới cho {plant} ({disease}).",
                        "treatment": "Đang cập nhật..."
                    }
                    classes.add(normalized_name)
        try:
            with open(MAPPING_FILE, 'w', encoding='utf-8') as f:
                json.dump(mapping, f, indent=4, ensure_ascii=False)
        except Exception as e:
             self.log(f"   Error saving mapping: {e}")
        COMMUNITY_VAL_DIR.mkdir(parents=True, exist_ok=True)
        active_classes = []
        for cls in classes:
            train_cls_dir = COMMUNITY_TRAIN_DIR / cls
            val_cls_dir = COMMUNITY_VAL_DIR / cls
            val_cls_dir.mkdir(exist_ok=True)
            if not train_cls_dir.exists(): continue
            train_imgs = list(train_cls_dir.glob("*.[jJpP]*"))
            val_imgs = list(val_cls_dir.glob("*.[jJpP]*"))
            total = len(train_imgs) + len(val_imgs)
            if total == 0:
                try:
                    train_cls_dir.rmdir()
                    val_cls_dir.rmdir()
                except: pass
                continue
            if total == 1:
                img = train_imgs[0]
                shutil.copy2(str(img), str(val_cls_dir / img.name))
            else:
                target_val = max(1, int(total * 0.2))
                current_val = len(val_imgs)
                if current_val < target_val:
                    needed = target_val - current_val
                    move_count = 0
                    for _ in range(needed):
                        if len(train_imgs) <= 1: break
                        img = train_imgs.pop()
                        shutil.move(str(img), str(val_cls_dir / img.name))
                        move_count += 1
            active_classes.append(cls)
        if len(active_classes) < 2:
            self.log("!!! Training Aborted: Need at least 2 different disease classes to train classification. !!!")
            return False
        self.log(f"[Auto] Ready for training with {len(active_classes)} active classes.")
        return True

    def trigger_training(self, epochs: int = 10, batch_size: int = 16, manual: bool = False):
        if self.is_training:
             self.log("Training already in progress.")
             return False
        self.is_training = True
        self.stop_requested = False
        thread = threading.Thread(target=self._run_training_logic, args=(epochs, batch_size))
        thread.start()
        return True

    def _run_training_logic(self, epochs: int = 10, batch_size: int = 16):
        try:
            self.log("="*50)
            self.log(f"STARTING AUTOMATED TRAINING at {datetime.now()}")
            self.log("="*50)
            if not self._organize_data_and_mapping():
                self.log("Training aborted: Data organization failed or no images available.")
                return
            if self.stop_requested:
                self.log("Training stopped before start.")
                return
            weights_to_use = "yolov8m-cls.pt"
            if FINAL_MODEL_PATH.exists():
                weights_to_use = str(FINAL_MODEL_PATH)
            elif BASE_MODEL_PATH.exists():
                weights_to_use = str(BASE_MODEL_PATH)
            model = YOLO(weights_to_use)
            def on_train_batch_start(trainer):
                if self.stop_requested:
                    raise Exception("STOP_REQUESTED")
            model.add_callback("on_train_batch_start", on_train_batch_start)
            try:
                results = model.train(
                    data=str(IMAGES_DIR),
                    epochs=epochs, 
                    batch=batch_size,
                    imgsz=224,
                    project=str(MODEL_DIR),
                    name="incremental_run",
                    exist_ok=True,
                    verbose=True
                )
            except Exception as e:
                if str(e) == "STOP_REQUESTED":
                    self.log("!!! Training was STOPPED by user !!!")
                    return
                raise e
            val_acc = results.top1
            self.log(f"Training Completed. Validation Accuracy: {val_acc:.4f}")
            new_best = MODEL_DIR / "incremental_run" / "weights" / "best.pt"
            if new_best.exists():
                shutil.copy2(new_best, FINAL_MODEL_PATH)
                from app.services.ai_service import bo_phan_loai
                bo_phan_loai.reload_model()
            else:
                self.log("Error: best.pt not found after training.")
        except Exception as e:
            self.log(f"TRAINING ERROR: {e}")
        finally:
            self.is_training = False

training_service = TrainingService()
scheduler = BackgroundScheduler()

def start_scheduler():
    scheduler.add_job(training_service.trigger_training, 'cron', hour=0, minute=0)
    scheduler.start()
    print("[Scheduler] Automated Community Training Active.")
