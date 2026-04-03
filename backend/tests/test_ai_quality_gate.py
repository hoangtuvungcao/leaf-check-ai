from __future__ import annotations

import io
import sys
import unittest
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.ai_service import bo_phan_loai
from app.utils.data_utils import canonicalize_class_label


class AiQualityGateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not bo_phan_loai.ensure_model_ready(raise_on_error=False):
            raise unittest.SkipTest("Model chưa sẵn sàng cho quality gate test.")
        cls.sample_path = (
            ROOT
            / "training_data"
            / "prepared"
            / "test"
            / "ca_chua__moc_suong"
            / "009b25752976b159_d2b2f190-12e4-467b-b64b-50b50d452a95___RS_Late.B_4913.JPG"
        )

    def test_good_holdout_image_is_accepted(self) -> None:
        result = bo_phan_loai.du_doan(self.sample_path.read_bytes())
        predicted_label = canonicalize_class_label(
            result.top_predictions[0].label if result.top_predictions else result.name
        )
        self.assertEqual(predicted_label, "ca_chua__moc_suong")
        self.assertFalse(result.review_required)
        self.assertEqual(result.decision, "accepted")

    def test_dark_image_is_rejected_by_quality_gate(self) -> None:
        image = Image.open(self.sample_path).convert("RGB")
        dark = ImageEnhance.Brightness(image).enhance(0.18)
        buffer = io.BytesIO()
        dark.save(buffer, format="JPEG", quality=92)
        result = bo_phan_loai.du_doan(buffer.getvalue())
        self.assertTrue(result.review_required)
        self.assertEqual(result.decision, "abstain")
        self.assertEqual(result.review_reason, "image_quality")
        self.assertIsNotNone(result.quality_check)
        self.assertFalse(result.quality_check.acceptable)

    def test_blurred_image_is_rejected(self) -> None:
        image = Image.open(self.sample_path).convert("RGB")
        blurred = image.filter(ImageFilter.GaussianBlur(radius=7))
        buffer = io.BytesIO()
        blurred.save(buffer, format="JPEG", quality=92)
        result = bo_phan_loai.du_doan(buffer.getvalue())
        self.assertTrue(result.review_required)
        self.assertEqual(result.decision, "abstain")


if __name__ == "__main__":
    unittest.main()
