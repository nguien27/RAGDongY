# Đưa code RAGDongY GĐ09 FIX1 lên GitHub

Giải nén `RAGDongY_GD09_FIX1_GITHUB_RELEASE.zip`. Mở terminal **tại thư mục `RAGDongY/` bên trong** rồi chạy:

```bash
git init
git add .
git status --short
git diff --cached --stat
git commit -m "RAGDongY GD09 FIX1 - Gradio UI and hybrid retrieval"
git branch -M main
git remote add origin https://github.com/TEN_TAI_KHOAN/TEN_REPO.git
git push -u origin main
```

Thay URL repo bằng địa chỉ GitHub của bạn (không chạy lệnh remote với URL ví dụ). GitHub có thể yêu cầu xác thực qua trình duyệt hoặc token. **ZIP mã nguồn không chứa thư mục private hay model/data**; file `.gitignore` vẫn chặn những file phát sinh khi chạy local. Không dùng `git add -f` để ép đưa model, sách, kết quả riêng, password hay log vào Git.

Kiểm tra toàn bộ tệp đóng gói bằng `python scripts/check_release.py`. Pin SHA nguồn FIX1 được kiểm bằng unit test. Không đưa gold câu hỏi đánh giá hoặc đáp án gốc vào mã runtime. Gói này **không có giấy phép cấp lại cho nguồn sách, mô hình hoặc upstream LightRAG**; nếu muốn chọn license cho code do nhóm tự viết, cần xác định quyền sở hữu phần code đó trước.
