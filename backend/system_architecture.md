
# 🛠️ System Architecture & Workflow

Tài liệu này giải thích cách thức người dùng tương tác, server xử lý dữ liệu và cơ chế tự động hóa của hệ thống Leaf-CheckAI.

---

## 1. Cơ chế Tương tác (User & Ingestion)

Khi người dùng đóng góp dữ liệu qua ứng dụng, hệ thống thực hiện các bước sau:

```mermaid
sequenceDiagram
    participant User as Người dùng (App)
    participant API as Backend (API)
    participant Utils as Data Utils
    participant Disk as File System
    participant JSON as disease_mapping.json

    User->>API: Gửi Ảnh + Tên Cây + Tên Bệnh
    API->>Utils: save_community_image()
    Utils->>Utils: Chuẩn hóa tên (Ví dụ: "Cà Chua" -> "ca_chua")
    Utils->>Disk: Tạo folder class nếu chưa có (train/ca_chua__dom_la)
    Utils->>Disk: Lưu ảnh với tên UUID duy nhất
    Utils->>JSON: Cập nhật mapping (Thêm class mới nếu chưa có)
    API-->>User: Phản hồi thành công
```

### Điểm quan trọng:
- **Tên folder tự động:** Mọi folder đều được chuyển về chữ thường, bỏ dấu và thay khoảng trắng bằng `_` để đảm bảo hệ thống Linux hoạt động ổn định.
- **Mapping tự động:** Khi có bệnh mới, hệ thống tự động thêm vào file JSON để backend có thể hiển thị tên tiếng Việt ngay lập tức.

---

## 2. Cơ chế Đồng bộ & Training (Server Logic)

Đây là "Trái tim" của hệ thống, nằm trong `training_service.py`. Nó đảm bảo dữ liệu luôn ở trạng thái tốt nhất để train.

```mermaid
graph TD
    Start((Bắt đầu Training)) --> Sync[Đồng bộ Mapping & Folder]
    
    subgraph "Chuẩn bị Dữ liệu"
    Sync --> FolderCheck{Folder đã có trong Mapping?}
    FolderCheck -- No --> NewMap[Thêm vào Mapping]
    FolderCheck -- Yes --> Split[Chia Train/Val 80/20]
    Split --> Prune[Xóa các folder rỗng - Tránh lỗi YOLO]
    end
    
    subgraph "Training AI"
    Prune --> BaseModel{Tìm Model nền}
    BaseModel -- Có model sẵn --> Continue[Train nối tiếp từ yolo_leaf_model.pt]
    BaseModel -- Chưa có --> Fresh[Train mới từ yolov8m-cls.pt]
    Continue --> Train[YOLO Training]
    Fresh --> Train
    end
    
    Train --> Update[Cập nhật yolo_leaf_model.pt]
    Update --> Reload[Backend tự động tải lại Model mới]
    Reload --> End((Hoàn tất))
```

### Các tính năng thông minh:
1.  **Mapping làm gốc (Root Source):** Nếu bạn thêm một bệnh vào file JSON nhưng chưa có ảnh, hệ thống vẫn chuẩn bị sẵn folder để chờ đón dữ liệu.
2.  **Tự động chia tập kiểm thử (Val Split):** Bạn không cần lo lắng về việc chia ảnh, hệ thống sẽ tự động bốc 20% ảnh từ mỗi folder sang tập Validation để đánh giá độ chính xác.
3.  **Tự dọn dẹp (Auto-Pruning):** Để tránh lỗi YOLO khi một class không có ảnh, hệ thống sẽ tự ẩn các folder rỗng trong quá trình train.
4.  **Training nối tiếp (Incremental Learning):** Model mới sẽ học tiếp từ kiến thức của model cũ, giúp nó ngày càng thông minh hơn mà không cần tốn nhiều tài nguyên train lại từ đầu.

---

## 3. Cấu trúc Thư mục Dữ liệu

```text
backend/
├── app/core/disease_mapping.json  <-- File "Gốc" quản lý tên bệnh
├── data_community/
│   └── images/
│       ├── train/                 <-- Folder chứa ảnh để học
│       │   ├── ca_chua__khoe_manh/
│       │   └── ca_phe__gi_sat/
│       └── val/                   <-- Folder chứa ảnh để kiểm tra
└── model_weights/
    └── yolo_leaf_model.pt         <-- Model AI cuối cùng đang chạy
```

---

## 4. Cách vận hành thủ công

Mặc dù hệ thống đã có bộ lập lịch tự động hàng ngày, bạn có thể kích hoạt bằng tay bất cứ lúc nào:
1.  **Thêm data:** Copy ảnh vào `data_community/images/train/[tên_bệnh]`.
2.  **Chạy lệnh:** `cd backend && python3 train.py`.
3.  **Kết quả:** Model sẽ tự cập nhật sau khi lệnh kết thúc.
