# Demo v1.0.0 offline trên laptop

Hướng dẫn thuộc hồ sơ A2 #207, cập nhật 16/12/2026. Dùng checkout riêng tại
tag `v1.0.0`, SHA `68383925165f819d5f6a8233d3aab9406e11c5b4`, để giữ đúng
bản phát hành khi nhánh develop tiếp tục thay đổi. [Release notes](../release/v1.0.0.md)
phân biệt bản gốc, bản vá 503 và service RRF sau phát hành.

## Chuẩn bị khi còn Internet

- Có Docker Desktop/Compose, các images và dependencies cần thiết trước buổi demo.
  Làm theo [runbook Docker](docker-clean-setup-w7.md). Sau chuẩn bị, khởi động
  bằng images đã có, không build/pull hoặc cài packages tại lớp.
- Có cache CLIP `openai/clip-vit-base-patch32` đúng revision
  `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`, đủ weights, tokenizer và processor.
  Giữ `HF_HUB_OFFLINE=1` và `TRANSFORMERS_OFFLINE=1` khi chạy.
- Nhận metadata, 200 preview, source/ready receipts, index manifest và Qdrant
  storage đúng binding theo [bàn giao retrieval](issue161-w8-retrieval-handoff.md)
  và [tái lập API](api-reproducibility-w7.md). Kiểm IDs, checksum và versions.
  Thư mục cache tồn tại hoặc API health 200 chưa chứng minh đã đủ các đầu vào.
- Chọn search service thật, assets/feedback PostgreSQL, tắt mock theo overlay
  `docker-compose.search.yml`. Chạy migration đến `0004_reindex_requests`.
- Dùng project/DB/volume/collection demo riêng. Nếu kế thừa volume, chỉ sao chép
  khi dịch vụ nguồn đã dừng và không ghi đè dữ liệu hoặc index tham chiếu.

Source ZIP từ GitHub không chứa các tài nguyên ngoài Git này. Release đã có
không có nghĩa một laptop mới đã sẵn sàng chạy offline.

## Phục vụ ảnh preview tại chỗ

Trong v1.0.0, API chỉ công bố thumbnail_path là URL HTTP(S) hợp lệ. Đường dẫn
filesystem local bị trả thành null. Metadata có URL ảnh Sketchfab vẫn cần
mạng dù file ảnh đã nằm trong gói index. Các ca E2E kiểm response/feedback
không tự chứng minh ảnh đã được hiển thị.

Gói diễn tập đã dùng nginx phục vụ thư mục preview read-only qua `/previews/`.
Trong **DB demo riêng**, thumbnail_path được ánh xạ từ asset_id và ready receipt
thành URL local cùng origin với UI. Giữ mapping URL gốc/local và kiểm lại
checksum HTTP. Các trường asset khác, source URL, license, source/ready manifests,
index, ranking và DB gốc giữ nguyên. Đây là cấu hình/data phục vụ demo, không phải
một tính năng mới đã được thêm vào code của tag v1.0.0.

Người chuẩn bị laptop cần cung cấp overlay, mapping và hướng dẫn mở/tắt phù hợp
với máy đó. Không commit credentials, đường dẫn cache cá nhân, bulk previews,
model hoặc volumes. Các nút Start-Demo/Stop-Demo trong gói local đã bàn giao
không nằm trong Git và không tự xuất hiện khi clone repo mới.

## Chạy và trình bày

1. Mở Docker Desktop và dừng các project môn khác nếu không sử dụng. Mở project
   demo đã chuẩn bị, chờ PostgreSQL/Qdrant/backend/frontend healthy.
2. Mở UI bằng địa chỉ localhost đã cấu hình. Nạp model lần đầu có thể chậm.
   Gói laptop đã kiểm tăng riêng healthcheck start_period backend lên 240 giây,
   giữ nguyên lệnh kiểm `/healthz` và timeout tìm kiếm của sản phẩm.
3. Tìm `wooden chair`, xem ảnh, chuyển trang, áp dụng/xóa filters và mở chi tiết.
4. Chọn một ảnh trong gói preview local để tìm bằng ảnh.
5. Gửi cả feedback phù hợp và không phù hợp. Dùng [demo API/DB](../evidence/issue173-api-db-demo.md)
   hoặc [hướng dẫn feedback](feedback-api.md) để giải thích persistence.
6. Sau buổi diễn tập, dừng riêng project rồi thoát Docker Desktop nếu cần.
   Giữ images, cache, dữ liệu và volumes để mở lại, không dùng Clean/Purge data.

Liên kết nguồn bên ngoài cần Internet. Swagger `/docs` mặc định dùng JS/CSS CDN,
vì vậy dùng UI local cho phần demo chính. `/openapi.json` do backend phục vụ local.
Nếu phải trình bày Swagger offline, chuẩn bị tài nguyên tĩnh riêng trước buổi demo.

## Phạm vi kiểm chứng 16/12/2026

[Tóm tắt diễn tập](../evidence/issue207-offline-v1-demo.md) ghi 200 ảnh được kiểm
decode/checksum và HTTP local, 20/20 E2E desktop/mobile, cùng audit 26 events/10
receipts. Có kiểm riêng ảnh trên trang kết quả đã tải được. Không chạy lại
những ca này trong lượt biên tập tài liệu A2.

Backend dùng hook Python `sitecustomize` ngoài source để chặn kết nối TCP ra
Internet của Python, vẫn cho DB/Qdrant nội bộ. Trình duyệt kiểm thử chặn request
ngoài localhost. Model/handoff mount read-only, dùng cache có sẵn. Wi-Fi Windows
không bị tắt, đây không phải phép kiểm mất mạng toàn hệ điều hành hoặc firewall
cho mọi tiến trình. Khi diễn tập thủ công, nên tự tắt Wi-Fi và mở lại project
để kiểm điều kiện sử dụng thực tế trên laptop.

Giữ giới hạn [503 của bản gốc](../release/issue170-503-known-issue.md). Lượt mới
không gặp 5xx không chứng minh lỗi gián đoạn đã hết. Nếu gặp lỗi, giữ log,
request ID và source, xác định phần cần xử lý trước khi trình bày.
