from __future__ import annotations

import io
import time
from collections import Counter
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps, ImageStat

from app.core.config import cai_dat
from app.schemas.response import DiseaseResult, ImageQualityCheck, PredictionCandidate
from app.utils.data_utils import load_disease_mapping, normalize_image_bytes
from app.utils.torch_compat import enable_torch_checkpoint_compat

try:
    from ultralytics import YOLO

    CO_YOLO = True
except ImportError:
    CO_YOLO = False

enable_torch_checkpoint_compat()


class BoPhanLoaiBenhLa:
    def __init__(self, duong_dan_model: str | None = None):
        self.duong_dan_model = duong_dan_model
        self.model = None
        self.model_path: Path | None = None
        self.model_load_error: str | None = None
        self._tai_model()

    def _resolve_model_path(self) -> Path | None:
        if self.duong_dan_model:
            configured = Path(self.duong_dan_model)
            configured = configured if configured.is_absolute() else cai_dat.BACKEND_DIR / configured
            return configured

        for candidate in cai_dat.model_candidate_paths:
            if candidate.exists():
                return candidate
        return None

    def _tai_model(self) -> None:
        self.model = None
        self.model_path = self._resolve_model_path()
        self.model_load_error = None

        if not CO_YOLO:
            self.model_load_error = "Thiếu thư viện ultralytics để tải model."
            return

        if self.model_path is None:
            self.model_load_error = (
                "Không tìm thấy model phân loại. "
                f"Đã kiểm tra: {', '.join(str(path) for path in cai_dat.model_candidate_paths)}"
            )
            return

        if not self.model_path.exists():
            self.model_load_error = f"Model không tồn tại tại {self.model_path}"
            return

        try:
            model = YOLO(str(self.model_path))
            if getattr(model, "task", None) != "classify":
                raise RuntimeError(
                    f"Model tại {self.model_path} không phải classification model (task={getattr(model, 'task', None)})."
                )
            self.model = model
        except Exception as error:
            self.model_load_error = f"Lỗi khi tải model YOLO: {error}"
            self.model = None

    def ensure_model_ready(self, *, raise_on_error: bool = False) -> bool:
        if self.model is not None:
            return True
        if raise_on_error:
            raise RuntimeError(self.model_load_error or "Model AI chưa sẵn sàng.")
        return False

    def reload_model(self) -> None:
        self._tai_model()
        self.ensure_model_ready(raise_on_error=True)

    def du_doan(
        self,
        du_lieu_anh: bytes,
        *,
        confidence_threshold: float | None = None,
    ) -> DiseaseResult:
        self.ensure_model_ready(raise_on_error=True)

        start_yolo = time.time()
        normalized_image_bytes = normalize_image_bytes(
            du_lieu_anh,
            max_bytes=cai_dat.MAX_UPLOAD_IMAGE_BYTES,
            max_dimension=cai_dat.MAX_IMAGE_DIMENSION,
        )
        quality_check = self._assess_image_quality(normalized_image_bytes)

        with Image.open(io.BytesIO(normalized_image_bytes)) as image:
            ket_qua = self.model(image, verbose=False)

        xac_suat = ket_qua[0].probs
        if xac_suat is None:
            raise RuntimeError("Model không trả về xác suất phân loại.")

        chi_so_top1 = xac_suat.top1
        do_tin_cay = float(xac_suat.top1conf)
        ma_benh = ket_qua[0].names[chi_so_top1]
        top_predictions = self._extract_top_predictions(ket_qua[0], limit=cai_dat.PREDICTION_TOP_K)
        top2_confidence = top_predictions[1].confidence if len(top_predictions) > 1 else 0.0
        confidence_margin = max(0.0, do_tin_cay - top2_confidence)
        stability_check = self._assess_prediction_stability(
            normalized_image_bytes,
            base_label=str(ma_benh).lower(),
            base_confidence=do_tin_cay,
            confidence_margin=confidence_margin,
            quality_check=quality_check,
        )
        quality_check.consistency_passed = stability_check["passed"]
        quality_check.consistency_agreement = round(float(stability_check["agreement"]), 2)

        threshold = confidence_threshold if confidence_threshold is not None else cai_dat.DEFAULT_CONFIDENCE_THRESHOLD
        ket_qua_cuoi = self._lay_thong_tin_benh(
            ma_benh,
            do_tin_cay,
            threshold,
            top_predictions=top_predictions,
            quality_check=quality_check,
            confidence_margin=confidence_margin,
            stability_check=stability_check,
        )
        ket_qua_cuoi.yolo_time = round(time.time() - start_yolo, 3)
        return ket_qua_cuoi

    def _lay_thong_tin_benh(
        self,
        ma_benh: str,
        do_tin_cay: float,
        confidence_threshold: float,
        *,
        top_predictions: list[PredictionCandidate],
        quality_check: ImageQualityCheck,
        confidence_margin: float,
        stability_check: dict[str, object],
    ) -> DiseaseResult:
        if (
            "Ảnh có dấu hiệu mờ hoặc mất nét." in quality_check.issues
            and (
                do_tin_cay < cai_dat.PREDICTION_STABILITY_TRIGGER_CONFIDENCE
                or quality_check.contrast < cai_dat.QUALITY_BLUR_REVIEW_MAX_CONTRAST
            )
        ):
            return self._get_unknown_response(
                do_tin_cay,
                top_predictions=top_predictions,
                quality_check=quality_check,
                review_required=True,
                review_reason="image_quality",
                decision="abstain",
            )

        if not quality_check.acceptable:
            return self._get_unknown_response(
                do_tin_cay,
                top_predictions=top_predictions,
                quality_check=quality_check,
                review_required=True,
                review_reason="image_quality",
                decision="abstain",
            )

        if not bool(stability_check.get("passed", True)):
            return self._get_unknown_response(
                do_tin_cay,
                top_predictions=top_predictions,
                quality_check=quality_check,
                review_required=True,
                review_reason="prediction_instability",
                decision="abstain",
            )

        if do_tin_cay < confidence_threshold:
            return self._get_unknown_response(
                do_tin_cay,
                top_predictions=top_predictions,
                quality_check=quality_check,
                review_required=True,
                review_reason="low_confidence",
                decision="abstain",
            )

        if confidence_margin < cai_dat.CLASSIFICATION_MARGIN_THRESHOLD:
            return self._get_unknown_response(
                do_tin_cay,
                top_predictions=top_predictions,
                quality_check=quality_check,
                review_required=True,
                review_reason="low_margin_between_top_predictions",
                decision="abstain",
            )

        mapping = load_disease_mapping()
        mapped_info = mapping.get(ma_benh.lower())
        if mapped_info:
            return DiseaseResult(
                name=mapped_info.get("name", ma_benh),
                confidence=do_tin_cay,
                description=mapped_info.get("description", "Không có mô tả."),
                treatment=mapped_info.get("treatment", "Không có hướng dẫn."),
                image_url=None,
                top_predictions=top_predictions,
                quality_check=quality_check,
                review_required=False,
                review_reason=None,
                decision="accepted",
            )

        return self._get_unknown_response(
            do_tin_cay,
            top_predictions=top_predictions,
            quality_check=quality_check,
            review_required=True,
            review_reason="mapping_missing",
            decision="abstain",
        )

    def _get_unknown_response(
        self,
        confidence: float,
        *,
        top_predictions: list[PredictionCandidate] | None = None,
        quality_check: ImageQualityCheck | None = None,
        review_required: bool = True,
        review_reason: str = "unknown",
        decision: str = "abstain",
    ) -> DiseaseResult:
        mapping = load_disease_mapping()
        info = mapping.get("khong_xac_dinh")
        if info:
            return DiseaseResult(
                name=info.get("name", "Chưa xác định rõ"),
                confidence=confidence,
                description=info.get("description"),
                treatment=info.get("treatment", "Khuyên dùng: Chụp lại ảnh rõ nét hơn."),
                image_url=None,
                top_predictions=top_predictions or [],
                quality_check=quality_check,
                review_required=review_required,
                review_reason=review_reason,
                decision=decision,
            )

        return DiseaseResult(
            name="Chưa xác định rõ",
            confidence=confidence,
            description="Mô tả:\nHệ thống chưa tìm thấy dữ liệu tương ứng trong kho dữ liệu chuẩn.",
            treatment="Khuyên dùng: Chụp lại ảnh rõ nét, đủ sáng và nằm giữa khung hình.",
            image_url=None,
            top_predictions=top_predictions or [],
            quality_check=quality_check,
            review_required=review_required,
            review_reason=review_reason,
            decision=decision,
        )

    def _extract_top_predictions(self, result, *, limit: int) -> list[PredictionCandidate]:
        probs = result.probs
        if probs is None:
            return []

        raw_indices = getattr(probs, "top5", None)
        raw_confidences = getattr(probs, "top5conf", None)
        indices = list(raw_indices) if raw_indices is not None else []
        confidences = [float(value) for value in list(raw_confidences)] if raw_confidences is not None else []
        if not indices:
            indices = [int(probs.top1)]
            confidences = [float(probs.top1conf)]

        mapping = load_disease_mapping()
        predictions: list[PredictionCandidate] = []
        for index, confidence in zip(indices[:limit], confidences[:limit]):
            label = str(result.names[int(index)]).lower()
            mapped_info = mapping.get(label)
            predictions.append(
                PredictionCandidate(
                    label=label,
                    name=(mapped_info or {}).get("name", label),
                    confidence=float(confidence),
                )
            )
        return predictions

    def _assess_image_quality(self, image_bytes: bytes) -> ImageQualityCheck:
        with Image.open(io.BytesIO(image_bytes)) as image:
            grayscale = image.convert("L")
            width, height = grayscale.size
            grayscale_stats = ImageStat.Stat(grayscale)
            brightness = float(grayscale_stats.mean[0])
            contrast = float(grayscale_stats.stddev[0])
            edge_stats = ImageStat.Stat(grayscale.filter(ImageFilter.FIND_EDGES))
            edge_score = float(edge_stats.mean[0])

        issues: list[str] = []
        severe_issues = 0
        if width < cai_dat.QUALITY_MIN_WIDTH or height < cai_dat.QUALITY_MIN_HEIGHT:
            issues.append("Ảnh quá nhỏ hoặc vùng lá chưa đủ lớn.")
            severe_issues += 1
        if brightness < cai_dat.QUALITY_MIN_BRIGHTNESS:
            issues.append("Ảnh quá tối.")
            if brightness <= cai_dat.QUALITY_SEVERE_BRIGHTNESS_LOW:
                severe_issues += 1
        if brightness > cai_dat.QUALITY_MAX_BRIGHTNESS:
            issues.append("Ảnh quá sáng hoặc cháy sáng.")
            if brightness >= cai_dat.QUALITY_SEVERE_BRIGHTNESS_HIGH:
                severe_issues += 1
        if contrast < cai_dat.QUALITY_MIN_CONTRAST:
            issues.append("Ảnh thiếu tương phản.")
            if contrast <= cai_dat.QUALITY_SEVERE_CONTRAST:
                severe_issues += 1
        if edge_score < cai_dat.QUALITY_MIN_EDGE_SCORE:
            issues.append("Ảnh có dấu hiệu mờ hoặc mất nét.")

        return ImageQualityCheck(
            acceptable=severe_issues == 0 and len(issues) <= 1,
            issues=issues,
            width=width,
            height=height,
            brightness=round(brightness, 2),
            contrast=round(contrast, 2),
            edge_score=round(edge_score, 2),
            severity_score=severe_issues,
        )

    def _assess_prediction_stability(
        self,
        image_bytes: bytes,
        *,
        base_label: str,
        base_confidence: float,
        confidence_margin: float,
        quality_check: ImageQualityCheck,
    ) -> dict[str, object]:
        if not quality_check.acceptable:
            return {
                "passed": False,
                "agreement": 0.0,
                "ran": False,
                "mean_confidence": round(base_confidence, 4),
            }
        should_run = (
            bool(quality_check.issues)
            or base_confidence < cai_dat.PREDICTION_STABILITY_TRIGGER_CONFIDENCE
            or confidence_margin < cai_dat.PREDICTION_STABILITY_TRIGGER_MARGIN
        )
        if not should_run:
            return {
                "passed": True,
                "agreement": 1.0,
                "ran": False,
                "mean_confidence": round(base_confidence, 4),
            }

        labels = [base_label]
        confidences = [base_confidence]

        with Image.open(io.BytesIO(image_bytes)) as image:
            variants = self._build_stability_variants(image)

        for variant in variants[: max(0, cai_dat.PREDICTION_STABILITY_VARIANTS - 1)]:
            result = self.model(variant, verbose=False)[0]
            probs = result.probs
            if probs is None:
                continue
            labels.append(str(result.names[int(probs.top1)]).lower())
            confidences.append(float(probs.top1conf))

        dominant_label, dominant_count = Counter(labels).most_common(1)[0]
        agreement = dominant_count / len(labels)
        mean_confidence = sum(confidences) / len(confidences)
        passed = (
            dominant_label == base_label
            and agreement >= cai_dat.PREDICTION_STABILITY_MIN_AGREEMENT
            and mean_confidence >= cai_dat.PREDICTION_STABILITY_MIN_MEAN_CONFIDENCE
        )
        return {
            "passed": passed,
            "agreement": round(agreement, 4),
            "ran": True,
            "mean_confidence": round(mean_confidence, 4),
            "labels": labels,
        }

    def _build_stability_variants(self, image: Image.Image) -> list[Image.Image]:
        rgb = image.convert("RGB")
        width, height = rgb.size
        crop_margin_x = max(4, int(width * 0.06))
        crop_margin_y = max(4, int(height * 0.06))
        crop_box = (
            crop_margin_x,
            crop_margin_y,
            max(crop_margin_x + 1, width - crop_margin_x),
            max(crop_margin_y + 1, height - crop_margin_y),
        )
        cropped = rgb.crop(crop_box).resize((width, height))
        return [
            ImageOps.mirror(rgb),
            cropped,
        ]


bo_phan_loai = BoPhanLoaiBenhLa()
