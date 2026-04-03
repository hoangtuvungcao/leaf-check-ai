from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import PropertyMock, patch


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.chatbot_service import chatbot_service
from app.services.gemini_service import chuyen_gia


class ChatbotFocusTest(unittest.TestCase):
    def test_detect_focus_for_treatment_question(self) -> None:
        focus = chatbot_service._detect_focus("Cà phê bị gỉ sắt phun thuốc gì?")
        self.assertEqual(focus, "treatment")

    def test_detect_focus_for_symptom_question(self) -> None:
        focus = chatbot_service._detect_focus("Triệu chứng bệnh gỉ sắt trên lá cà phê là gì?")
        self.assertEqual(focus, "symptom")

    def test_detect_focus_for_comparison_question_should_not_confuse_ca_chua_with_treatment(self) -> None:
        focus = chatbot_service._detect_focus("Làm sao phân biệt mốc sương với đốm vi khuẩn trên lá cà chua?")
        self.assertEqual(focus, "comparison")

    def test_render_direct_grounded_answer_keeps_treatment_focus(self) -> None:
        entry = SimpleNamespace(
            display_name="Cà Phê: Gỉ Sắt",
            description="Lá xuất hiện chấm vàng cam ở mặt dưới.",
            treatment="Phun luân phiên hoạt chất Hexaconazole hoặc Propiconazole.",
        )

        answer = chatbot_service._render_direct_grounded_answer(entry, "treatment")

        self.assertIn("Cách xử lý phù hợp", answer)
        self.assertIn("Hexaconazole", answer)
        self.assertNotIn("Dấu hiệu liên quan", answer)

    def test_render_direct_grounded_answer_keeps_symptom_focus(self) -> None:
        entry = SimpleNamespace(
            display_name="Cà Phê: Gỉ Sắt",
            label="ca_phe__gi_sat",
            plant_name="Cà Phê",
            disease_name="Gỉ Sắt",
            description="Lá xuất hiện chấm vàng cam ở mặt dưới.",
            treatment="Phun luân phiên hoạt chất Hexaconazole hoặc Propiconazole.",
        )

        answer = chatbot_service._render_direct_grounded_answer(entry, "symptom")

        self.assertIn("Dấu hiệu liên quan", answer)
        self.assertIn("chấm vàng cam", answer)
        self.assertNotIn("Cách xử lý phù hợp", answer)

    def test_ambiguous_question_should_request_clarification(self) -> None:
        entry = SimpleNamespace(
            label="cam__vang_la_gan_xanh",
            display_name="Cam: Vàng Lá Gân Xanh",
            plant_name="Cam",
            disease_name="Vàng Lá Gân Xanh",
            description="Lá vàng nhưng gân còn xanh.",
            treatment="Kiểm soát rầy chổng cánh.",
        )

        needs_clarification = chatbot_service._should_request_clarification(
            "Tôi đã phun thuốc rồi mà lá vẫn xấu đi, bước tiếp theo nên kiểm tra gì?",
            entry,
        )

        self.assertTrue(needs_clarification)

    def test_specific_question_should_not_request_clarification(self) -> None:
        entry = SimpleNamespace(
            label="ca_phe__gi_sat",
            display_name="Cà Phê: Gỉ Sắt",
            plant_name="Cà Phê",
            disease_name="Gỉ Sắt",
            description="Lá có chấm vàng cam ở mặt dưới.",
            treatment="Phun luân phiên Hexaconazole.",
        )

        needs_clarification = chatbot_service._should_request_clarification(
            "Cà phê bị gỉ sắt phun thuốc gì?",
            entry,
        )

        self.assertFalse(needs_clarification)

    def test_rich_context_question_should_go_to_ai_not_clarify(self) -> None:
        entry = SimpleNamespace(
            label="ca_chua__dom_vi_khuan",
            display_name="Cà Chua: Đốm Vi Khuẩn",
            plant_name="Cà Chua",
            disease_name="Đốm Vi Khuẩn",
            description="Lá có đốm nâu, có thể có quầng vàng.",
            treatment="Quản lý theo hướng thuốc gốc đồng và vệ sinh vườn.",
        )

        message = (
            "Cà chua trồng ngoài trời, sau 5 ngày mưa liên tục thì lá già xuất hiện đốm nâu "
            "có quầng vàng, tôi đã phun Mancozeb 2 lần nhưng bệnh vẫn lan. "
            "Bước tiếp theo nên kiểm tra gì trước?"
        )

        needs_clarification = chatbot_service._should_request_clarification(message, entry)
        should_answer_directly = chatbot_service._should_answer_directly(message, entry, "overview")

        self.assertFalse(needs_clarification)
        self.assertFalse(should_answer_directly)

    def test_natural_rich_context_should_not_depend_only_on_keywords(self) -> None:
        entry = SimpleNamespace(
            label="ca_chua__moc_suong",
            display_name="Cà Chua: Mốc Sương",
            plant_name="Cà Chua",
            disease_name="Mốc Sương",
            description="Bệnh gây đốm sẫm, lan nhanh khi ẩm cao.",
            treatment="Ưu tiên kiểm tra hướng nấm và điều kiện ẩm độ.",
        )

        message = (
            "Cà chua ngoài ruộng mấy hôm nay xuống rất nhanh, lá già sẫm màu ở mép rồi lan vào trong, "
            "sáng sớm mặt dưới lá ướt nhiều, 3 ngày nay tôi xử lý rồi mà vẫn không chặn được. "
            "Theo anh thì nên ưu tiên xem lại khâu nào trước?"
        )

        needs_clarification = chatbot_service._should_request_clarification(message, entry)

        self.assertFalse(needs_clarification)

    def test_specific_entity_signal_should_not_match_unrelated_common_tokens(self) -> None:
        entry = SimpleNamespace(
            label="dau_tay__chay_la",
            display_name="Dâu Tây: Cháy Lá (Leaf Scorch)",
            plant_name="Dâu Tây",
            disease_name="Cháy Lá",
            description="Mô tả test",
            treatment="Điều trị test",
        )

        signal = chatbot_service._has_specific_entity_signal(
            "Lúa sau đợt bón phân đạm mạnh thì lá non xoăn nhẹ, có vệt cháy ở đầu lá và ruộng giữ nước lâu.",
            entry,
        )

        self.assertFalse(signal)

    def test_classify_route_for_specific_grounded_match(self) -> None:
        entry = SimpleNamespace(
            label="ca_phe__gi_sat",
            display_name="Cà Phê: Gỉ Sắt",
            plant_name="Cà Phê",
            disease_name="Gỉ Sắt",
            description="Lá có chấm vàng cam.",
            treatment="Phun Hexaconazole.",
        )

        with unittest.mock.patch(
            "app.services.chatbot_service.knowledge_base_service.has_grounded_content",
            return_value=True,
        ):
            route = chatbot_service._classify_route(
                message="Cà phê bị gỉ sắt phun thuốc gì?",
                focus="treatment",
                best_match=entry,
            )

        self.assertEqual(route["route"], "kb")
        self.assertTrue(route["cacheable"])

    def test_classify_route_for_ambiguous_message(self) -> None:
        entry = SimpleNamespace(
            label="cam__vang_la_gan_xanh",
            display_name="Cam: Vàng Lá Gân Xanh",
            plant_name="Cam",
            disease_name="Vàng Lá Gân Xanh",
            description="Lá vàng nhưng gân còn xanh.",
            treatment="Kiểm soát rầy chổng cánh.",
        )

        with unittest.mock.patch(
            "app.services.chatbot_service.knowledge_base_service.has_grounded_content",
            return_value=True,
        ):
            route = chatbot_service._classify_route(
                message="Lá xấu đi rồi, giờ nên làm gì?",
                focus="overview",
                best_match=entry,
            )

        self.assertEqual(route["route"], "clarify")
        self.assertTrue(route["cacheable"])

    def test_classify_route_for_comparison_question(self) -> None:
        matches = [
            SimpleNamespace(
                label="ca_chua__moc_suong",
                display_name="Cà Chua: Mốc Sương",
                plant_name="Cà Chua",
                disease_name="Mốc Sương",
                description="Mô tả 1",
                treatment="Điều trị 1",
            ),
            SimpleNamespace(
                label="ca_chua__dom_vi_khuan",
                display_name="Cà Chua: Đốm Vi Khuẩn",
                plant_name="Cà Chua",
                disease_name="Đốm Vi Khuẩn",
                description="Mô tả 2",
                treatment="Điều trị 2",
            ),
        ]

        with patch(
            "app.services.chatbot_service.knowledge_base_service.has_grounded_content",
            return_value=True,
        ):
            route = chatbot_service._classify_route(
                message="Làm sao phân biệt mốc sương với đốm vi khuẩn trên lá cà chua?",
                focus="comparison",
                best_match=matches[0],
                matches=matches,
            )

        self.assertEqual(route["route"], "kb_comparison")

    def test_detect_plant_overview_request_for_broad_coffee_question(self) -> None:
        signal = chatbot_service._looks_like_plant_overview_request(
            "Các bệnh hay gặp ở cây cà phê là gì?"
        )

        self.assertTrue(signal)

    def test_classify_route_for_broad_plant_overview_question(self) -> None:
        matches = [
            SimpleNamespace(
                label="ca_phe__gi_sat",
                display_name="Cà Phê: Gỉ Sắt",
                plant_name="Cà Phê",
                disease_name="Gỉ Sắt",
                description="Mô tả 1",
                treatment="Điều trị 1",
            ),
            SimpleNamespace(
                label="ca_phe__thoi_re",
                display_name="Cà Phê: Thối Rễ",
                plant_name="Cà Phê",
                disease_name="Thối Rễ",
                description="Mô tả 2",
                treatment="Điều trị 2",
            ),
            SimpleNamespace(
                label="ca_phe__nam_hong",
                display_name="Cà Phê: Nấm Hồng",
                plant_name="Cà Phê",
                disease_name="Nấm Hồng",
                description="Mô tả 3",
                treatment="Điều trị 3",
            ),
        ]

        route = chatbot_service._classify_route(
            message="Cây cà phê thường hay gặp những bệnh nào vậy?",
            focus="overview",
            best_match=matches[0],
            matches=matches,
            plant_overview_matches=matches,
        )

        self.assertEqual(route["route"], "kb_plant_overview")
        self.assertTrue(route["cacheable"])

    def test_render_plant_overview_answer_lists_multiple_diseases(self) -> None:
        matches = [
            SimpleNamespace(
                label="ca_phe__gi_sat",
                display_name="Cà Phê: Gỉ Sắt",
                plant_name="Cà Phê",
                disease_name="Gỉ Sắt",
                description="Xuất hiện chấm vàng cam ở mặt dưới lá.",
                treatment="Điều trị 1",
            ),
            SimpleNamespace(
                label="ca_phe__thoi_re",
                display_name="Cà Phê: Thối Rễ",
                plant_name="Cà Phê",
                disease_name="Thối Rễ",
                description="Rễ thâm đen, cây suy yếu và vàng lá.",
                treatment="Điều trị 2",
            ),
        ]

        answer = chatbot_service._render_plant_overview_answer(
            "Cà phê thường bị những bệnh gì?",
            matches,
        )

        self.assertIn("**Các bệnh thường gặp trên Cà Phê:**", answer)
        self.assertIn("**Gỉ Sắt**", answer)
        self.assertIn("**Thối Rễ**", answer)
        self.assertIn("kho tri thức nội bộ", answer.lower())

    def test_classify_route_for_general_agri_comparison_question(self) -> None:
        entry = SimpleNamespace(
            label="cam__vang_la_gan_xanh",
            display_name="Cam: Vàng Lá Gân Xanh",
            plant_name="Cam",
            disease_name="Vàng Lá Gân Xanh",
            description="Lá vàng nhưng gân còn xanh.",
            treatment="Kiểm soát rầy chổng cánh.",
        )

        with patch(
            "app.services.chatbot_service.knowledge_base_service.has_grounded_content",
            return_value=True,
        ):
            route = chatbot_service._classify_route(
                message="Cam vàng lá nhưng gân còn xanh, làm sao phân biệt thiếu dinh dưỡng với nghẹt rễ trước khi phun thuốc?",
                focus="comparison",
                best_match=entry,
                matches=[entry],
            )

        self.assertEqual(route["route"], "general_agri")

    def test_classify_route_for_general_agri_reasoning_question(self) -> None:
        route = chatbot_service._classify_route(
            message="Lúa sau đợt bón phân đạm mạnh thì lá non xoăn nhẹ, có vệt cháy ở đầu lá và ruộng giữ nước lâu. Trường hợp này nên ưu tiên nghĩ đến ngộ độc, sâu hại hay bệnh?",
            focus="symptom",
            best_match=None,
            matches=[],
        )

        self.assertEqual(route["route"], "general_agri")
        self.assertFalse(route["cacheable"])

    def test_classify_route_for_unknown_crop_agri_question(self) -> None:
        route = chatbot_service._classify_route(
            message="Sầu riêng mới trồng bị vàng lá sau mưa, tôi nên kiểm tra rễ hay lịch tưới trước?",
            focus="overview",
            best_match=None,
            matches=[],
        )

        self.assertEqual(route["route"], "general_agri")
        self.assertTrue(route["signals"]["open_crop_reference_signal"])

    def test_classify_route_for_unknown_crop_broad_overview_question(self) -> None:
        route = chatbot_service._classify_route(
            message="Cây sầu riêng thường hay gặp những bệnh hay vấn đề nào vào mùa mưa?",
            focus="overview",
            best_match=None,
            matches=[],
        )

        self.assertEqual(route["route"], "general_agri")
        self.assertEqual(route["reason"], "broad_plant_request_without_internal_match")

    def test_general_agri_fallback_for_unknown_crop_overview_question(self) -> None:
        answer = chatbot_service._build_general_agri_fallback(
            "Cây mít thường hay gặp những bệnh hay vấn đề nào?",
            "overview",
        )

        self.assertIn("Nhóm vấn đề thường gặp", answer)
        self.assertIn("Bệnh nấm lá", answer)

    def test_classify_route_for_out_of_scope_question(self) -> None:
        route = chatbot_service._classify_route(
            message="Viết code Python để gọi API cho tôi",
            focus="overview",
            best_match=None,
            matches=[],
        )

        self.assertEqual(route["route"], "reject")

    def test_general_agri_fallback_should_not_hallucinate_disease(self) -> None:
        answer = chatbot_service._build_general_agri_fallback(
            "Đất vườn giữ nước lâu sau mưa, nên xử lý thoát nước thế nào để giảm thối rễ?",
            "overview",
        )

        self.assertIn("Ưu tiên kiểm tra", answer)
        self.assertNotIn("CHẨN ĐOÁN/THÔNG TIN THAM CHIẾU", answer)

    def test_reasoning_path_should_not_fallback_to_unrelated_grounded_match(self) -> None:
        message = (
            "Cà chua trồng ngoài trời, sau 5 ngày mưa liên tục thì lá già xuất hiện đốm nâu "
            "có quầng vàng, tôi đã phun Mancozeb 2 lần nhưng bệnh vẫn lan. "
            "Bước tiếp theo nên kiểm tra gì trước?"
        )

        with patch.object(type(chuyen_gia), "is_available", new_callable=PropertyMock, return_value=False):
            answer = chuyen_gia.tro_chuyen_co_ngu_canh(
                message,
                lich_su=[],
                grounding_context="[Nguồn 1] Cà Chua: Đốm Đen",
                response_directive="Chỉ trả lời đúng trọng tâm.",
            )

        self.assertIn("Chưa thể dùng AI suy luận nâng cao lúc này", answer)
        self.assertNotIn("CHẨN ĐOÁN/THÔNG TIN THAM CHIẾU", answer)


if __name__ == "__main__":
    unittest.main()
