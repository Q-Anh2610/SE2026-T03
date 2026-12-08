# #147 — Bằng chứng chẩn đoán API/DB

> Báo cáo lịch sử của phần diagnostics trước tích hợp. Bản hiện tại đã nhận
> warm-up/lifecycle từ PR #160; xem [review tích hợp](issue147-integrated-review.md).
> Kết quả 167 tests bên dưới giữ nguyên cho source lúc đo, không thay kết quả sau ghép.

Ngày kiểm chứng: 29/11/2026 (UTC+7). Trạng thái: **local, chưa commit/push** trên
`fix/147-api-cold-start`, base `8af9670ec0ae17ebe1a9fc217476d1c1c396334f`.

## Phân công và hiện trạng

Theo [bàn giao mới nhất của Khuê tại #147](https://github.com/Q-Anh2610/SE2026-T03/issues/147#issuecomment-7254560432),
Quỳnh Anh rà lifespan/readiness/API/DB; Chi xem encoder/inference, Duy xem UI,
Khuê tái lập Docker/E2E và đo cold/warm. Proxy #157 đã được sửa qua #158.

Số đo **do Khuê báo**, không phải phép đo của nhánh này:

- Ảnh lịch sử: UI hủy tại 15000 ms/nginx 499; backend 200 sau 20600,825 ms,
  request ID `4c712df6-0e42-47fa-968f-f62b09bf6e4e`.
- Lượt text mới: backend 15310,404 ms, request ID
  `03ec2569-642a-4c3d-a21a-ec2ea9b043f0`; các lượt sau khoảng 488/151 ms.
- Khuê còn tách thời gian; chưa xác nhận root cause. Lượt nóng đạt không đóng lỗi.

Đã đối chiếu danh sách file PR #156: không giao với các file của thay đổi này.
Checkout `fix/147-image-cold-start` Khuê nêu chưa có diff được công bố để rà từng
hunk; cần đối chiếu lại trước khi ghép nếu Khuê bổ sung code runtime.

## Kết quả rà code và phần đã triển khai

| Hạng mục | Kết quả |
|---|---|
| Lifespan | Await build text/image qua threadpool trước yield; không bootstrap lại theo mỗi request |
| Readiness | Build lỗi giữ adapter None và search 503; health vẫn là liveness 200 |
| First inference | Load weights chưa chạy forward; chưa đủ bằng chứng để quy lỗi hoặc thêm warm-up |
| Encoder instances | Hai builder gọi load_encoder riêng; quan sát code, chưa chứng minh gây timeout |
| PostgreSQL | Engine tạo lười; metadata query có thể gồm checkout/connect/pre-ping đầu tiên |
| Persistence | Event commit trước HTTP 200; lỗi rollback/đóng session giữ nguyên |

Bổ sung `search_phases_ms` và `search_failed_phases` vào log `request.completed`
theo context/X-Request-ID hiện có. Các phase: image_validation, retrieval,
db_engine, metadata, response_build, event_commit. Tên cố định; không ghi query,
ảnh, filename, SQL, credentials hoặc exception text. Không thêm dữ liệu vào HTTP
response. Phạm vi mỗi phase và cách nối phép đo ở
[hướng dẫn](../guides/api-cold-start-diagnostics-w7.md).

Code thay đổi thuộc api/core/db/services và tests tương ứng. Không sửa
main/lifespan, bootstrap, embedding/search, Docker, frontend hoặc harness #149.
Không thêm dependency/migration, thay DTO/OpenAPI, model/index hoặc timeout/retry.

## Kiểm chứng

**167 tests đạt, 0 skipped, 0 failures/errors**, console 53,86 giây; JUnit
53,507 giây. Gồm 11 unit tests mới và 3 tests PostgreSQL commit/recovery được
bổ sung assertions, cùng các regression API/contract/bootstrap hiện có.

- Text/image: thành công, retrieval 503/500, lỗi DB Engine, lỗi COMMIT và phục hồi.
- PostgreSQL thật: lỗi COMMIT trì hoãn, rollback, không ghi event lỗi, session/pool
  được trả và request sau thành công; feedback không bị thêm phase search.
- Context: request đồng thời không lẫn trace; reset sau request; health/no-context
  không sinh phase; timing tích lũy; exception không bị nuốt.
- Request logging/privacy, API error envelope, text/image/feedback API và bốn
  OpenAPI profiles vẫn đạt; không dùng tests fixture làm bằng chứng CLIP thật.

Nhóm lệnh pytest (chạy từ backend, với TEST_DATABASE_URL trỏ DB test riêng):

```powershell
python -m pytest tests/unit/test_search_phase_logging.py tests/unit/test_request_logging.py tests/unit/test_api_error_envelope.py tests/unit/test_openapi_profiles.py tests/unit/test_text_search_contract.py tests/unit/test_text_search_api.py tests/unit/test_image_search_api.py tests/unit/test_feedback_api.py tests/unit/test_text_search_runtime.py tests/unit/test_health.py tests/integration/test_api_commit_recovery.py tests/integration/test_text_search_stack.py tests/integration/test_image_search_stack.py tests/integration/test_feedback_stack.py tests/integration/test_search_events.py tests/integration/test_text_search_bootstrap.py -q --tb=short --junitxml=../data/processed/issue147/pytest-api-phases.xml
```

Lần chạy local dùng launcher tạm ngoài Git: PostgreSQL 17 container riêng tên
`issue147-pg-<random>`, cổng localhost ngẫu nhiên, DB `test_issue147_<random>` và
schemas test riêng. Container được xóa sau chạy (cleanup exit 0). Không dùng DB
project `se` hoặc hai project môn học cũ, không thay .env.

JUnit local (ignored): `data/processed/issue147/pytest-api-phases.xml`;
timestamp `2026-11-29T18:23:08.160173+07:00`;
SHA-256 `a96c4a9e387cbc7bb3ebc766d72e5134244007d0b511d26a72e5f3b0ee4ef1c8`.

## Còn chờ để kết luận #147

Đây là bổ sung chẩn đoán và regression API/DB, **chưa sửa dứt điểm cold-start**.
Local không có bộ 200 asset/cache đầu vào đúng repro của Khuê; index 354 asset
cũ không được coi tương đương. Chưa chạy CLIP/Qdrant cold smoke, toàn bộ #149 E2E
hoặc benchmark; không tuyên bố latency cải thiện hay CI đạt.

1. Khuê ghép phase logs theo X-Request-ID vào lượt cold/warm đúng snapshot,
   process mới và timeout 15 giây; công bố diff runtime nếu có.
2. Chi/Khuê đối chiếu first inference, lock wait và Qdrant với phase retrieval;
   Quỳnh Anh xử lý thêm nếu metadata/commit/DB được xác định là nút thắt.
3. Review bản sửa nguyên nhân và chạy lại regression/cold E2E, gồm request text
   và image đầu sau restart; giữ nguyên timeout, retry và assertions.

Giữ #147/#149 mở; phần kiểm chứng này không tự hoàn thành #146 hoặc milestone M6.
