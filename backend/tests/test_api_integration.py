from __future__ import annotations

import httpx
import io
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.api import deps
from app.main import app
from app.schemas.response import DiseaseResult
from app.services.ai_service import bo_phan_loai
from app.services.diagnosis_service import DiagnosisRun


def _fake_image_bytes() -> bytes:
    buffer = io.BytesIO()
    image = Image.new("RGB", (64, 64), color=(40, 140, 80))
    image.save(buffer, format="JPEG")
    return buffer.getvalue()


class ApiIntegrationTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.admin_user = SimpleNamespace(id=999, role="admin", is_active=True, full_name="Admin Test")
        self.normal_user = SimpleNamespace(id=888, role="user", is_active=True, full_name="User Test")
        app.dependency_overrides[deps.get_current_admin_user] = lambda: self.admin_user
        app.dependency_overrides[deps.get_current_user] = lambda: self.normal_user
        bo_phan_loai.ensure_model_ready = lambda raise_on_error=False: None

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    async def test_admin_train_status_contract(self) -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.get("/admin/train/status")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("status", payload)
        self.assertIn("run", payload)
        self.assertIn("scheduler", payload)
        self.assertIn("review_queue", payload)
        self.assertIn("metrics", payload)
        self.assertIn("observability", payload)

    async def test_admin_dashboard_page_renders(self) -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.get("/admin/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Admin Portal", response.text)

    async def test_chat_message_returns_server_session(self) -> None:
        fake_payload = {
            "message": "Tra loi grounded",
            "session_id": "chat-session-test",
            "sources": [{"label": "ca_phe__gi_sat"}],
            "route": {"route": "kb", "reason": "specific_grounded_match", "cache_hit": False},
        }
        with patch(
            "app.services.chatbot_service.chatbot_service.answer_message",
            return_value=fake_payload,
        ):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                response = await client.post(
                    "/api/chat/message",
                    json={"tin_nhan": "Cà phê bị gỉ sắt", "lich_su": []},
                )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["success"])
        self.assertEqual(payload["session_id"], "chat-session-test")
        self.assertEqual(payload["message"], "Tra loi grounded")
        self.assertEqual(payload["route"]["route"], "kb")

    async def test_predict_endpoint_success_contract(self) -> None:
        fake_result = DiseaseResult(
            name="Ca Phe: Gi Sat",
            confidence=0.99,
            description="Mo ta",
            treatment="Phac do",
        )
        fake_run = DiagnosisRun(
            result=fake_result,
            stored_image_path=Path("backend/app/static/uploads/test_predict.jpg"),
            image_url="/static/uploads/test_predict.jpg",
            started_at=0.0,
        )
        with patch(
            "app.services.diagnosis_service.diagnosis_service.analyze_image_bytes",
            return_value=fake_run,
        ), patch(
            "app.services.diagnosis_service.diagnosis_service.save_report",
            return_value=fake_run,
        ):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                response = await client.post(
                    "/api/predict",
                    files={"file": ("leaf.jpg", _fake_image_bytes(), "image/jpeg")},
                )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["success"])
        self.assertEqual(payload["data"]["name"], "Ca Phe: Gi Sat")
        self.assertAlmostEqual(payload["data"]["confidence"], 0.99, places=2)
        self.assertIn("decision", payload["data"])
        self.assertIn("top_predictions", payload["data"])


if __name__ == "__main__":
    unittest.main()
