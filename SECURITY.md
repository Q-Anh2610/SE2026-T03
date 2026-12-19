# Chính sách bảo mật

## Phiên bản được hỗ trợ

Đây là đồ án học tập. Chỉ nhánh `main` và bản phát hành mới nhất
([v1.0.0](https://github.com/Q-Anh2610/SE2026-T03/releases/tag/v1.0.0)) được xem xét lỗ hổng.

## Báo cáo lỗ hổng

**Không đăng chi tiết lỗ hổng công khai** (Issue, PR, Discussion).

1. Mở một [Issue](https://github.com/Q-Anh2610/SE2026-T03/issues/new) với tiêu đề
   `security: cần liên hệ riêng` và **không ghi chi tiết kỹ thuật, khóa hay dữ liệu thật**.
2. Nhắc `@Q-Anh2610` (điều phối API và phát hành). Nhóm sẽ trả lời bằng cách
   trao đổi kênh riêng để nhận chi tiết.
3. Khi nhận được, nhóm xác nhận phạm vi, sửa trên nhánh riêng và công bố sau khi có bản vá.

Đây là sản phẩm của sinh viên nên không cam kết thời hạn phản hồi cố định.

## Phạm vi quan tâm

- Lộ bí mật: `.env`, khóa quản trị `APP_ADMIN_API_KEY`, mật khẩu PostgreSQL, token.
- Xác thực và phân quyền các route quản trị (jobs, reindex).
- Xử lý ảnh tải lên: giới hạn kích thước/chiều, ảnh hỏng, nội dung không phải ảnh.
- Injection qua query, bộ lọc hoặc tham số phân trang.
- Dependency có lỗ hổng đã công bố.

## Ngoài phạm vi

- Lỗi chỉ xuất hiện khi chạy cấu hình mock hoặc fixture phát triển.
- Tấn công từ chối dịch vụ bằng tải lớn: bản phát hành không có SLA hay giới hạn tốc độ.
- Nội dung, license và tác giả của asset 3D và ảnh xem trước từ nguồn bên ngoài:
  xem [Dataset Card](docs/dataset-card.md).

## Lưu ý cho người triển khai

- Đổi `POSTGRES_PASSWORD` trong `.env` trước khi chạy; không commit `.env`.
- Đặt `APP_ADMIN_API_KEY` ngẫu nhiên, tối thiểu 32 ký tự, nếu bật reindex hoặc trang quản trị.
- Không mở cổng PostgreSQL và Qdrant ra ngoài máy cục bộ.
