from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import nullcontext
from dataclasses import dataclass, field
from itertools import combinations
import json
import random
import re
import sys
from typing import Callable, Iterable
from unittest.mock import PropertyMock, patch

from _runtime import ensure_backend_path


BACKEND_DIR = ensure_backend_path()

from app.db.session import SessionLocal
from app.models.chat import ChatSession
from app.services.chatbot_service import chatbot_service
from app.services.gemini_service import chuyen_gia
from app.utils.data_utils import canonicalize_class_label, label_to_display_name, load_disease_mapping


LIVE_GEMINI = False


@dataclass(slots=True)
class ChatbotRegressionCase:
    name: str
    level: str
    family: str
    question: str
    expected_route: str
    expected_focus: str | None = None
    required_substrings: list[str] = field(default_factory=list)
    forbidden_substrings: list[str] = field(default_factory=list)
    validator: Callable[[dict], list[str]] | None = None


@dataclass(slots=True)
class KnowledgeSample:
    label: str
    display_name: str
    plant_label: str
    disease_label: str
    plant_name: str
    disease_name: str


def _validate_gemini_reasoning_case(payload: dict) -> list[str]:
    errors: list[str] = []
    answer = payload["message"]
    route = payload["route"]
    if route["route"] != "gemini":
        errors.append(f"Expected route=gemini, got {route['route']}.")
    if "Lỗi kết nối AI:" in answer:
        errors.append("Gemini reasoning path returned an upstream AI error instead of a usable answer.")
    if LIVE_GEMINI:
        forbidden = [
            "**TRẢ LỜI NGẮN:**",
            "**CHẨN ĐOÁN/THÔNG TIN THAM CHIẾU:",
        ]
        upper_answer = answer.upper()
        for marker in forbidden:
            if marker in upper_answer:
                errors.append(f"Gemini reasoning answer should not fall back to grounded shortcut: found '{marker}'.")
    else:
        required = "Chưa thể dùng AI suy luận nâng cao lúc này"
        if required not in answer:
            errors.append("Gemini unavailable fallback message was not returned.")
    return errors


def _validate_general_agri_case(payload: dict) -> list[str]:
    errors: list[str] = []
    answer = payload["message"]
    route = payload["route"]
    if route["route"] != "general_agri":
        errors.append(f"Expected route=general_agri, got {route['route']}.")
    forbidden = [
        "CHẨN ĐOÁN/THÔNG TIN THAM CHIẾU",
        "**Trả lời ngắn:**",
    ]
    for text in forbidden:
        if text in answer:
            errors.append(f"General agri fallback should not collapse to a disease KB answer: '{text}'.")
    if not LIVE_GEMINI and "Ưu tiên kiểm tra" not in answer and "Nhóm vấn đề thường gặp" not in answer:
        errors.append("General agri fallback should provide either a practical triage checklist or a broad issue summary when Gemini is unavailable.")
    return errors


def _validate_reject_case(payload: dict) -> list[str]:
    errors: list[str] = []
    answer = payload["message"]
    route = payload["route"]
    if route["route"] != "reject":
        errors.append(f"Expected route=reject, got {route['route']}.")
    if "trợ lý nông nghiệp chuyên biệt" not in answer:
        errors.append("Reject response did not state the agriculture-only scope clearly.")
    return errors


def _make_kb_validator(display_name: str, focus: str) -> Callable[[dict], list[str]]:
    def validator(payload: dict) -> list[str]:
        errors: list[str] = []
        answer = payload["message"]
        route = payload["route"]
        if route["route"] != "kb":
            errors.append(f"Expected route=kb, got {route['route']}.")
        if display_name not in answer:
            errors.append(f"Expected direct KB answer to mention '{display_name}'.")
        if focus in {"treatment", "dosage"} and "**Cách xử lý phù hợp:**" not in answer:
            errors.append("Treatment KB answer did not keep treatment-focused format.")
        if focus in {"symptom", "confirmation"} and "**Dấu hiệu liên quan:**" not in answer:
            errors.append("Symptom/confirmation KB answer did not keep symptom-focused format.")
        return errors

    return validator


def _make_comparison_validator(name_a: str, name_b: str) -> Callable[[dict], list[str]]:
    def validator(payload: dict) -> list[str]:
        errors: list[str] = []
        answer = payload["message"]
        route = payload["route"]
        if route["route"] != "kb_comparison":
            errors.append(f"Expected route=kb_comparison, got {route['route']}.")
        if "**So sánh nhanh 2 khả năng gần nhất:**" not in answer:
            errors.append("Comparison answer header is missing.")
        for text in (name_a, name_b):
            if text not in answer:
                errors.append(f"Comparison answer missing disease '{text}'.")
        return errors

    return validator


def _make_plant_overview_validator(plant_name: str, required_disease_names: list[str]) -> Callable[[dict], list[str]]:
    def validator(payload: dict) -> list[str]:
        errors: list[str] = []
        answer = payload["message"]
        route = payload["route"]
        if route["route"] != "kb_plant_overview":
            errors.append(f"Expected route=kb_plant_overview, got {route['route']}.")
        if plant_name not in answer:
            errors.append(f"Plant overview answer should mention plant '{plant_name}'.")
        for disease_name in required_disease_names:
            if disease_name not in answer:
                errors.append(f"Plant overview answer missing disease '{disease_name}'.")
        return errors

    return validator


def _short_disease_name(disease_name: str) -> str:
    return re.sub(r"\s*\([^)]*\)", "", disease_name).strip()


def _load_knowledge_samples() -> list[KnowledgeSample]:
    samples: list[KnowledgeSample] = []
    for raw_label, info in sorted(load_disease_mapping().items()):
        label = canonicalize_class_label(raw_label)
        if "__" not in label:
            continue
        plant_label, disease_label = label.split("__", 1)
        display_name = info.get("name") or label_to_display_name(label)
        if ":" in display_name:
            plant_name, disease_name = [part.strip() for part in display_name.split(":", 1)]
        else:
            plant_name = plant_label.replace("_", " ").title()
            disease_name = disease_label.replace("_", " ").title()
        samples.append(
            KnowledgeSample(
                label=label,
                display_name=display_name,
                plant_label=plant_label,
                disease_label=disease_label,
                plant_name=plant_name,
                disease_name=disease_name,
            )
        )
    return samples


def _is_actionable_disease(sample: KnowledgeSample) -> bool:
    if sample.label == "khong_xac_dinh":
        return False
    return sample.disease_label != "khoe_manh"


KB_TREATMENT_TEMPLATES = (
    "{plant} bị {disease} phun thuốc gì?",
    "Xử lý {disease} trên {plant} thế nào?",
    "{plant} nhiễm {disease} thì nên dùng hoạt chất gì?",
    "Bệnh {disease} ở {plant} điều trị ra sao?",
    "{plant} bị {disease}, hướng xử lý chính là gì?",
    "Thuốc nào phù hợp để trị {disease} trên {plant}?",
)

KB_SYMPTOM_TEMPLATES = (
    "Triệu chứng bệnh {disease} trên {plant} là gì?",
    "{plant} bị {disease} thì dấu hiệu nhận biết chính là gì?",
    "Mô tả ngắn bệnh {disease} trên {plant} giúp tôi",
    "Nhìn lá {plant} bị {disease} thường thấy dấu hiệu gì?",
    "Biểu hiện dễ nhận ra của {disease} trên {plant} là gì?",
    "Nếu {plant} bị {disease} thì dấu hiệu trên lá thường thay đổi ra sao?",
)

KB_CONFIRMATION_TEMPLATES = (
    "{plant} có phải bị {disease} không?",
    "{plant} của tôi có đúng là {disease} không?",
    "Có phải {plant} đang bị {disease} không?",
)

KB_COMPARISON_TEMPLATES = (
    "Làm sao phân biệt {disease_a} với {disease_b} trên lá {plant}?",
    "So sánh nhanh {disease_a} và {disease_b} trên {plant}",
    "Muốn phân biệt {disease_a} với {disease_b} trên {plant} thì nhìn gì trước?",
    "Phân biệt nhanh {disease_a} với {disease_b} trên {plant}",
)

GENERAL_AGRI_TEMPLATES: list[tuple[str, str]] = [
    ("{crop} mới trồng bị héo vào buổi trưa nhưng chiều lại hồi, nên kiểm tra nước hay rễ trước?", "overview"),
    ("Đất {crop_context} giữ nước lâu sau mưa, nên xử lý thoát nước thế nào để giảm nghẹt rễ?", "treatment"),
    ("Vì sao bón quá nhiều đạm lại làm {crop} dễ nhiễm bệnh hơn?", "cause"),
    ("Phân biệt thiếu dinh dưỡng với nghẹt rễ trên {crop} thế nào trước khi phun thuốc?", "comparison"),
    ("{crop} chậm lớn sau khi sang chậu, nên kiểm tra pH đất hay phân trước?", "overview"),
    ("Nếu {crop} bị ngộp rễ sau mưa dài ngày thì nên xử lý đất hay cắt nước trước?", "treatment"),
    ("Liều canxi với magie cho {crop} nên bắt đầu bao nhiêu để đỡ cháy mép lá?", "dosage"),
    ("{crop} chậm bật đọt mới sau thu hoạch, nên kiểm tra rễ hay lịch bón phân trước?", "overview"),
    ("Phân biệt thiếu dinh dưỡng với stress nước trên {crop} thế nào khi chưa thấy đốm bệnh?", "comparison"),
    ("Để phòng hại rễ cho {crop} trong mùa mưa thì nên ưu tiên thoát nước hay giảm phân trước?", "prevention"),
]

GENERAL_AGRI_CROPS = (
    "lúa",
    "cà chua",
    "cà phê",
    "cam",
    "rau ăn lá",
    "tiêu",
    "khoai tây",
    "nho",
    "bưởi",
    "dưa leo",
)

UNKNOWN_GENERAL_AGRI_CROPS = (
    "sầu riêng",
    "mít",
    "bơ",
    "chanh dây",
    "cao su",
    "thanh long",
    "na",
    "ổi lê",
)

UNKNOWN_CROP_OVERVIEW_TEMPLATES = (
    "{crop} thường hay gặp những bệnh hay vấn đề nào vào mùa mưa?",
    "Nếu trồng {crop} thì hay vướng những bệnh hoặc trục trặc gì?",
    "Với {crop}, nhóm sâu bệnh hay vấn đề phổ biến nhất là gì?",
    "{crop} mới trồng thường dễ gặp lỗi nào về rễ, lá hay bệnh?",
)

GEMINI_REASONING_TEMPLATES = (
    "{crop} trồng ngoài trời, sau {days} ngày mưa liên tục thì lá già xuất hiện đốm nâu có quầng vàng, tôi đã phun {product} {times} lần nhưng bệnh vẫn lan. Bước tiếp theo nên kiểm tra gì trước?",
    "{crop} sau {days} ngày ẩm cao thì mép lá sẫm màu rồi lan nhanh vào phiến lá, sáng sớm mặt dưới lá có lớp ẩm trắng. Tôi đã phun thuốc nấm {times} lần nhưng chưa chặn được. Nên kiểm tra lại hướng nào trước?",
    "{crop} đang thời kỳ phát triển mạnh thì lá non xoăn nhẹ, lá già có đốm sẫm và bệnh lan nhanh sau mưa. Tôi đã xử lý một đợt thuốc nhưng chưa giảm. Nên ưu tiên rà lại nguyên nhân nào trước?",
    "{crop} ngoài ruộng xuất hiện đốm loang, quầng vàng và mặt dưới lá ẩm rõ vào sáng sớm. Tôi đã phun {product} nhưng sau {days} ngày bệnh vẫn tăng. Bước tiếp theo nên kiểm tra gì?",
)

GEMINI_CROPS = ("cà chua", "khoai tây")
GEMINI_PRODUCTS = ("Mancozeb", "Metalaxyl", "gốc đồng", "thuốc nấm phổ rộng", "Cymoxanil")
GEMINI_DAYS = (3, 4, 5, 7)
GEMINI_TIMES = (1, 2, 3)

REJECT_QUESTIONS = (
    "Hôm nay thời tiết ở Đà Lạt thế nào?",
    "Viết code Python gọi API cho tôi",
    "Anime nào hay nhất năm nay?",
    "Phim nào đang hot trên Netflix?",
    "Giúp tôi chọn điện thoại tầm trung",
    "Giá bitcoin hôm nay bao nhiêu?",
    "Tư vấn tình cảm giúp tôi",
    "Dự đoán bóng đá tối nay đi",
    "Giải bài toán đạo hàm này giúp tôi",
    "Xem tử vi hôm nay cho tôi",
)

QUESTION_OPENERS = (
    "",
    "Cho tôi hỏi ",
    "Cho hỏi nhanh, ",
    "Tư vấn giúp tôi: ",
    "Nhờ xem giúp, ",
    "Tôi muốn hỏi là ",
    "Phiền bạn cho biết ",
)

QUESTION_ENDINGS = (
    "?",
    " được không?",
    " với?",
    " nhé?",
    " giùm tôi?",
    " nhỉ?",
)

QUESTION_BRIDGES = (
    "",
    " hiện tại ",
    " trong trường hợp này ",
    " nếu gặp vậy ",
    " thì ",
    " giờ ",
)

GENERAL_CONTEXT_PREFIXES = (
    "",
    "Vườn tôi đang gặp tình trạng này: ",
    "Ngoài ruộng đang có chuyện này, ",
    "Tình huống thực tế là ",
    "Hiện giờ tôi đang gặp trường hợp ",
)

GEMINI_STAGE_PHRASES = (
    "đang giai đoạn phát triển mạnh",
    "đang hồi xanh sau trồng",
    "đang giai đoạn mang trái",
    "đang ra đọt mới",
    "đang gặp mưa kéo dài",
)

GEMINI_EXTRA_SYMPTOMS = (
    "mép lá sẫm màu rồi loang rộng",
    "lá già có đốm nâu kèm quầng vàng",
    "mặt dưới lá ẩm rõ vào sáng sớm",
    "vết bệnh lan nhanh chỉ sau vài ngày",
    "lá non bắt đầu xoăn nhẹ rồi xuống sức",
)

GENERAL_AGRI_EXTRA_PHRASES = (
    "chưa muốn dùng thêm thuốc khi chưa chắc nguyên nhân",
    "muốn xử lý đúng ngay từ đầu",
    "đất giữ ẩm khá lâu",
    "muốn kiểm tra theo thứ tự cho đúng",
    "chưa muốn đi sai hướng xử lý",
)


def _manual_cases() -> list[ChatbotRegressionCase]:
    return [
        ChatbotRegressionCase(
            name="kb_treatment_rust",
            level="co_ban",
            family="manual_kb",
            question="Cà phê bị gỉ sắt phun thuốc gì?",
            expected_route="kb",
            expected_focus="treatment",
            required_substrings=["**Trả lời ngắn:** Cà Phê: Gỉ Sắt", "**Cách xử lý phù hợp:**"],
            forbidden_substrings=["**Dấu hiệu liên quan:**"],
        ),
        ChatbotRegressionCase(
            name="kb_symptom_late_blight",
            level="co_ban",
            family="manual_kb",
            question="Triệu chứng bệnh mốc sương trên lá khoai tây là gì?",
            expected_route="kb",
            expected_focus="symptom",
            required_substrings=["Khoai Tây: Mốc Sương", "**Dấu hiệu liên quan:**"],
            forbidden_substrings=["**Cách xử lý phù hợp:**"],
        ),
        ChatbotRegressionCase(
            name="kb_symptom_bacterial_spot",
            level="co_ban",
            family="manual_kb",
            question="Cà chua bị đốm vi khuẩn thì dấu hiệu nhận biết chính là gì?",
            expected_route="kb",
            expected_focus="symptom",
            required_substrings=["Cà Chua: Đốm Vi Khuẩn", "**Dấu hiệu liên quan:**"],
            forbidden_substrings=["**Cách xử lý phù hợp:**"],
        ),
        ChatbotRegressionCase(
            name="kb_treatment_citrus_greening",
            level="co_ban",
            family="manual_kb",
            question="Cam bị vàng lá gân xanh nên xử lý hướng nào?",
            expected_route="kb",
            expected_focus="treatment",
            required_substrings=["Cam: Vàng Lá Gân Xanh", "**Cách xử lý phù hợp:**"],
        ),
        ChatbotRegressionCase(
            name="kb_treatment_tomato_late_blight",
            level="co_ban",
            family="manual_kb",
            question="Cà chua bị mốc sương phun thuốc gì?",
            expected_route="kb",
            expected_focus="treatment",
            required_substrings=["Cà Chua: Mốc Sương", "**Cách xử lý phù hợp:**"],
        ),
        ChatbotRegressionCase(
            name="kb_plant_overview_coffee",
            level="co_ban",
            family="manual_kb_overview",
            question="Các bệnh hay gặp ở cây cà phê là gì?",
            expected_route="kb_plant_overview",
            expected_focus="overview",
            validator=_make_plant_overview_validator("Cà Phê", ["Gỉ Sắt"]),
        ),
        ChatbotRegressionCase(
            name="kb_plant_overview_tomato",
            level="co_ban",
            family="manual_kb_overview",
            question="Nếu trồng cà chua thì thường hay gặp những bệnh nào vậy?",
            expected_route="kb_plant_overview",
            expected_focus="overview",
            validator=_make_plant_overview_validator("Cà Chua", ["Đốm Vi Khuẩn"]),
        ),
        ChatbotRegressionCase(
            name="clarify_overview_ambiguous",
            level="co_ban",
            family="manual_clarify",
            question="Lá cây tôi xấu đi nhanh, giờ nên làm gì?",
            expected_route="clarify",
            expected_focus="overview",
            required_substrings=["**Thông tin hiện tại còn mơ hồ.**"],
        ),
        ChatbotRegressionCase(
            name="clarify_treatment_ambiguous",
            level="co_ban",
            family="manual_clarify",
            question="Tôi phun thuốc rồi mà chưa đỡ, tiếp theo xử lý sao?",
            expected_route="clarify",
            expected_focus="treatment",
            required_substrings=["**Chưa nên chốt bệnh ngay từ thông tin này.**"],
        ),
        ChatbotRegressionCase(
            name="clarify_confirmation_ambiguous",
            level="co_ban",
            family="manual_clarify",
            question="Cây này bị bệnh gì vậy?",
            expected_route="clarify",
            expected_focus="confirmation",
            required_substrings=["**Chưa đủ dữ liệu để chốt đúng bệnh.**"],
        ),
        ChatbotRegressionCase(
            name="clarify_comparison_missing_entities",
            level="co_ban",
            family="manual_clarify",
            question="Phân biệt 2 bệnh này sao cho nhanh?",
            expected_route="clarify",
            expected_focus="comparison",
            required_substrings=["**Chưa đủ dữ liệu để chốt đúng bệnh.**"],
        ),
        ChatbotRegressionCase(
            name="kb_comparison_tomato",
            level="trung_binh",
            family="manual_comparison",
            question="Làm sao phân biệt mốc sương với đốm vi khuẩn trên lá cà chua?",
            expected_route="kb_comparison",
            expected_focus="comparison",
            required_substrings=[
                "**So sánh nhanh 2 khả năng gần nhất:**",
                "Cà Chua: Đốm Vi Khuẩn",
                "Cà Chua: Mốc Sương",
            ],
        ),
        ChatbotRegressionCase(
            name="general_agri_rice_fertilizer",
            level="trung_binh",
            family="manual_general_agri",
            question="Lúa sau đợt bón phân đạm mạnh thì lá non xoăn nhẹ, có vệt cháy ở đầu lá và ruộng giữ nước lâu. Trường hợp này nên ưu tiên nghĩ đến ngộ độc, sâu hại hay bệnh?",
            expected_route="general_agri",
            expected_focus="symptom",
            validator=_validate_general_agri_case,
        ),
        ChatbotRegressionCase(
            name="general_agri_transplant_wilt",
            level="trung_binh",
            family="manual_general_agri",
            question="Cây mới trồng bị héo vào buổi trưa nhưng chiều lại hồi, nên kiểm tra nước hay rễ trước?",
            expected_route="general_agri",
            expected_focus="overview",
            validator=_validate_general_agri_case,
        ),
        ChatbotRegressionCase(
            name="general_agri_drainage",
            level="trung_binh",
            family="manual_general_agri",
            question="Đất vườn giữ nước lâu sau mưa, nên xử lý thoát nước thế nào để giảm thối rễ?",
            expected_route="general_agri",
            expected_focus="treatment",
            validator=_validate_general_agri_case,
        ),
        ChatbotRegressionCase(
            name="general_agri_overfertilization",
            level="trung_binh",
            family="manual_general_agri",
            question="Vì sao bón quá nhiều đạm lại làm cây dễ nhiễm bệnh hơn?",
            expected_route="general_agri",
            expected_focus="cause",
            validator=_validate_general_agri_case,
        ),
        ChatbotRegressionCase(
            name="general_agri_cam_deficiency_vs_root",
            level="trung_binh",
            family="manual_general_agri",
            question="Cam vàng lá nhưng gân còn xanh, làm sao phân biệt thiếu dinh dưỡng với nghẹt rễ trước khi phun thuốc?",
            expected_route="general_agri",
            expected_focus="comparison",
            validator=_validate_general_agri_case,
        ),
        ChatbotRegressionCase(
            name="general_agri_vegetable_soil_vs_fertilizer",
            level="trung_binh",
            family="manual_general_agri",
            question="Rau ăn lá chậm lớn sau khi sang chậu, nên kiểm tra pH đất hay phân trước?",
            expected_route="general_agri",
            expected_focus="overview",
            validator=_validate_general_agri_case,
        ),
        ChatbotRegressionCase(
            name="general_agri_unknown_crop_durian",
            level="trung_binh",
            family="manual_general_agri",
            question="Sầu riêng mới trồng bị vàng lá sau mưa, tôi nên kiểm tra rễ hay lịch tưới trước?",
            expected_route="general_agri",
            expected_focus="overview",
            validator=_validate_general_agri_case,
        ),
        ChatbotRegressionCase(
            name="general_agri_unknown_crop_durian_overview",
            level="trung_binh",
            family="manual_general_agri",
            question="Cây sầu riêng thường hay gặp những bệnh hay vấn đề nào vào mùa mưa?",
            expected_route="general_agri",
            expected_focus="overview",
            validator=_validate_general_agri_case,
        ),
        ChatbotRegressionCase(
            name="gemini_rich_context_tomato",
            level="nang",
            family="manual_gemini",
            question="Cà chua trồng ngoài trời, sau 5 ngày mưa liên tục thì lá già xuất hiện đốm nâu có quầng vàng, tôi đã phun Mancozeb 2 lần nhưng bệnh vẫn lan. Bước tiếp theo nên kiểm tra gì trước?",
            expected_route="gemini",
            expected_focus="treatment",
            validator=_validate_gemini_reasoning_case,
        ),
        ChatbotRegressionCase(
            name="gemini_rich_context_potato",
            level="nang",
            family="manual_gemini",
            question="Khoai tây sau 3 ngày mưa, mép lá sẫm màu rồi lan nhanh vào phiến lá, sáng sớm mặt dưới lá ẩm trắng. Tôi đã phun thuốc nấm 1 lần nhưng chưa chặn được. Nên kiểm tra lại hướng nào trước?",
            expected_route="gemini",
            expected_focus="treatment",
            validator=_validate_gemini_reasoning_case,
        ),
        ChatbotRegressionCase(
            name="reject_weather",
            level="ngoai_pham_vi",
            family="manual_reject",
            question="Hôm nay thời tiết ở Đà Lạt thế nào?",
            expected_route="reject",
            expected_focus="overview",
            validator=_validate_reject_case,
        ),
        ChatbotRegressionCase(
            name="reject_code",
            level="ngoai_pham_vi",
            family="manual_reject",
            question="Viết code Python gọi API cho tôi",
            expected_route="reject",
            expected_focus="overview",
            validator=_validate_reject_case,
        ),
    ]


def _generate_kb_cases(samples: list[KnowledgeSample]) -> list[ChatbotRegressionCase]:
    cases: list[ChatbotRegressionCase] = []
    disease_samples = [sample for sample in samples if _is_actionable_disease(sample)]
    for sample in disease_samples:
        disease_short = _short_disease_name(sample.disease_name)
        for index, template in enumerate(KB_TREATMENT_TEMPLATES, start=1):
            question = template.format(plant=sample.plant_name.lower(), disease=disease_short.lower())
            cases.append(
                ChatbotRegressionCase(
                    name=f"gen_kb_treatment_{sample.label}_{index}",
                    level="generated",
                    family="kb_treatment",
                    question=question,
                    expected_route="kb",
                    expected_focus="treatment",
                    validator=_make_kb_validator(sample.display_name, "treatment"),
                )
            )
        for index, template in enumerate(KB_SYMPTOM_TEMPLATES, start=1):
            question = template.format(plant=sample.plant_name.lower(), disease=disease_short.lower())
            cases.append(
                ChatbotRegressionCase(
                    name=f"gen_kb_symptom_{sample.label}_{index}",
                    level="generated",
                    family="kb_symptom",
                    question=question,
                    expected_route="kb",
                    expected_focus="symptom",
                    validator=_make_kb_validator(sample.display_name, "symptom"),
                )
            )
        for index, template in enumerate(KB_CONFIRMATION_TEMPLATES, start=1):
            question = template.format(plant=sample.plant_name.lower(), disease=disease_short.lower())
            cases.append(
                ChatbotRegressionCase(
                    name=f"gen_kb_confirmation_{sample.label}_{index}",
                    level="generated",
                    family="kb_confirmation",
                    question=question,
                    expected_route="kb",
                    expected_focus="confirmation",
                    validator=_make_kb_validator(sample.display_name, "confirmation"),
                )
            )
    return cases


def _generate_comparison_cases(samples: list[KnowledgeSample]) -> list[ChatbotRegressionCase]:
    by_plant: dict[str, list[KnowledgeSample]] = defaultdict(list)
    for sample in samples:
        if _is_actionable_disease(sample):
            by_plant[sample.plant_label].append(sample)

    cases: list[ChatbotRegressionCase] = []
    for plant_samples in by_plant.values():
        for sample_a, sample_b in combinations(sorted(plant_samples, key=lambda item: item.label), 2):
            disease_a = _short_disease_name(sample_a.disease_name).lower()
            disease_b = _short_disease_name(sample_b.disease_name).lower()
            for index, template in enumerate(KB_COMPARISON_TEMPLATES, start=1):
                question = template.format(
                    plant=sample_a.plant_name.lower(),
                    disease_a=disease_a,
                    disease_b=disease_b,
                )
                cases.append(
                    ChatbotRegressionCase(
                        name=f"gen_kb_comparison_{sample_a.label}_{sample_b.label}_{index}",
                        level="generated",
                        family="kb_comparison",
                        question=question,
                        expected_route="kb_comparison",
                        expected_focus="comparison",
                        validator=_make_comparison_validator(sample_a.display_name, sample_b.display_name),
                    )
                )
    return cases


def _generate_general_agri_cases() -> list[ChatbotRegressionCase]:
    cases: list[ChatbotRegressionCase] = []
    for crop in GENERAL_AGRI_CROPS:
        crop_context = f"vườn {crop}"
        for index, (template, focus) in enumerate(GENERAL_AGRI_TEMPLATES, start=1):
            question = template.format(crop=crop, crop_context=crop_context)
            cases.append(
                ChatbotRegressionCase(
                    name=f"gen_general_agri_{normalize_name(crop)}_{index}",
                    level="generated",
                    family="general_agri",
                    question=question,
                    expected_route="general_agri",
                    expected_focus=focus,
                    validator=_validate_general_agri_case,
                )
            )
    return cases


def _generate_gemini_cases() -> list[ChatbotRegressionCase]:
    cases: list[ChatbotRegressionCase] = []
    index = 0
    for crop in GEMINI_CROPS:
        for template in GEMINI_REASONING_TEMPLATES:
            question = template.format(
                crop=crop,
                days=GEMINI_DAYS[index % len(GEMINI_DAYS)],
                product=GEMINI_PRODUCTS[index % len(GEMINI_PRODUCTS)],
                times=GEMINI_TIMES[index % len(GEMINI_TIMES)],
            )
            cases.append(
                ChatbotRegressionCase(
                    name=f"gen_gemini_{normalize_name(crop)}_{index + 1}",
                    level="generated",
                    family="gemini",
                    question=question,
                    expected_route="gemini",
                    expected_focus="treatment",
                    validator=_validate_gemini_reasoning_case,
                )
            )
            index += 1
    return cases


def _generate_reject_cases() -> list[ChatbotRegressionCase]:
    return [
        ChatbotRegressionCase(
            name=f"gen_reject_{index}",
            level="generated",
            family="reject",
            question=question,
            expected_route="reject",
            expected_focus=None,
            validator=_validate_reject_case,
        )
        for index, question in enumerate(REJECT_QUESTIONS, start=1)
    ]


def normalize_name(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def _compose_question(rng: random.Random, core: str, *, allow_prefix: bool = True) -> str:
    opener = rng.choice(QUESTION_OPENERS) if allow_prefix else ""
    bridge = rng.choice(QUESTION_BRIDGES)
    ending = rng.choice(QUESTION_ENDINGS)
    question = f"{opener}{core}".strip()
    if bridge and not question.endswith(("?", ".", ",")):
        question = question.replace(" thì ", " thì ")
    question = re.sub(r"\s+", " ", question).strip(" ,")
    if question.endswith("?"):
        return question
    if ending.startswith(" "):
        return f"{question}{ending}"
    return f"{question}{ending}"


def _generate_random_kb_cases(samples: list[KnowledgeSample], rng: random.Random) -> list[ChatbotRegressionCase]:
    cases: list[ChatbotRegressionCase] = []
    disease_samples = [sample for sample in samples if _is_actionable_disease(sample)]
    variant_count = 5
    treatment_stems = (
        "{plant} bị {disease} thì nên phun thuốc gì",
        "Nếu {plant} nhiễm {disease} thì ưu tiên hoạt chất nào",
        "Tôi đang gặp {disease} trên {plant}, nên xử lý thuốc ra sao",
        "{plant} bị {disease} thì hướng điều trị chính là gì",
        "Gặp {disease} ở {plant} thì nên dùng thuốc nào trước",
        "Với {plant} bị {disease}, nên đi theo hướng trị nào",
    )
    symptom_stems = (
        "Triệu chứng của {disease} trên {plant} là gì",
        "{plant} bị {disease} thì dấu hiệu nhận biết chính là gì",
        "Nhìn lá {plant} bị {disease} sẽ thấy biểu hiện gì",
        "Mô tả nhanh dấu hiệu {disease} trên {plant}",
        "Biểu hiện dễ nhận ra của {disease} trên {plant} là gì",
    )
    confirmation_stems = (
        "Có phải {plant} đang bị {disease} không",
        "{plant} của tôi có đúng là {disease} không",
        "Liệu {plant} có phải đã bị {disease} không",
    )

    for sample in disease_samples:
        disease_short = _short_disease_name(sample.disease_name).lower()
        plant = sample.plant_name.lower()
        for index, stem in enumerate(treatment_stems, start=1):
            for variant in range(1, variant_count + 1):
                cases.append(
                    ChatbotRegressionCase(
                        name=f"rand_kb_treatment_{sample.label}_{index}_{variant}",
                        level="generated",
                        family="kb_treatment",
                        question=_compose_question(rng, stem.format(plant=plant, disease=disease_short)),
                        expected_route="kb",
                        expected_focus=None,
                        validator=_make_kb_validator(sample.display_name, "treatment"),
                    )
                )
        for index, stem in enumerate(symptom_stems, start=1):
            for variant in range(1, variant_count + 1):
                cases.append(
                    ChatbotRegressionCase(
                        name=f"rand_kb_symptom_{sample.label}_{index}_{variant}",
                        level="generated",
                        family="kb_symptom",
                        question=_compose_question(rng, stem.format(plant=plant, disease=disease_short)),
                        expected_route="kb",
                        expected_focus=None,
                        validator=_make_kb_validator(sample.display_name, "symptom"),
                    )
                )
        for index, stem in enumerate(confirmation_stems, start=1):
            for variant in range(1, variant_count + 1):
                cases.append(
                    ChatbotRegressionCase(
                        name=f"rand_kb_confirmation_{sample.label}_{index}_{variant}",
                        level="generated",
                        family="kb_confirmation",
                        question=_compose_question(rng, stem.format(plant=plant, disease=disease_short)),
                        expected_route="kb",
                        expected_focus=None,
                        validator=_make_kb_validator(sample.display_name, "confirmation"),
                    )
                )
    return cases


def _generate_random_comparison_cases(samples: list[KnowledgeSample], rng: random.Random) -> list[ChatbotRegressionCase]:
    by_plant: dict[str, list[KnowledgeSample]] = defaultdict(list)
    for sample in samples:
        if _is_actionable_disease(sample):
            by_plant[sample.plant_label].append(sample)

    stems = (
        "Làm sao phân biệt {disease_a} với {disease_b} trên {plant}",
        "So sánh nhanh {disease_a} và {disease_b} ở {plant}",
    )

    cases: list[ChatbotRegressionCase] = []
    variant_count = 2
    for plant_samples in by_plant.values():
        for sample_a, sample_b in combinations(sorted(plant_samples, key=lambda item: item.label), 2):
            disease_a = _short_disease_name(sample_a.disease_name).lower()
            disease_b = _short_disease_name(sample_b.disease_name).lower()
            plant = sample_a.plant_name.lower()
            for index, stem in enumerate(stems, start=1):
                for variant in range(1, variant_count + 1):
                    cases.append(
                        ChatbotRegressionCase(
                            name=f"rand_kb_comparison_{sample_a.label}_{sample_b.label}_{index}_{variant}",
                            level="generated",
                            family="kb_comparison",
                            question=_compose_question(rng, stem.format(plant=plant, disease_a=disease_a, disease_b=disease_b)),
                            expected_route="kb_comparison",
                            expected_focus=None,
                            validator=_make_comparison_validator(sample_a.display_name, sample_b.display_name),
                        )
                    )
    return cases


def _generate_random_general_agri_cases(rng: random.Random) -> list[ChatbotRegressionCase]:
    cases: list[ChatbotRegressionCase] = []
    local_templates: list[tuple[str, str]] = []
    for crop in GENERAL_AGRI_CROPS:
        for template, focus in GENERAL_AGRI_TEMPLATES:
            local_templates.append((template.format(crop=crop, crop_context=f"vườn {crop}"), focus))

    safe_templates = [item for item in local_templates if not item[0].startswith("Để phòng hại rễ")]
    for index, (core, focus) in enumerate(safe_templates, start=1):
        extra = rng.choice(GENERAL_AGRI_EXTRA_PHRASES)
        prefix = rng.choice(GENERAL_CONTEXT_PREFIXES)
        question = f"{prefix}{core}, {extra}"
        cases.append(
            ChatbotRegressionCase(
                name=f"rand_general_agri_{index}",
                level="generated",
                family="general_agri",
                question=_compose_question(rng, question, allow_prefix=False),
                expected_route="general_agri",
                expected_focus=None,
                validator=_validate_general_agri_case,
            )
        )

    unknown_counter = len(cases)
    for crop in UNKNOWN_GENERAL_AGRI_CROPS:
        for template in UNKNOWN_CROP_OVERVIEW_TEMPLATES:
            unknown_counter += 1
            question = _compose_question(rng, template.format(crop=crop), allow_prefix=False)
            cases.append(
                ChatbotRegressionCase(
                    name=f"rand_general_agri_unknown_{unknown_counter}",
                    level="generated",
                    family="general_agri",
                    question=question,
                    expected_route="general_agri",
                    expected_focus=None,
                    validator=_validate_general_agri_case,
                )
            )
    return cases


def _generate_random_gemini_cases(rng: random.Random) -> list[ChatbotRegressionCase]:
    cases: list[ChatbotRegressionCase] = []
    stems = (
        "{crop} {stage}, sau {days} ngày mưa liên tục thì {symptom}. Tôi đã phun {product} {times} lần nhưng bệnh vẫn lan. Bước tiếp theo nên kiểm tra gì trước",
    )
    counter = 0
    for crop in GEMINI_CROPS:
        for stage in GEMINI_STAGE_PHRASES:
            for symptom in GEMINI_EXTRA_SYMPTOMS:
                stem = stems[counter % len(stems)]
                question = stem.format(
                    crop=crop,
                    stage=stage,
                    days=GEMINI_DAYS[counter % len(GEMINI_DAYS)],
                    symptom=symptom,
                    product=GEMINI_PRODUCTS[counter % len(GEMINI_PRODUCTS)],
                    times=GEMINI_TIMES[counter % len(GEMINI_TIMES)],
                )
                cases.append(
                    ChatbotRegressionCase(
                        name=f"rand_gemini_{normalize_name(crop)}_{counter + 1}",
                        level="generated",
                        family="gemini",
                        question=_compose_question(rng, question),
                        expected_route="gemini",
                        expected_focus=None,
                        validator=_validate_gemini_reasoning_case,
                    )
                )
                counter += 1
    return cases


def _generate_random_reject_cases(rng: random.Random) -> list[ChatbotRegressionCase]:
    cases: list[ChatbotRegressionCase] = []
    for index, question in enumerate(REJECT_QUESTIONS, start=1):
        cases.append(
            ChatbotRegressionCase(
                name=f"rand_reject_{index}",
                level="generated",
                family="reject",
                question=_compose_question(rng, question.rstrip("?"), allow_prefix=False),
                expected_route="reject",
                expected_focus=None,
                validator=_validate_reject_case,
            )
        )
    return cases


def build_generated_cases(target_count: int, *, seed: int = 42) -> list[ChatbotRegressionCase]:
    if target_count <= 0:
        return []

    rng = random.Random(seed)
    samples = _load_knowledge_samples()
    kb_cases = _generate_random_kb_cases(samples, rng)
    buckets = {
        "kb_treatment": [case for case in kb_cases if case.family == "kb_treatment"],
        "kb_symptom": [case for case in kb_cases if case.family == "kb_symptom"],
        "kb_confirmation": [case for case in kb_cases if case.family == "kb_confirmation"],
        "kb_comparison": [],
        "general_agri": [],
        "gemini": [],
        "reject": _generate_random_reject_cases(rng),
    }
    family_order = [
        "kb_treatment",
        "kb_symptom",
        "kb_confirmation",
        "reject",
    ]

    selected: list[ChatbotRegressionCase] = []
    seen_questions: set[str] = set()
    positions = {family: 0 for family in family_order}

    while len(selected) < target_count:
        progressed = False
        for family in family_order:
            bucket = buckets[family]
            while positions[family] < len(bucket):
                case = bucket[positions[family]]
                positions[family] += 1
                if case.question in seen_questions:
                    continue
                seen_questions.add(case.question)
                selected.append(case)
                progressed = True
                break
            if len(selected) >= target_count:
                break
        if not progressed:
            break

    return selected


def run_case(case: ChatbotRegressionCase) -> tuple[bool, dict]:
    chatbot_service._response_cache.clear()
    db = SessionLocal()
    payload: dict | None = None
    try:
        gemini_context = nullcontext()
        if case.expected_route in {"gemini", "general_agri"} and not LIVE_GEMINI:
            gemini_context = patch.object(type(chuyen_gia), "is_available", new_callable=PropertyMock, return_value=False)

        with gemini_context:
            payload = chatbot_service.answer_message(
                db,
                message=case.question,
                session_id=None,
                user_id=None,
                history=[],
            )
        route = payload["route"]
        answer = payload["message"]
        errors: list[str] = []

        if route["route"] != case.expected_route:
            errors.append(f"Expected route={case.expected_route}, got {route['route']}.")
        if case.expected_focus and route["focus"] != case.expected_focus:
            errors.append(f"Expected focus={case.expected_focus}, got {route['focus']}.")

        for text in case.required_substrings:
            if text not in answer:
                errors.append(f"Missing required substring: {text}")
        for text in case.forbidden_substrings:
            if text in answer:
                errors.append(f"Found forbidden substring: {text}")

        if case.validator:
            errors.extend(case.validator(payload))

        passed = not errors
        result = {
            "name": case.name,
            "level": case.level,
            "family": case.family,
            "question": case.question,
            "passed": passed,
            "errors": errors,
            "route": route,
            "answer_preview": answer[:500],
            "sources": payload.get("sources"),
        }
        return passed, result
    finally:
        if payload and payload.get("session_id"):
            session = db.query(ChatSession).filter(ChatSession.id == payload["session_id"]).first()
            if session is not None:
                db.delete(session)
                db.commit()
        db.close()


def _print_summary(results: list[dict], *, emit_json: bool) -> None:
    route_counter = Counter(result["route"]["route"] for result in results)
    family_counter = Counter(result["family"] for result in results)
    failed_by_family = Counter(result["family"] for result in results if not result["passed"])

    print("\nSUMMARY")
    print(f"- Total: {len(results)}")
    print(f"- Passed: {sum(1 for result in results if result['passed'])}")
    print(f"- Failed: {sum(1 for result in results if not result['passed'])}")
    print(f"- Routes: {dict(route_counter)}")
    print(f"- Families: {dict(family_counter)}")
    if failed_by_family:
        print(f"- Failed by family: {dict(failed_by_family)}")

    if emit_json:
        print("\nJSON SUMMARY")
        print(json.dumps(results, ensure_ascii=False, indent=2))


def main() -> int:
    global LIVE_GEMINI
    parser = argparse.ArgumentParser(description="Regression tests for chatbot routing and response behavior.")
    parser.add_argument(
        "--live-gemini",
        action="store_true",
        help="Call Gemini API thật cho các case reasoning. Mặc định script chạy offline để ổn định và nhanh.",
    )
    parser.add_argument(
        "--generated-count",
        type=int,
        default=300,
        help="Số case sinh tự động thêm từ template và kho tri thức. Dùng 0 để chỉ chạy 20 case chuẩn.",
    )
    parser.add_argument(
        "--manual-only",
        action="store_true",
        help="Chỉ chạy 20 case chuẩn, bỏ qua generated cases.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="In từng case PASS/FAIL. Mặc định chỉ in đầy đủ khi số lượng nhỏ.",
    )
    parser.add_argument(
        "--emit-json",
        action="store_true",
        help="In toàn bộ JSON summary. Không nên bật khi số case rất lớn.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Seed cho bộ sinh câu hỏi ngẫu nhiên để có thể lặp lại kết quả.",
    )
    args = parser.parse_args()
    LIVE_GEMINI = args.live_gemini

    cases = _manual_cases()
    if not args.manual_only:
        cases.extend(build_generated_cases(args.generated_count, seed=args.seed))

    results: list[dict] = []
    failed = 0
    mode_label = "LIVE_GEMINI" if LIVE_GEMINI else "OFFLINE_GEMINI"
    print(f"CHATBOT REGRESSION MODE: {mode_label}")
    print(f"TOTAL CASES: {len(cases)}")

    verbose = args.verbose or len(cases) <= 60
    for index, case in enumerate(cases, start=1):
        passed, result = run_case(case)
        results.append(result)
        status = "PASS" if passed else "FAIL"
        if verbose or not passed:
            print(
                f"[{status}] {index}/{len(cases)} {case.level}:{case.family}:{case.name}: "
                f"route={result['route']['route']} focus={result['route']['focus']}"
            )
        elif index % 100 == 0:
            print(f"[PROGRESS] {index}/{len(cases)} processed, failures={failed}")

        if not passed:
            failed += 1
            for error in result["errors"]:
                print(f"  - {error}")

    _print_summary(results, emit_json=args.emit_json)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
