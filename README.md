# Leaf-Check AI - Tài Liệu Dự Án

## 1. Tổng Quan

### 1.1 Giới Thiệu
**Leaf-Check AI** là hệ thống chẩn đoán bệnh hại trên lá cây trồng thông minh, sử dụng kết hợp:
- **Computer Vision (YOLOv8)**: Nhận diện bệnh qua ảnh chụp lá cây
- **Generative AI (Google Gemini)**: Tư vấn phác đồ điều trị chuyên nghiệp
- **Auto-training**: Tự động huấn luyện mô hình từ dữ liệu cộng đồng

### 1.2 Kiến Trúc Hệ Thống

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         LEAF-CHECK AI ARCHITECTURE                      │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌──────────────┐      HTTP/REST      ┌──────────────┐                 │
│  │   FRONTEND   │ ◄──────────────────► │   BACKEND    │                 │
│  │  (Flutter)   │    Bearer Token     │  (FastAPI)   │                 │
│  └──────────────┘                     └──────┬───────┘                 │
│       │                                    │                          │
│       │ Mobile/Web App                     │                          │
│       │                                    │                          │
│       │                      ┌─────────────┼─────────────┐             │
│       │                      │             │             │             │
│       │                 ┌────▼────┐   ┌────▼────┐  ┌────▼────┐         │
│       │                 │   AI    │   │ Gemini  │  │  SQLite │         │
│       │                 │ Service │   │ Service │  │   DB    │         │
│       │                 │(YOLOv8) │   │  (API)  │  │         │         │
│       │                 └────┬────┘   └─────────┘  └─────────┘         │
│       │                      │                                         │
│       │                      │  ┌─────────────────────────────────┐    │
│       │                      └──►  Auto-Training Scheduler      │    │
│       │                         │  (Daily @ 00:00)                │    │
│       │                         └─────────────────────────────────┘    │
│       │                                                                │
└───────┴────────────────────────────────────────────────────────────────┘
```

### 1.3 Công Nghệ Sử Dụng

| Layer | Công Nghệ | Mục Đích |
|-------|-----------|----------|
| **Backend** | FastAPI 0.109 | API Framework |
| | SQLAlchemy 2.0 | ORM Database |
| | Ultralytics 8.1 | YOLOv8 Model |
| | Google GenAI 0.2 | Gemini API |
| | APScheduler 3.10 | Auto-training |
| **Frontend** | Flutter 3.38 | Cross-platform UI |
| | Provider | State Management |
| | http/http_parser | API Communication |
| **Database** | SQLite | Local data storage |
| **AI/ML** | YOLOv8 | Image Classification |
| | Google Gemini | LLM for treatment advice |

---

## 2. Backend (BE) - Chi Tiết

### 2.1 Cấu Trúc Thư Mục

```
backend/
├── app/
│   ├── api/
│   │   ├── api.py              # Main API router
│   │   ├── deps.py             # Dependencies (auth, db)
│   │   └── endpoints/
│   │       ├── admin.py        # Admin dashboard APIs
│   │       ├── api_auth.py     # API authentication
│   │       ├── auth.py         # Web auth routes
│   │       ├── chatbot.py      # Chatbot endpoints
│   │       ├── community.py    # Community data upload
│   │       ├── feedback.py     # Feedback system
│   │       ├── predict.py      # Main prediction API
│   │       └── reports.py      # Report management
│   ├── core/
│   │   ├── config.py           # App configuration
│   │   └── disease_mapping.json # Disease name mapping
│   ├── db/
│   │   └── session.py          # Database session
│   ├── models/
│   │   ├── dataset.py          # DatasetContribution model
│   │   ├── report.py           # Report model
│   │   ├── setting.py          # SystemSetting model
│   │   └── user.py             # User model
│   ├── schemas/
│   │   └── response.py         # Pydantic schemas
│   ├── services/
│   │   ├── ai_service.py       # YOLO prediction service
│   │   ├── data_collection.py # Data collection service
│   │   ├── gemini_service.py   # Gemini chatbot service
│   │   └── training_service.py # Auto-training service
│   ├── static/                 # Static files (CSS, JS, uploads)
│   ├── templates/              # Jinja2 HTML templates
│   │   ├── index.html          # Homepage
│   │   ├── layout.html         # Base layout
│   │   ├── report_detail.html  # Report view/PDF
│   │   └── ...
│   ├── utils/
│   │   └── data_utils.py       # Dataset preparation utilities
│   └── main.py                 # FastAPI entry point
├── data_community/             # Community dataset storage
├── model_weights/              # YOLO model files (.pt)
├── requirements.txt            # Python dependencies
└── train_yolo.py             # Training script
```

### 2.2 Cơ Chế Nhận Diện Bệnh (AI Pipeline)

#### 2.2.1 Bộ Phân Loại YOLOv8 (`ai_service.py`)

```python
class BoPhanLoaiBenhLa:
    """
    Bộ phân loại bệnh trên lá cây sử dụng YOLOv8 Classification
    """
    
    # 1. Khởi tạo và tải model
    def __init__(self, duong_dan_model: str = None):
        self.model = None
        self._tai_model()
    
    # 2. Dự đoán từ ảnh bytes
    def du_doan(self, du_lieu_anh: bytes) -> DiseaseResult:
        # - Mở ảnh từ bytes (PIL)
        # - YOLO tự động tiền xử lý
        # - Lấy top-1 prediction
        # - Kiểm tra ngưỡng độ tin cậy (0.75)
        # - Map tên bệnh từ disease_mapping.json
        pass
```

**Luồng xử lý:**

```
Ảnh Upload (bytes)
       ↓
┌─────────────────────┐
│ Image.open(io.Bytes) │  PIL Image
└──────────┬──────────┘
           ↓
┌─────────────────────┐
│   model(anh)         │  YOLO Inference
│   - probs.top1       │  Class index
│   - probs.top1conf   │  Confidence
└──────────┬──────────┘
           ↓
┌─────────────────────┐
│ Kiểm tra > 0.75?    │  Ngưỡng tin cậy
│ - Cao: Trả kết quả   │
│ - Thấp: "Không chắc" │
└──────────┬──────────┘
           ↓
┌─────────────────────┐
│ Mapping tên bệnh    │  disease_mapping.json
│ (English → Việt)    │
└─────────────────────┘
           ↓
    DiseaseResult
```

#### 2.2.2 Ngưỡng Độ Tin Cậy

| Ngưỡng | Xử Lý |
|--------|-------|
| `confidence >= 0.75` | Trả về tên bệnh + phác đồ điều trị |
| `confidence < 0.75` | "Không chắc chắn" - yêu cầu chụp lại |

### 2.3 Chatbot Chuyên Gia (Gemini Service)

#### 2.3.1 Kiến Trúc Prompt Engineering

```python
class ChatbotChuyenGia:
    """
    Chatbot sử dụng Google Gemini với system instruction chuyên biệt
    """
    
    SYSTEM_INSTRUCTION = """
    BẠN LÀ: Kỹ sư Nông nghiệp AI chuyên nghiệp
    
    QUY TẮC BẮT BUỘC:
    1. Phong cách: Chuyên nghiệp, khách quan, không cảm thán
    2. Cấu trúc: Markdown (Bold, Bullet points)
    3. Phạm vi: CHỈ nông nghiệp/cây trồng
       - Từ chối: Anime, Phim, Code, Tán gẫu...
    4. An toàn: "Cần thêm thông tin" nếu không chắc
    5. Độ dài: Ngắn gọn, súc tích
    """
```

#### 2.3.2 Hard Filter Keywords

```python
block_keywords = [
    'anime', 'manga', 'truyện tranh', 'phim', 'movie',
    'tập phim', 'nhân vật hư cấu', 'code', 'lập trình',
    'tán gẫu', 'tâm sự', 'tình yêu'
]
```

#### 2.3.3 Luồng Phân Tích Bệnh

```
YOLO Result (Tên bệnh, Confidence)
              ↓
┌────────────────────────────────┐
│  phan_tich_anh_va_benh()       │
│  - Prompt có cấu trúc          │
│  - Yêu cầu Markdown format     │
└──────────────┬─────────────────┘
               ↓
┌────────────────────────────────┐
│  Gemini API Call               │
│  Model: gemma-3-12b-it       │
│  Temperature: 0.7             │
└──────────────┬─────────────────┘
               ↓
┌────────────────────────────────┐
│  Phác đồ điều trị (Markdown)   │
│  - Thuốc đặc trị               │
│  - Cách xử lý                  │
│  - Lưu ý an toàn               │
└────────────────────────────────┘
```

### 2.4 Hệ Thống Auto-Training

#### 2.4.1 Scheduler (Daily @ 00:00)

```python
# APScheduler - Chạy tự động mỗi ngày
scheduler.add_job(
    training_service.trigger_training, 
    'cron', 
    hour=0, 
    minute=0
)
```

#### 2.4.2 Quy Trình Training

```
1. Kiểm tra dữ liệu mới từ community
            ↓
2. prepare_dataset_for_yolo()
   - Chia train/val (80/20)
   - Tổ chức theo cấu trúc YOLO
            ↓
3. Chạy train_yolo.py
   - epochs: cấu hình
   - batch: cấu hình
   - weights: yolov8n-cls.pt
            ↓
4. Kết thúc → Tự động reload model
   bo_phan_loai.reload_model()
```

#### 2.4.3 API Admin Training

| Endpoint | Method | Mô Tả |
|----------|--------|-------|
| `/admin/train/start` | POST | Bắt đầu training manual |
| `/admin/train/stop` | POST | Dừng training |
| `/admin/train/status` | GET | Trạng thái training |

### 2.5 Database Schema

```sql
-- Bảng Reports (Lịch sử chẩn đoán)
CREATE TABLE reports (
    id INTEGER PRIMARY KEY,
    image_path TEXT NOT NULL,      -- /static/uploads/xxx.jpg
    disease_name TEXT NOT NULL,    -- Tên bệnh tiếng Việt
    confidence FLOAT,              -- 0.0 - 1.0
    treatment_summary TEXT,      -- Phác đồ từ Gemini
    is_incorrect INTEGER DEFAULT 0, -- 0=Đúng, 1=Sai
    correction_label TEXT,         -- Label đúng (nếu sai)
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    user_id INTEGER REFERENCES users(id)
);

-- Bảng Users
CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    hashed_password TEXT NOT NULL,
    is_admin BOOLEAN DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Bảng DatasetContributions
CREATE TABLE dataset_contributions (
    id INTEGER PRIMARY KEY,
    filename TEXT NOT NULL,
    plant_name TEXT NOT NULL,
    disease_name TEXT NOT NULL,
    file_path TEXT NOT NULL,
    status TEXT DEFAULT 'pending', -- pending/approved/rejected
    uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    user_id INTEGER REFERENCES users(id)
);
```

### 2.6 API Endpoints Tổng Hợp

#### 2.6.1 Authentication

| Endpoint | Method | Body/Params | Response |
|----------|--------|-------------|----------|
| `/auth/register` | POST | username, email, password | User info |
| `/auth/login` | POST | username, password | Access token |
| `/auth/me` | GET | Bearer Token | Current user |

#### 2.6.2 Prediction & Reports

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/predict` | POST | Upload ảnh, nhận chẩn đoán |
| `/api/reports_data` | GET | Lịch sử chẩn đoán |
| `/api/report/{id}` | GET | Chi tiết report |
| `/api/feedback/report` | POST | Gửi feedback kết quả sai |

#### 2.6.3 Chatbot

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/chat/message` | POST | Gửi tin nhắn chatbot |
| `/api/chat/analyze-with-yolo` | POST | Phân tích ảnh + chat |

#### 2.6.4 Community

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/community/upload` | POST | Đóng góp dữ liệu |
| `/api/community/list` | GET | Danh sách đóng góp |
| `/api/community/delete` | DELETE | Xóa đóng góp |

#### 2.6.5 Admin

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/admin/dashboard` | GET | Admin dashboard page |
| `/admin/api/dashboard` | GET | Dashboard stats JSON |
| `/admin/api/delete_report/{id}` | DELETE | Xóa report |
| `/admin/api/settings/update` | POST | Cập nhật settings |

---

## 3. Frontend (FE) - Chi Tiết

### 3.1 Cấu Trúc Thư Mục

```
frontend/lib/
├── core/
│   ├── api_client.dart         # HTTP client + API calls
│   ├── api_configuration.dart  # API constants (baseUrl)
│   ├── app_strings.dart        # i18n strings
│   ├── app_theme.dart          # Theme configuration
│   ├── auth_provider.dart      # Authentication state
│   └── globals.dart            # Global navigator key
├── models/
│   ├── dashboard_stats.dart    # Dashboard data model
│   ├── prediction_result.dart # Prediction response model
│   ├── report.dart             # Report model
│   └── training_state.dart     # Training status model
├── screens/
│   ├── admin/
│   │   ├── admin_dashboard.dart
│   │   ├── training_management_screen.dart
│   │   ├── community_data_screen.dart
│   │   ├── settings_screen.dart
│   │   ├── system_logs_screen.dart
│   │   └── report_detail_dialog.dart
│   ├── chatbot_screen.dart
│   ├── contribute_screen.dart
│   ├── history_screen.dart
│   ├── home_screen.dart
│   ├── login_screen.dart
│   └── register_screen.dart
├── utils/
│   └── pdf_generator.dart      # PDF generation utility
└── widgets/
    ├── home/
    │   ├── about_section.dart
│   │   ├── photo_tips_section.dart
│   │   └── welcome_section.dart
│   ├── popup_chat_widget.dart  # Floating chat button
│   └── prediction_dialog.dart
```

### 3.2 State Management (Provider)

```dart
// main.dart - Provider setup
MultiProvider(
  providers: [
    ChangeNotifierProvider(create: (_) => AuthProvider()),
  ],
  child: MaterialApp(...)
)

// AuthProvider - Quản lý authentication
class AuthProvider extends ChangeNotifier {
  bool isAuthenticated = false;
  bool isLoading = true;
  
  Future<void> login(String username, String password) async {...}
  Future<void> logout() async {...}
  Future<void> checkAuthStatus() async {...}
}
```

### 3.3 API Client (Dart)

```dart
class ApiClient {
  // Authentication
  Future<String?> _getToken() async;
  Future<Map<String, String>> _getHeaders() async;
  
  // Core methods
  Future<dynamic> get(String endpoint);
  Future<dynamic> post(String endpoint, Map<String, dynamic> body);
  Future<dynamic> postMultipart(String endpoint, XFile file, {Map<String, String>? fields});
  Future<dynamic> delete(String endpoint);
  
  // Business APIs
  Future<PredictionResponse> predict(XFile image);
  Future<List<Report>> getReports();
  Future<void> contributeData({...});
  Future<String> sendChatMessage(String message, List<Map<String, String>> history);
  Future<TrainingState> getTrainingStatus();
}
```

### 3.4 Luồng Dữ Liệu Chính

#### 3.4.1 Chẩn Đoán Bệnh

```
User chọn ảnh
      ↓
HomeScreen → ImagePicker
      ↓
apiClient.predict(image)
      ↓
POST /api/predict (Multipart)
      ↓
Show PredictionDialog
  - Ảnh bệnh
  - Tên bệnh
  - Độ tin cậy (số %)
  - Phác đồ điều trị
      ↓
Lưu vào Report (auto)
```

#### 3.4.2 Xem Lịch Sử

```
HistoryScreen
      ↓
initState() → apiClient.getReports()
      ↓
GET /api/reports_data
      ↓
ListView.builder
  - Card cho mỗi report
  - Tap → ReportDetailDialog
```

### 3.5 Screens Tổng Hợp

| Screen | Route | Chức Năng |
|--------|-------|-----------|
| `SplashScreen` | `/` | Kiểm tra auth, redirect |
| `LoginScreen` | `/login` | Đăng nhập/Đăng ký |
| `HomeScreen` | `/home` | Chẩn đoán chính |
| `HistoryScreen` | `/history` | Lịch sử chẩn đoán |
| `ChatbotScreen` | `/chatbot` | Chat với AI |
| `ContributeScreen` | `/contribute` | Đóng góp dữ liệu |
| `AdminDashboard` | `/admin` | Dashboard quản trị |

---

## 4. Đồng Bộ BE-FE & Cơ Chế Thông Minh

### 4.1 Authentication Flow

```
┌──────────┐    ┌──────────┐    ┌──────────┐
│  Login   │───►│  POST    │───►│  JWT     │
│  Screen  │    │ /login   │    │  Token   │
└──────────┘    └──────────┘    └────┬─────┘
                                     │
                              ┌──────▼──────┐
                              │ SharedPrefs │
                              │  (Store)    │
                              └──────┬──────┘
                                     │
                        ┌────────────┼────────────┐
                        ↓            ↓            ↓
                   ┌────────┐  ┌────────┐  ┌────────┐
                   │Header  │  │Auto    │  │Token   │
                   │Bearer  │  │Refresh │  │Expiry  │
                   └────────┘  └────────┘  └────────┘
```

### 4.2 Confidence Threshold Sync

| BE (`ai_service.py`) | FE (UI) |
|---------------------|---------|
| `if confidence < 0.75` → "Không chắc chắn" | Hiển thị màu cam cho < 80% |
| `if confidence >= 0.75` → Tên bệnh | Hiển thị màu xanh cho > 80% |

### 4.3 Smart Features

#### 4.3.1 Auto-Learning (Community Feedback)

```
User báo cáo kết quả sai
         ↓
POST /api/feedback/report
  - report_id
  - plant_name (đúng)
  - disease_name (đúng)
         ↓
DB: reports.is_incorrect = 1
    reports.correction_label = "Tên đúng"
         ↓
Tối ưu: Dữ liệu feedback dùng
        để fine-tune model
        trong lần train tiếp theo
```

#### 4.3.2 Smart Chatbot (Context Awareness)

```
Hard Filter ──► Block keywords không liên quan
                     ↓
System Instruction ──► Giới hạn phạm vi nông nghiệp
                     ↓
Markdown Format ──► Trả về cấu trúc rõ ràng
                     ↓
Treatment Summary ──► Ngắn gọn, súc tích, dễ đọc
```

#### 4.3.3 Auto-Training Trigger

| Điều Kiện | Hành Động |
|-----------|-----------|
| Hàng ngày @ 00:00 | Tự động kiểm tra data mới |
| Data mới >= N samples | Trigger training |
| Training hoàn tất | Auto-reload model mới |
| Admin manual trigger | POST /admin/train/start |

---

## 5. Triển Khai & Vận Hành

### 5.1 Môi Trường

```bash
# Backend (.env)
GEMINI_API_KEY=your_api_key_here
DATABASE_URL=sqlite:///./leaf_check.db
SECRET_KEY=your_secret_key
YOLO_MODEL_PATH=model_weights/yolo_leaf_model.pt

# Frontend (api_configuration.dart)
const String baseUrl = 'https://bacsycay.click';
```

### 5.2 Chạy Local

```bash
# Backend
cd backend
source venv/bin/activate
uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
flutter run -d chrome      # Web
flutter run -d android      # Android
flutter run -d linux       # Linux desktop
```

### 5.3 Build Production

```bash
# Backend
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000

# Frontend (Android)
flutter build apk --release

# Frontend (Web)
flutter build web --release
```

---

## 6. API Reference

### 6.1 Predict API

**Endpoint:** `POST /api/predict`

**Headers:**
```
Authorization: Bearer <token>
Content-Type: multipart/form-data
```

**Body:**
```
file: <image_file>
```

**Response:**
```json
{
  "success": true,
  "data": {
    "name": "Cà Phê: Gỉ Sắt",
    "confidence": 0.953,
    "description": "Thông tin bệnh...",
    "treatment": "Phun Abamectin hoặc...",
    "image_url": "/static/uploads/xxx.jpg",
    "report_id": 21
  }
}
```

### 6.2 Chatbot API

**Endpoint:** `POST /api/chat/message`

**Body:**
```json
{
  "tin_nhan": "Cách trị bệnh thán thư trên xoài?",
  "lich_su": [
    {"role": "user", "content": "..."},
    {"role": "model", "content": "..."}
  ]
}
```

**Response:**
```json
{
  "message": "**CHẨN ĐOÁN: Thán thư**\n\n**1. Thuốc Đặc Trị**..."
}
```

---

## 7. Bảo Mật

### 7.1 Authentication
- JWT tokens với thời hạn 7 ngày
- Password hashing bcrypt
- Bearer token trong API calls

### 7.2 CORS
```python
allow_origins=[
    "https://bacsycay.click",
    "http://localhost:5000",
]
```

### 7.3 Input Validation
- File type check (image/*)
- Size limits (implicit)
- SQL Injection protection (SQLAlchemy ORM)

---

## 8. Roadmap & Cải Tiến

### 8.1 Hiện Tại (v1.0)
- ✅ YOLOv8 classification
- ✅ Gemini chatbot
- ✅ Auto-training daily
- ✅ Community data collection
- ✅ Report/Feedback system

### 8.2 Tương Lai
- 🔄 Multi-label detection (1 ảnh nhiều bệnh)
- 🔄 Object detection (bounding boxes)
- 🔄 Offline mode (model on-device)
- 🔄 Push notifications
- 🔄 Multi-language support

---

## 9. Credits

**CLB Tin học TNU** - Phát triển và vận hành

**Liên hệ:** support@bacsycay.click

**Website:** https://bacsycay.click

---

*Generated: February 2026*
