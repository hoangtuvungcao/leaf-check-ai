import os
import time
from PIL import Image
import io
import numpy as np
from typing import List, Optional
from pathlib import Path
import json
from app.schemas.response import DiseaseResult

try:
    from ultralytics import YOLO
    CO_YOLO = True
except ImportError:
    CO_YOLO = False

MAPPING_FILE = Path(__file__).resolve().parent.parent / "core" / "disease_mapping.json"

class BoPhanLoaiBenhLa:
    def __init__(self, duong_dan_model: str = None):
        from app.core.config import cai_dat
        self.duong_dan_model = duong_dan_model or cai_dat.YOLO_MODEL_PATH
        self.model = None
        self._tai_model()

    def _tai_model(self):
        if CO_YOLO and os.path.exists(self.duong_dan_model):
            try:
                self.model = YOLO(self.duong_dan_model)
            except Exception as e:
                print(f"Lỗi khi tải model YOLO: {e}")
                self.model = None

    def reload_model(self):
        try:
            self.model = None
            self._tai_model()
        except Exception as e:
            print(f"Lỗi khi reload model: {e}")

    def du_doan(self, du_lieu_anh: bytes) -> DiseaseResult:
        start_yolo = time.time()
        ma_benh = "Unknown"
        do_tin_cay = 0.0
        if self.model:
            try:
                anh = Image.open(io.BytesIO(du_lieu_anh))
                ket_qua = self.model(anh)
                xac_suat = ket_qua[0].probs
                chi_so_top1 = xac_suat.top1
                do_tin_cay = float(xac_suat.top1conf)
                ma_benh = ket_qua[0].names[chi_so_top1]
            except Exception:
                ma_benh = "Unknown"
        else:
            import random
            ma_benh = "khong_xac_dinh"
            do_tin_cay = round(random.uniform(0.85, 0.99), 2)
        yolo_duration = round(time.time() - start_yolo, 3) if 'start_yolo' in locals() else 0.0
        result = self._lay_thong_tin_benh(ma_benh, do_tin_cay)
        result.yolo_time = yolo_duration
        return result

    def _lay_thong_tin_benh(self, ma_benh: str, do_tin_cay: float) -> DiseaseResult:
        if do_tin_cay < 0.50:
             return self._get_unknown_response(do_tin_cay)
        if MAPPING_FILE.exists():
            try:
                with open(MAPPING_FILE, "r", encoding="utf-8") as f:
                    mapping = json.load(f)
                    mapping_lower = {k.lower(): v for k, v in mapping.items()}
                    mapped_info = mapping_lower.get(ma_benh.lower())
                    if mapped_info and isinstance(mapped_info, dict):
                        return DiseaseResult(
                            name=mapped_info.get("name", ma_benh),
                            confidence=do_tin_cay,
                            description=mapped_info.get("description", "Không có mô tả."),
                            treatment=mapped_info.get("treatment", "Không có hướng dẫn."),
                            image_url=None
                        )
            except Exception as e:
                print(f"Lỗi load mapping: {e}")
        return self._get_unknown_response(do_tin_cay)

    def _get_unknown_response(self, confidence: float) -> DiseaseResult:
        try:
            with open(MAPPING_FILE, "r", encoding="utf-8") as f:
                mapping = json.load(f)
                info = mapping.get("khong_xac_dinh")
                if info:
                    return DiseaseResult(
                        name=info.get("name"),
                        confidence=confidence,
                        description=info.get("description"),
                        treatment=info.get("treatment"),
                        image_url=None
                    )
        except: pass
        return DiseaseResult(
            name="Chưa xác định rõ",
            confidence=confidence,
            description="Mô tả:\nHệ thống chưa tìm thấy dữ liệu tương ứng trong kho dữ liệu chuẩn.",
            treatment="Khuyên dùng: Chụp lại ảnh rõ nét, đủ sáng và nằm giữa khung hình.",
            image_url=None
        )

bo_phan_loai = BoPhanLoaiBenhLa()
