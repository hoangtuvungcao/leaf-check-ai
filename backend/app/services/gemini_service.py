from google import genai
from google.genai import types
from typing import List, Dict, Optional
from app.core.config import cai_dat
from app.schemas.response import DiseaseResult
import time

class ChatbotChuyenGia:
    def __init__(self):
        self.client = genai.Client(api_key=cai_dat.GEMINI_API_KEY)
        self.model_name = cai_dat.GEMINI_MODEL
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
1. **Phong cách**: Chuyên nghiệp, khách quan, đi thẳng vào vấn đề. KHÔNG dùng từ ngữ cảm thán (Wow, Ôi, Hmm...), KHÔNG chào hỏi rườm rà.
2. **Cấu trúc trả lời**: Luôn sử dụng Markdown để trình bày rõ ràng (Bold, Bullet points).
3. **Phạm vi (BẮT BUỘC)**: CHỈ trả lời các vấn đề liên quan đến Nông nghiệp/Cây trồng.
    - Nếu người dùng hỏi vấn đề khác (Anime, Phim ảnh, Code, Tán gẫu...) -> TỪ CHỐI THẲNG THẲN: "Xin lỗi, tôi là trợ lý nông nghiệp chuyên biệt. Vui lòng chỉ hỏi về cây trồng."
    - KHÔNG được phép "nhập vai" hay "tám chuyện" ngoài lề.
4. **An toàn**: Nếu không chắc chắn về bệnh, hãy nói rõ là "Cần thêm thông tin".
5. **Độ dài**: Trả lời ngắn gọn, súc tích, tập trung vào giải pháp.
"""
    
    def tro_chuyen(self, tin_nhan: str, lich_su: List[Dict] = None) -> str:
        #block_keywords = ['anime', 'manga', 'truyện tranh', 'phim', 'movie', 'tập phim', 'nhân vật hư cấu', 'code', 'lập trình', 'tán gẫu', 'tâm sự', 'tình yêu']
        block_keywords = [
            # --- GIẢI TRÍ, VĂN HÓA & NGHỆ THUẬT ---
            'anime', 'manga', 'truyện tranh', 'phim', 'movie', 'tập phim', 'nhân vật hư cấu', 
            'showbiz', 'nghệ sĩ', 'ca sĩ', 'diễn viên', 'idol', 'kpop', 'vpop', 'drama', 
            'scandal', 'rạp chiếu phim', 'netflix', 'youtube', 'tiktok', 'livestream', 
            'bài hát', 'nhạc trẻ', 'remix', 'game', 'trò chơi', 'gaming', 'esport', 
            'liên quân', 'pubg', 'fifa', 'nạp thẻ', 'bóng đá', 'thể thao', 'ngoại hạng anh',

            # --- CÔNG NGHỆ, LẬP TRÌNH & IT (NON-AGRI) ---
            'code', 'lập trình', 'viết mã', 'debug', 'thuật toán', 'python', 'java', 
            'javascript', 'html', 'css', 'sql', 'database', 'server', 'hosting', 
            'hack', 'crack', 'phần mềm', 'windows', 'linux', 'macos', 'ios', 'android', 
            'iphone', 'samsung', 'pc', 'laptop', 'vps', 'api', 'website', 'app',

            # --- TÌNH CẢM, XÃ GIAO & TÂM LÝ ---
            'tán gẫu', 'tâm sự', 'tình yêu', 'hẹn hò', 'crush', 'người yêu', 'bạn trai', 
            'bạn gái', 'thả thính', 'kết bạn', 'làm quen', 'buồn quá', 'thất tình', 
            'cô đơn', 'trầm cảm', 'tư vấn tình cảm', 'ly hôn', 'ngoại tình',

            # --- TÀI CHÍNH, ĐẦU TƯ RỦI RO & TỆ NẠN ---
            'bitcoin', 'crypto', 'tiền ảo', 'blockchain', 'forex', 'chứng khoán', 
            'sàn giao dịch', 'đầu tư tài chính', 'xổ số', 'lô đề', 'cá độ', 'đánh bạc', 
            'casino', 'kèo nhà cái', 'vietlott', 'vỡ nợ', 'vay tiền', 'tín dụng đen',

            # --- TÂM LINH, TÔN GIÁO & MÊ TÍN ---
            'tử vi', 'bói toán', 'cung hoàng đạo', 'tarot', 'phong thủy', 'tâm linh', 
            'ma quỷ', 'âm dương', 'thờ cúng', 'tôn giáo', 'đi chùa', 'đi nhà thờ', 
            'cầu nguyện', 'kiếp trước', 'hồn ma',

            # --- CHÍNH TRỊ, LUẬT PHÁP & XÃ HỘI ---
            'chính trị', 'đảng phái', 'bầu cử', 'biểu tình', 'phản động', 'quân sự', 
            'chiến tranh', 'vũ khí', 'súng đạn', 'bom mìn', 'luật hình sự', 'luật dân sự',
            'biên giới', 'biển đảo', 'tranh chấp',

            # --- Y TẾ & SỨC KHỎE NGƯỜI ---
            'khám bệnh', 'bệnh viện', 'bác sĩ', 'thuốc tây', 'kháng sinh', 'ung thư', 
            'tiểu đường', 'huyết áp', 'giảm cân', 'làm đẹp', 'thẩm mỹ viện', 'spa', 
            'triệt lông', 'phụ khoa', 'nam khoa', 'vô sinh',

            # --- GIÁO DỤC PHỔ THÔNG (TRÁNH LÀM BÀI HỘ) ---
            'giải toán', 'văn mẫu', 'bài tập về nhà', 'tiếng anh lớp', 'ngữ pháp', 
            'hóa học', 'vật lý', 'lịch sử', 'địa lý lớp', 'thi đại học', 'điểm chuẩn',

            # --- NỘI DUNG NGƯỜI LỚN & BẠO LỰC ---
            'khiêu dâm', 'sex', '18+', 'làm tình', 'phim người lớn', 'clip nóng', 
            'đánh nhau', 'giết người', 'tự tử', 'máu me', 'chửi thề', 'văng tục'
        ]
        if any(kw in tin_nhan.lower() for kw in block_keywords):
            return "Xin lỗi, tôi là chuyên gia nông nghiệp. Tôi không hỗ trợ giải đáp về Anime, Phim ảnh hay các chủ đề giải trí khác. Vui lòng chỉ hỏi về cây trồng."
        
        for retry in range(3):
            try:
                if lich_su:
                    # Chuyển đổi lịch sử từ dict sang types.Content
                    formatted_history = []
                    for entry in lich_su:
                        parts = []
                        for p in entry.get('parts', []):
                            if isinstance(p, dict):
                                parts.append(types.Part(text=p.get('text', '')))
                            elif isinstance(p, str):
                                parts.append(types.Part(text=p))
                        
                        formatted_history.append(types.Content(
                            role=entry.get('role', 'user'),
                            parts=parts
                        ))
                    
                    chat = self.client.chats.create(
                        model=self.model_name,
                        config=self.gen_config,
                        history=formatted_history
                    )
                    response = chat.send_message(tin_nhan)
                else:
                    prompt = f"{self.system_instruction}\n\nNgười dùng hỏi: {tin_nhan}\n\nTrả lời:"
                    response = self.client.models.generate_content(
                        model=self.model_name,
                        contents=types.Part(text=prompt),
                        config=self.gen_config
                    )
                return response.text
            except Exception as e:
                error_str = str(e)
                if ("503" in error_str or "overloaded" in error_str.lower()) and retry < 2:
                    wait_time = (retry + 1) * 3
                    time.sleep(wait_time)
                    continue
                return f"Lỗi kết nối AI: {error_str}"
    
    def phan_tich_anh_va_benh(self, ket_qua_yolo: DiseaseResult) -> str:
        prompt = f"""
{self.system_instruction}

THÔNG TIN TỪ MÁY QUÉT (YOLO):
- Bệnh: {ket_qua_yolo.name} (Độ tin cậy: {ket_qua_yolo.confidence * 100:.1f}%)

YÊU CẦU:
Đưa ra phác đồ điều trị chuyên nghiệp. NGẮN GỌN, SÚC TÍCH.

TRẢ LỜI THEO MẪU SAU (Markdown):

**CHẨN ĐOÁN: {ket_qua_yolo.name}**

**1. Thuốc Đặc Trị** 
*   [Hoạt chất 1] (VD: Tên thương mại A, B...)
*   [Hoạt chất 2]
*(Chọn 1 trong các loại trên)*

**2. Cách Xử Lý** 
*   **Pha chế**: [Tỷ lệ/Liều lượng]
*   **Phun**: [Cách phun hiệu quả]
*   **Canh tác**: [Cắt tỉa/Vệ sinh...]

**3. Lưu Ý**
*   [Lưu ý quan trọng nhất khi dùng thuốc]
"""
        for retry in range(3):
            try:
                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=types.Part(text=prompt),
                    config=self.gen_config
                )
                return response.text
            except Exception as e:
                error_str = str(e)
                if ("503" in error_str or "overloaded" in error_str.lower()) and retry < 2:
                    wait_time = (retry + 1) * 3
                    time.sleep(wait_time)
                    continue
                return f"Lỗi phân tích: {error_str}"
    
    def lay_thong_tin_chuan(self, label: str, display_name: str = None) -> Dict[str, str]:
        try:
            name_to_use = display_name if display_name else label.replace("__", ": ").replace("_", " ").title()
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
                config=self.gen_config
            )
            text = response.text
            parts = text.split("2.")
            description = parts[0].replace("1.", "").strip()
            treatment = parts[1].strip() if len(parts) > 1 else "Đang cập nhật..."
            return {
                "name": name_to_use,
                "description": description,
                "treatment": treatment
            }
        except Exception:
            return None

chuyen_gia = ChatbotChuyenGia()
