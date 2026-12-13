# Bộ tài liệu thiết kế

Chép thư mục `docs` vào thư mục gốc project `food-ordering` (merge, không thay thế `docs/api` hiện có). Không có mã nguồn nghiệp vụ hay secret trong gói này.

- `docs/architecture/Software-Architecture-Document.md`: tài liệu thiết kế đầy đủ, có liên kết 18 sơ đồ.
- `docs/diagrams`: 18 SVG, 18 PNG và 18 nguồn DOT/JSON tương ứng. SVG phóng to không vỡ; PNG tương thích khi chèn vào Word.
- DOT có thể render bằng Graphviz; JSON sequence lưu participant và thông điệp theo thứ tự.

Kiểm tra `git status --short`, sau đó `git add docs/architecture docs/diagrams`, `git commit -m "docs: add architecture and design diagrams"` và `git push` sau khi xem nội dung.
