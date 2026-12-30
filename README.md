# RAGDongY — GĐ09 FIX1 | Mã nguồn nộp môn học

Hệ thống hỏi đáp tài liệu Đông y tiếng Việt dùng **Gradio (giao diện phong cách ChatGPT)**, **multilingual-E5-small**, **BM25 / xếp hạng trang nguồn**, **LightRAG text index**, và **Gemma 3 12B qua Ollama**. Đóng gói từ bản GĐ09 FIX1 đã được người thực hiện chạy thử giao diện trên Kaggle; không bao gồm model weights, văn bản sách và dữ liệu phiên sử dụng.

## Tính năng

- Giao diện tối, sidebar lịch sử hội thoại, hỏi lại, panel nguồn, xuất lịch sử JSON và ZIP nhật ký.
- Truy xuất text-only từ 4 giáo trình (599 trang), fusion vector E5 và BM25 theo **trang nguồn**, tối đa 9 trang ngữ cảnh.
- Sinh nội dung có trích nguyên văn, xác minh trang nguồn, không chẩn đoán/kê đơn cá nhân; không dùng Knowledge Graph.
- Đăng nhập bằng mật khẩu tạo ngẫu nhiên mỗi lần khởi động.
- Nếu UI phát sinh lỗi, ghi ID lỗi vào `var/.../ui_errors/` thay vì im lặng.

## Chạy nhanh trên Kaggle (khuyên dùng)

1. Import `notebooks/RAGDONGY_GD09_FIX1_UI_KAGGLE_V2_DIAGNOSTIC.ipynb` vào Kaggle.
2. Trong **Add Input**, thêm đúng bộ `RAGDONGY_LG06_TEXT_INPUT.zip` của dự án (không nằm trong Git). Bộ Input phải khớp SHA-256 ở `config/runtime.lock.json`.
3. Bật **GPU** và **Internet**, dừng notebook/worker đang giữ GPU rồi **Run All**.
4. Mở URL `gradio.live` mới mà notebook in ra; tài khoản `ragdongy`, mật khẩu ngẫu nhiên in trong **phiên chạy của riêng bạn**. Không công khai đường dẫn/mật khẩu.
5. Giữ Kaggle session hoạt động trong khi dùng. Nếu UI báo lỗi, chạy cell **CHẨN ĐOÁN** để xem traceback; máy chủ Gradio chạy ở tiến trình riêng nên notebook chạy hết cell không phải là web đã dừng.

**Chú ý:** notebook Kaggle chứa bản snapshot source UI/FIX1 đã được pin để chạy độc lập. Repo Git chứa bản mã nguồn tương đương V2. Sau khi chỉnh code repo, notebook nhúng sẵn không tự cập nhật theo thay đổi đó.

## Chạy local (Linux/WSL2 có NVIDIA GPU)

Yêu cầu Python 3.12, CUDA/PyTorch phù hợp và GPU đủ VRAM cho Gemma 3 12B; không khẳng định có thể chạy model này trên máy 8 GB RAM/CPU thông thường. Windows native không hỗ trợ đường khóa `fcntl` trong runtime.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
# Chép RAGDONGY_LG06_TEXT_INPUT.zip hợp lệ vào private/ hoặc dùng --input
python scripts/bootstrap.py
# Cài PyTorch GPU theo https://pytorch.org/get-started/locally/
python scripts/install.py
python scripts/setup_model.py
pip install -e .
python -m ragdongy
```

Khi chạy local, Gradio mặc định ở `http://127.0.0.1:7860`, không tự chia sẻ công khai. Muốn sử dụng tunnel thử nghiệm: `python -m ragdongy --share` (vẫn có mật khẩu).

Đối với bản chạy mới, phải có **đúng Input byte hash** và quyền tải/cài đặt các thư viện, model được pin. Kho Git **không phải gói tự chạy offline**.

## Kiểm thử cấu trúc không cần GPU

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
python scripts/check_release.py
```

Các kiểm thử trên là kiểm thử code/UI bằng fixture, **không phải bài đo chất lượng y khoa**. Chạy Gemma thực tế cần GPU. Nguồn kiểm thử GĐ09 đầy đủ nằm ở gói kết quả riêng do nhóm lưu giữ.

## Kết quả GĐ09 FIX1 (phân biệt hai thước đo)

- Gói chạy gốc: **50 câu ghi nhận, có 3 lỗi thực thi**, dữ liệu gốc ghi `reviewed=0`, `complete=false`.
- Sau khi **loại 10 câu so sánh thể bệnh**, bảng chấm **sơ bộ** còn **31/40 PASS (77,5%)**. Con số này là đánh giá phát triển sau khi đã xem đáp án, **chưa phải nghiệm thu hoặc kết quả chuyên gia y khoa**. Không gọi đây là độ chính xác y khoa hoặc một lần chạy thử mới.
- Số liệu kiểm chứng, không chứa câu hỏi/gold/đáp án có tại `evaluation/results/` và tiêu chí được giải thích ở `evaluation/GD09_FIX1_README.md`.

## Cấu trúc thư mục

- `src/ragdongy/`: giao diện Gradio, Bridge, entrypoint và adapter.
- `fix1_backend/`: 3 module lõi GD09_FIX1 **không sửa byte**. Pin SHA-256 trong `config/provenance/GD09_FIX1_CODE_PIN.json`.
- `compat/lg06/`: adapter tương thích runtime văn bản LG06.
- `scripts/`: bootstrap/runtime/model và kiểm tra ZIP Git.
- `config/provenance/`: mã định danh dữ liệu, E5, model và phiên bản LightRAG.
- `evaluation/gd09_fix1/`: mã công cụ đánh giá, cần gold/questions bản private khi muốn chạy lại benchmark 50 câu.
- `evaluation/results/`: số liệu đã chốt phạm vi và trạng thái chấm sơ bộ, **không nhập vào RAG**.
- `notebooks/`: notebook Kaggle chạy web V2 và chẩn đoán.
- `tests/`: unittest với mock và fixture tổng hợp.

## Quyền và ghi công

Mã nguồn dựa trên framework mã nguồn mở và model bên thứ ba. Xem `THIRD_PARTY_NOTICES.md`. Dataset trên Hugging Face có phần đánh dấu giấy phép nhưng quyền từng giáo trình riêng lẻ chưa được kiểm định độc lập; vì vậy dữ liệu sách, gold, model và bản kết quả nguyên văn **không đưa vào kho Git công khai**. Không khẳng định đây là hệ thống tư vấn/chẩn đoán y khoa.

Để upload Git: xem `docs/GIT.md`.
