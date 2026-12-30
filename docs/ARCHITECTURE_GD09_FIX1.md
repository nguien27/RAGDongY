# Kiến trúc chạy giao diện GD09 FIX1

1. `src/ragdongy/__main__.py`: kiểm đủ runtime và nhập chính xác service FIX1 từ `fix1_backend/`, kiểm SHA-256 rồi khởi tạo Gradio.
2. `src/ragdongy/ui.py`: frontend dark mode, sidebar hội thoại, nguồn đã dùng, export JSON/ZIP, xem và hỏi lại lượt cũ. Lịch sử chỉ lưu/hiển thị; từng câu hỏi xử lý độc lập.
3. `src/ragdongy/bridge.py`: một event loop cho backend async, dùng từ callback Gradio đồng bộ.
4. `fix1_backend/frozen_backend.py`: từ GD09 FIX1, giữ kiểm manifest corpus/Gemma/E5, mở/khởi tạo storage index LightRAG text-only, graph rỗng.
5. `fix1_backend/retrieval.py`: fusion E5 vector và BM25 theo trang, mở rộng từ đồng nghĩa/trang chương, nhận dạng câu hỏi thiếu điều kiện để trả lời giới hạn.
6. `fix1_backend/improved_backend.py`: giới hạn tối đa 9 trang nguồn, tạo claims dạng JSON có quote nguyên văn, xác minh quote và ID nguồn, kiểm chứng claims bằng một lượt mô hình khác, dựng citations bằng code, không tạo KG.
7. `private/RAGDONGY_LG06_TEXT_INPUT.zip`: nguồn bộ công cụ 4 giáo trình 599 trang (mã hóa trong payload), không thuộc kho công khai.
8. `private/gd09_fix1_evidence/`: kết quả 50 câu nhận từ ZIP GĐ09, chỉ để đối chiếu; không được nạp vào RAG, prompt hoặc model.

Các mô-đun lõi FIX1 được giữ nguyên hash từ EVAL_STATE.json; thay đổi phiên giao diện chỉ ở entry point/Gradio/đóng gói. Vì người dùng chạy notebook hoặc local độc lập, inference mới không bảo đảm tái hiện hoàn toàn 50 đáp án cũ.
