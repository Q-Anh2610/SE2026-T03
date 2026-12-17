# Diễn tập laptop offline v1.0.0 — 16/12/2026

Tóm tắt kết quả Codex thực thi khi chuẩn bị laptop cho Quỳnh Anh, trước lượt
biên tập A2 #207. Không xác nhận người dùng hoặc cả nhóm đã trực tiếp demo.
Không thay báo cáo main của Khuê hoặc bằng chứng công bố trong release.

## Source và môi trường

- Source giữ tại tag v1.0.0, `68383925165f819d5f6a8233d3aab9406e11c5b4`, checkout sạch.
- Dependency/frontend images có sẵn, không build sạch dependencies hoặc tải
  model mới. Backend dùng source tag read-only. Source frontend tại tag khớp
  source của image đã có từ lượt kiểm trước.
- CLIP dùng cache local đúng revision. PostgreSQL và Qdrant chạy trên volume
  sao chép riêng khi project nguồn đã dừng. Giữ metadata/index gốc.
- Overlay local thêm phục vụ preview bằng nginx, đổi riêng thumbnail_path
  trong DB demo và kéo dài healthcheck start_period lên 240 giây. Không đổi
  timeout retrieval hoặc thêm bản vá count retry sau phát hành.
- Hook Python ngoài source chặn TCP Internet của backend. Trình duyệt kiểm thử
  chặn request ngoài localhost. Wi-Fi Windows không bị tắt và không có phép đo
  máy độc lập/cold-cache hoặc kiểm firewall toàn hệ thống.

## Kết quả lượt cuối sau khi sửa cấu hình demo

| Kiểm tra | Kết quả và giới hạn |
|---|---|
| Dữ liệu | 200 asset IDs PostgreSQL khớp manifest, schema 0004, Qdrant 200 points |
| Ảnh trên đĩa | 200/200 có checksum khớp và decode được |
| Ảnh qua HTTP local | 200/200 URL trả đúng ảnh/hash |
| Ảnh hiển thị | Kiểm riêng 12 preview trang kết quả có naturalWidth > 0 |
| E2E desktop/mobile | 20/20, 53,243 giây, 1 worker, retries=0, không skip/flaky |
| Mạng trình duyệt | Cả 20 ca có kiểm không phát sinh request ngoài localhost |
| Persistence | Kết nối PostgreSQL mới READ ONLY đối chiếu 26 observed events/10 receipts, đủ 8 UI receipts/4 UI-negative |
| Qdrant | Audit IDs và payload/index versions khớp |

## Lỗi chuẩn bị và giới hạn được giữ

- Startup nguội vượt grace mặc định. Backend sau đó đã sẵn sàng, overlay demo
  tăng thời gian chờ để frontend không bị dừng trước khi model nạp xong.
- Docker network internal không công bố cổng ra Windows. Một lượt E2E dừng ở
  kết nối health, 19 ca chưa chạy. Không tính lượt đó là pass.
- Tắt outbound masquerade riêng lẻ không chặn được Internet trên Docker Desktop
  này. Kết luận offline dựa vào hook Python, HF offline flags và lớp chặn request
  trình duyệt, không dựa vào cấu hình NAT.
- Lượt E2E hoàn tất đầu tiên vẫn có 202 request tới media.sketchfab.com bị chặn.
  Điều này bộc lộ thiếu kiểm ảnh hiển thị. Sau khi phục vụ ảnh local và đổi URL
  trong DB demo, đã chạy lại đầy đủ với assertion không có request Internet và
  kiểm ảnh hiển thị riêng. Các report trước được giữ, không chọn lại trong cùng
  lượt test runner hoặc sửa assertions để che lỗi.
- Audit sau sửa ban đầu gặp FileExistsError do đích report cũ đã tồn tại.
  Giữ log, chạy lại riêng audit với output mới, không cần chạy lại E2E.
- Tổng DB có dữ liệu tích lũy từ các lượt riêng. Chỉ 26 events/10 receipts quan
  sát trong report E2E cuối được audit, không nhận toàn bộ dữ liệu trong DB đã kiểm.

Raw reports, receipts, ảnh màn hình, mapping URL, overlay và scripts mở/tắt được
giữ ngoài Git trên laptop diễn tập. Tài liệu này là summary, không phải bundle
đã được một reviewer độc lập tải về tái chạy. Cấu hình/credentials cá nhân và
bulk assets không đưa vào repo. Hướng dẫn dùng chung ở [demo offline](../guides/offline-demo-v1.md).
