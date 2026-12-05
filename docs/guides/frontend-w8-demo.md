# W8 — Demo giao diện tìm kiếm, filter và feedback (#180)

Người phụ trách: Nguyễn Văn Duy. Bằng chứng lượt chạy: [issue180-ui-demo.json](../evidence/issue180-ui-demo.json).

## Chuẩn bị

1. Backend ở chế độ thật: `APP_TEXT_SEARCH_SOURCE=service`, `APP_IMAGE_SEARCH_SOURCE=service`,
   `APP_FEEDBACK_SOURCE=database`, `APP_MOCK_API_ENABLED=false`, kèm PostgreSQL đã migrate và
   index/manifest CLIP đúng snapshot. Cách chuẩn bị: [backend/README](../../backend/README.md),
   [bàn giao retrieval W8](issue161-w8-retrieval-handoff.md).
2. Frontend, từ `frontend/`: `npm ci`, rồi `npm run dev:api` với `VITE_API_BASE_URL` trỏ tới backend.
3. Chuẩn bị sẵn một ảnh JPEG/PNG (tối đa 5 MiB, mỗi chiều 4096 px) có một vật thể rõ, ví dụ ghế.

Không có backend thật thì chạy `npm run dev` (mock) và phải nói rõ đó là dữ liệu minh họa.

## Kịch bản (khoảng 4 phút)

| Bước | Thao tác | Điểm cần chỉ ra |
|---|---|---|
| 1 | Gõ `wooden chair`, Enter | Thứ hạng, `Cosine CLIP`; mở **Vì sao có kết quả?** để thấy nguồn truy xuất. Điểm không phải phần trăm chính xác |
| 2 | **Bộ lọc**: Định dạng `glb`, License `by`, Số mặt tối đa `50000`, **Áp dụng bộ lọc** | Các điều kiện kết hợp AND; danh mục phải khớp chính xác kể cả hoa/thường |
| 3 | Bấm **Phù hợp** ở một thẻ, **Không phù hợp** ở thẻ khác | Chỉ báo đã lưu khi API trả receipt |
| 4 | **Xem chi tiết**, rồi **Quay lại danh sách** | Metadata, license, nguồn; truy vấn và kết quả được giữ |
| 5 | **Tìm bằng ảnh**: chọn, kéo thả hoặc Ctrl+V ảnh, bấm **Tìm bằng ảnh** | Ảnh → ảnh xem trước |
| 6 | Mở **Bộ lọc ảnh**, Định dạng `glb`, tìm lại; gửi feedback | Cùng quy tắc filter và feedback |
| 7 | Đổi chế độ tối; thu hẹp cửa sổ | Giao diện tối và màn hình hẹp |

## Kết quả lượt chạy 05/12/2026

Playwright điều khiển giao diện trên Chrome, desktop 1280×900 và mobile 390×844, không chặn hay giả lập HTTP.
Ở cả hai: tìm text và ảnh trả 200 (12/200 kết quả trang đầu), kết quả lọc thỏa điều kiện trong trang nhận được,
4 feedback trả 201 `storage=postgresql`, không có lỗi JavaScript. Audit bằng kết nối PostgreSQL mới (read only):
8/8 feedback khớp event, asset, relevance và asset nằm trong kết quả của event.

## Giới hạn

- Index và database do một phiên làm việc khác trên cùng máy chuẩn bị; đây không phải dựng từ checkout sạch,
  không thay nghiệm thu release candidate (#169) hoặc kiểm `main` (#170).
- Đây là smoke giao diện, không đánh giá chất lượng retrieval.
- Trang job chỉ được xem ở màn nhập khóa; danh sách job/reindex được kiểm bằng Playwright fixture.
- `tests/stack/search.spec.ts` được thêm một bước mở bộ lọc ảnh nhưng chưa chạy lại trên stack của nó.
