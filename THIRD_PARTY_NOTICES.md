# Ghi công và nguồn kế thừa

- Engine: HKUDS/LightRAG, commit trong config/provenance/UPSTREAM_PIN.json. SDK và LICENSE gốc nằm nguyên trong private/runtime sau bootstrap. Không coi truy xuất/lưu trữ engine là phần tự phát triển.
- Dữ liệu: jakeveo05/chinese-traditional-knowledge trên Hugging Face, revision và SHA trong DATA_PIN.json. Chọn 4 giáo trình. Dataset card khai báo CC-BY-4.0; quyền riêng của sách chưa được kiểm chứng độc lập nên private/ bị loại khỏi Git mặc định.
- Model: Google Gemma 3 12B, giữ điều khoản model; embedding intfloat/multilingual-e5-small theo pin. Gradio và thư viện khác giữ giấy phép của nhà phát hành.
- Phần tích hợp: UI chat, adapter vận hành/kiểm nguồn, đóng gói và công cụ đánh giá trong repo. Không có lựa chọn giấy phép mới áp đặt lên sách, model hoặc SDK. Người sở hữu phần code riêng có thể chọn giấy phép repo trước khi công khai.
