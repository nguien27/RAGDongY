# GĐ09 FIX1: tổng hợp đánh giá có thể công khai

Dữ liệu gốc ở `RAGDONGY_GD09_FIX1_RESULT(2).zip` được giữ ngoài repo. Mã đo ở `evaluation/gd09_fix1/` là mã từ package FIX1, nhưng chạy lại bộ 50 cần Input và các file gold/questions riêng. Repository không phân phối câu hỏi, đáp án tham chiếu hoặc trang sách.

- `results/GD09_FIX1_TECHNICAL.json`: kỹ thuật từ `SUMMARY.json` + `METRICS.json` gốc; 50 case đã ghi, 3 lỗi, 0 câu chấm nội dung trong JSON gốc; `complete=false`.
- `results/GD09_FIX1_40_PROVISIONAL.json`: sau khi bỏ 10 câu nhóm `compare` trên 50 câu gốc, còn 40, trong đó có 31 câu tạm PASS/9 tạm FAIL, tỷ lệ 77,5%. Đây là bảng chấm **sơ bộ của trợ lý trong giai đoạn phát triển** dựa trên output FIX1, chưa có độc lập chuyên gia.
- Không chuyển `31/40` sang trường `pass_count_on_reviewed` của đánh giá gốc. Không dùng Hit@5/Hit@10 để thay thế độ đúng nội dung.
- Không coi 40 câu là kiểm thử mới độc lập; thay đổi mẫu số sau khi xem kết quả có thể làm tỷ lệ cao hơn mà model không thay đổi.

Các báo cáo/slide nên mô tả rõ phạm vi dữ liệu và cách chấm ở trên.
