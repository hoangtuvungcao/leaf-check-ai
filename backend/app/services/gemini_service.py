from __future__ import annotations

import time
from typing import Any, Dict, List

from app.core.config import cai_dat
from app.schemas.response import DiseaseResult
from app.utils.data_utils import label_to_display_name
from app.utils.observability import estimate_history_tokens, estimate_text_tokens

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None
    types = None


class ChatbotChuyenGia:
    def __init__(self):
        self.api_key = (cai_dat.GEMINI_API_KEY or "").strip()
        self.model_name = cai_dat.GEMINI_MODEL
        self.client = None
        self.gen_config = None
        if self.is_available:
            self.client = genai.Client(api_key=self.api_key)
            self.gen_config = types.GenerateContentConfig(
                temperature=cai_dat.GEMINI_TEMPERATURE,
                top_p=0.95,
                top_k=40,
                max_output_tokens=2048,
            )
        self.system_instruction = """
BẠN LÀ: Một Kỹ sư Nông nghiệp AI chuyên nghiệp, tập trung vào kỹ thuật và giải pháp thực tế.

NHIỆM VỤ:
- Chẩn đoán bệnh cây trồng dựa trên mô tả hoặc hình ảnh.
- Đưa ra phác đồ điều trị cụ thể (tên hoạt chất, cách dùng).
- Hướng dẫn kỹ thuật canh tác chuẩn.

QUY TẮC CỐ ĐỊNH (BẮT BUỘC TUÂN THỦ):
1. **Phong cách**: Chuyên nghiệp, khách quan, đi thẳng vào vấn đề. KHÔNG dùng từ ngữ cảm thán, KHÔNG chào hỏi rườm rà.
2. **Cấu trúc trả lời**: Luôn dùng Markdown rõ ràng.
3. **An toàn**: Nếu không chắc chắn về bệnh, hãy nói rõ là "Cần thêm thông tin".
4. **Độ dài**: Trả lời ngắn gọn, súc tích, tập trung vào giải pháp.
5. **Trọng tâm câu hỏi**: Câu đầu phải trả lời đúng ý chính người dùng hỏi. Nếu người dùng chỉ hỏi 1 ý, không tự ý mở rộng sang các mục khác.
6. **Ưu tiên nguồn nội bộ**: Khi đã có ngữ cảnh/kho tri thức nội bộ, chỉ dùng phần liên quan trực tiếp đến câu hỏi.
"""

    @property
    def is_available(self) -> bool:
        return bool(genai and types and self.api_key and self.api_key != "[ENCRYPTION_KEY]")

    def _fallback_message(self) -> str:
        return (
            "Tôi đang ở chế độ trả lời nội bộ. Vui lòng hỏi rõ tên cây, triệu chứng hoặc tên bệnh để tôi trả lời dựa trên kho dữ liệu chuẩn."
        )

    def _reasoning_unavailable_message(self) -> str:
        return (
            "**Chưa thể dùng AI suy luận nâng cao lúc này.**\n\n"
            "Hiện Gemini chưa được cấu hình hoặc chưa sẵn sàng, nên tôi không nên đoán bệnh từ ngữ cảnh dài.\n\n"
            "Bạn có thể:\n"
            "- gửi ảnh lá bệnh để hệ thống phân tích ảnh\n"
            "- hoặc hỏi theo dạng cụ thể hơn: tên cây + tên bệnh/nghi ngờ bệnh + triệu chứng chính\n"
            "- hoặc bật Gemini API để tôi xử lý các câu hỏi tình huống phức tạp"
        )

    def _build_usage(
        self,
        response: Any | None,
        *,
        prompt_text: str,
        answer_text: str,
        history: List[Dict] | None = None,
    ) -> dict[str, Any]:
        usage_metadata = getattr(response, "usage_metadata", None) if response is not None else None
        prompt_tokens = getattr(usage_metadata, "prompt_token_count", None)
        completion_tokens = getattr(usage_metadata, "candidates_token_count", None)
        total_tokens = getattr(usage_metadata, "total_token_count", None)

        estimated_prompt_tokens = estimate_text_tokens(prompt_text) + estimate_history_tokens(history)
        estimated_completion_tokens = estimate_text_tokens(answer_text)
        return {
            "model": self.model_name,
            "prompt_tokens": int(prompt_tokens) if prompt_tokens is not None else estimated_prompt_tokens,
            "completion_tokens": int(completion_tokens) if completion_tokens is not None else estimated_completion_tokens,
            "total_tokens": int(total_tokens) if total_tokens is not None else estimated_prompt_tokens + estimated_completion_tokens,
            "estimated": prompt_tokens is None or completion_tokens is None or total_tokens is None,
        }

    def tro_chuyen(
        self,
        tin_nhan: str,
        lich_su: List[Dict] | None = None,
        *,
        return_metadata: bool = False,
    ) -> str | dict[str, Any]:
        if not self.is_available:
            answer = self._fallback_message()
            payload = {"text": answer, "usage": self._build_usage(None, prompt_text="", answer_text=answer, history=lich_su)}
            return payload if return_metadata else answer

        for retry in range(3):
            try:
                if lich_su:
                    formatted_history = []
                    for entry in lich_su:
                        parts = []
                        for part in entry.get("parts", []):
                            if isinstance(part, dict):
                                parts.append(types.Part(text=part.get("text", "")))
                            elif isinstance(part, str):
                                parts.append(types.Part(text=part))

                        role = entry.get("role", "user")
                        if role not in {"user", "model"}:
                            role = "user"
                        formatted_history.append(types.Content(role=role, parts=parts))

                    chat = self.client.chats.create(
                        model=self.model_name,
                        config=self.gen_config,
                        history=formatted_history,
                    )
                    response = chat.send_message(tin_nhan)
                    prompt_text = tin_nhan
                else:
                    prompt = f"{self.system_instruction}\n\nNgười dùng hỏi: {tin_nhan}\n\nTrả lời:"
                    response = self.client.models.generate_content(
                        model=self.model_name,
                        contents=types.Part(text=prompt),
                        config=self.gen_config,
                    )
                    prompt_text = prompt

                answer = response.text or ""
                payload = {
                    "text": answer,
                    "usage": self._build_usage(response, prompt_text=prompt_text, answer_text=answer, history=lich_su),
                }
                return payload if return_metadata else answer
            except Exception as error:
                error_str = str(error)
                if ("503" in error_str or "overloaded" in error_str.lower()) and retry < 2:
                    time.sleep((retry + 1) * 3)
                    continue
                answer = f"Lỗi kết nối AI: {error_str}"
                payload = {"text": answer, "usage": self._build_usage(None, prompt_text=tin_nhan, answer_text=answer, history=lich_su)}
                return payload if return_metadata else answer

    def tro_chuyen_co_ngu_canh(
        self,
        tin_nhan: str,
        *,
        lich_su: List[Dict] | None = None,
        grounding_context: str | None = None,
        response_directive: str | None = None,
        return_metadata: bool = False,
    ) -> str | dict[str, Any]:
        if not self.is_available:
            answer = self._reasoning_unavailable_message()
            payload = {"text": answer, "usage": self._build_usage(None, prompt_text="", answer_text=answer, history=lich_su)}
            return payload if return_metadata else answer

        context_block = ""
        if grounding_context:
            context_block = (
                "NGUỒN TRI THỨC NỘI BỘ ƯU TIÊN CAO:\n"
                f"{grounding_context}\n\n"
                "Chỉ dùng nguồn này khi phù hợp. Nếu chưa đủ chắc chắn thì nói rõ cần thêm thông tin.\n\n"
            )

        directive_block = ""
        if response_directive:
            directive_block = f"CHỈ DẪN TRẢ LỜI:\n{response_directive.strip()}\n\n"

        if lich_su:
            augmented_history: list[dict[str, Any]] = []
            preamble = f"{directive_block}{context_block}".strip()
            if preamble:
                augmented_history.append({"role": "user", "parts": [{"text": preamble}]})
                augmented_history.append(
                    {
                        "role": "model",
                        "parts": [{"text": "Đã hiểu. Tôi sẽ bám ngữ cảnh nội bộ liên quan và trả lời đúng trọng tâm."}],
                    }
                )
            augmented_history.extend(lich_su)
            return self.tro_chuyen(
                tin_nhan,
                augmented_history,
                return_metadata=return_metadata,
            )

        prompt = (
            f"{self.system_instruction}\n\n"
            f"{directive_block}"
            f"{context_block}"
            f"Người dùng hỏi: {tin_nhan}\n\n"
            "Trả lời đúng trọng tâm, không suy diễn quá mức:"
        )
        return self.tro_chuyen(prompt, return_metadata=return_metadata)

    def phan_tich_anh_va_benh(
        self,
        ket_qua_yolo: DiseaseResult,
        *,
        return_metadata: bool = False,
    ) -> str | dict[str, Any]:
        if not self.is_available:
            answer = (
                f"**CHẨN ĐOÁN: {ket_qua_yolo.name}**\n\n"
                f"**Độ tin cậy:** {ket_qua_yolo.confidence * 100:.2f}%\n\n"
                f"**Mô tả:**\n{ket_qua_yolo.description or 'Chưa có mô tả chuẩn.'}\n\n"
                f"**Phác đồ điều trị:**\n{ket_qua_yolo.treatment}"
            )
            payload = {"text": answer, "usage": self._build_usage(None, prompt_text="", answer_text=answer)}
            return payload if return_metadata else answer

        prompt = f"""
{self.system_instruction}

THÔNG TIN TỪ MÁY QUÉT (YOLO):
- Bệnh: {ket_qua_yolo.name} (Độ tin cậy: {ket_qua_yolo.confidence * 100:.1f}%)

YÊU CẦU:
Đưa ra phác đồ điều trị chuyên nghiệp. NGẮN GỌN, SÚC TÍCH.

TRẢ LỜI THEO MẪU SAU (Markdown):

**CHẨN ĐOÁN: {ket_qua_yolo.name}**

**1. Thuốc Đặc Trị**
* [Hoạt chất 1] (VD: Tên thương mại A, B...)
* [Hoạt chất 2]

**2. Cách Xử Lý**
* **Pha chế**: [Tỷ lệ/Liều lượng]
* **Phun**: [Cách phun hiệu quả]
* **Canh tác**: [Cắt tỉa/Vệ sinh...]

**3. Lưu Ý**
* [Lưu ý quan trọng nhất khi dùng thuốc]
"""
        for retry in range(3):
            try:
                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=types.Part(text=prompt),
                    config=self.gen_config,
                )
                answer = response.text or ""
                payload = {"text": answer, "usage": self._build_usage(response, prompt_text=prompt, answer_text=answer)}
                return payload if return_metadata else answer
            except Exception as error:
                error_str = str(error)
                if ("503" in error_str or "overloaded" in error_str.lower()) and retry < 2:
                    time.sleep((retry + 1) * 3)
                    continue
                answer = f"Lỗi phân tích: {error_str}"
                payload = {"text": answer, "usage": self._build_usage(None, prompt_text=prompt, answer_text=answer)}
                return payload if return_metadata else answer

    def lay_thong_tin_chuan(self, label: str, display_name: str = None) -> Dict[str, str] | None:
        if not self.is_available:
            return None
        try:
            name_to_use = display_name if display_name else label_to_display_name(label)
            prompt = f"""
BẠN LÀ CHUYÊN GIA NÔNG NGHIỆP VIỆT NAM.
Hãy viết thông tin chuyên sâu cho bệnh cây trồng sau: "{name_to_use}"
Yêu cầu trả về chính xác 2 mục:
1. Mô tả: Triệu chứng, nguyên nhân (ngắn gọn trong 3 câu). Đảm bảo dùng tiếng Việt có dấu chuẩn.
2. Điều trị: Tên thuốc cụ thể, liều lượng, cách xử lý (3-4 gạch đầu dòng).

KHÔNG LỜI NHƯ NÔNG DẪN, KHÔNG DÙNG ICON, KHÔNG FORMAT DƯ THỪA.
"""
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=types.Part(text=prompt),
                config=self.gen_config,
            )
            text = response.text or ""
            parts = text.split("2.")
            description = parts[0].replace("1.", "").strip()
            treatment = parts[1].strip() if len(parts) > 1 else "Đang cập nhật..."
            return {
                "name": name_to_use,
                "description": description,
                "treatment": treatment,
            }
        except Exception:
            return None


chuyen_gia = ChatbotChuyenGia()
