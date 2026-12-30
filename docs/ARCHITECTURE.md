# Kiến trúc trình bày

```mermaid
flowchart TD
 A[Người dùng trên trình duyệt] --> B[Gradio chat UI]
 B --> C[Bridge: vòng lặp async riêng]
 C --> D[Service: kiểm tra nguồn và điều phối]
 D --> E[LightRAG naive: tìm đoạn text bằng E5]
 E --> F[Gemma 3 12B qua Ollama]
 F --> D
 D --> B
 B --> G[Lịch sử và export trong var]
```

| Thư mục | Trách nhiệm |
|---|---|
| src/ragdongy/ui.py | Bố cục chat, sidebar, lưu/chọn hội thoại, xem nguồn từng lượt |
| src/ragdongy/backend.py | Adapter LG06: kiểm pin, khởi tạo chỉ mục, gọi SDK, kiểm nguồn trả về |
| src/ragdongy/bridge.py | Giữ mọi thao tác async backend trên cùng một event loop |
| src/ragdongy/__main__.py | CLI, cấu hình local, đăng nhập, khởi chạy UI |
| config | Đường dẫn, cổng, khóa phiên bản và nguồn gốc |
| scripts | Khôi phục runtime, cài phụ thuộc, chuẩn bị model |
| private/runtime | SDK upstream cùng adapter và corpus đã chuẩn bị, không đẩy Git mặc định |
| var | Vector/index, cache, hội thoại, log và export, không đẩy Git |
| tests | Test cấu trúc và các luồng UI bằng fixture |
| evaluation | Chỗ tích hợp bộ đánh giá giai đoạn 9, hiện chưa có kết quả mới |

Bản local tách mã UI và backend thành module; lớp Service/Bridge và prompt/query giữ nguyên ngữ nghĩa của GD08/LG06. SDK nguyên gốc nằm riêng, không đổi tên thành phần tự viết. Khối truy xuất đang dùng text-only, không KG; 9 PDF cũ không tham gia. 4 giáo trình/599 trang/1153 đoạn là số của snapshot đã chốt, không phải số bệnh.

Lịch sử hội thoại phục vụ hiển thị và export. Mỗi câu vẫn truy xuất độc lập, không truyền lịch sử vào model. Trả lời chưa streaming token; UI hiện trạng thái chờ rồi đáp án hoàn chỉnh. Một tài khoản demo dùng chung lịch sử trên cùng server. Không tuyên bố mô hình có năng lực lâm sàng đã kiểm chứng.

`compat/lg06/` chứa source adapter gốc để reviewer Git xem cách transport/model/embedding/chunking hoạt động; runtime được xác minh khi bootstrap. Tách lớp tương thích giúp giữ hành vi trong khi tổ chức lại ứng dụng.
