# Logging/API follow-up cho HTTP 503 — Issue #170

## Nguồn và kết luận

- Baseline develop `81c6f7b69feca42e78effd2f6e429459f9da98d8`, nhánh
  `fix/170-api-search-diagnostics`. Runtime baseline cùng nội dung main
  `393c54e147fc0e2e0ab2314e2307cb640bea3e1f` đã kiểm tại #170.
- Đã đọc [report của Khuê](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7542005768)
  và [review/đề xuất của Chi](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7549814773).
  ZIP 233072 bytes khớp SHA-256
  `2670f9e3360e13137eb75a599a9985081b6da1a8d206b8c5b8ac6d6b2acb2a60`,
  đủ **47/47 checksum**. Chỉ đọc gói đã lọc và source, không mở DB/index Khuê.
- Request gốc `be5694f1-c506-4379-9dbf-d638755fb475` tại image search trả 503,
  failed phase `qdrant_count` 7361.502 ms. Evidence không có exception gốc;
  chưa chứng minh ReadTimeout, lỗi mạng/tải máy hoặc nguyên nhân sâu hơn.
- **Phần logging/API đã bổ sung và kiểm regression đạt; nguyên nhân 503 và
  quyết định phát hành vẫn mở.** Không coi patch diagnostics là bản sửa lỗi gốc.

## Thay đổi và ranh giới tránh sửa trùng

- Thêm helper `backend/app/core/search_diagnostics.py`: phân nhóm exception
  allowlist, duyệt context/cause và `.source` của Qdrant wrapper có giới hạn.
- Middleware request lưu hai enum group/phase, xuất vào completion log cùng
  request ID; không serialize exception hoặc đưa diagnostics vào response.
- Hai routes text/image gọi helper khi adapter chưa ready hoặc retrieval lỗi.
  Không sửa services runtime adapters, `search/`, `embedding/`, Qdrant client,
  timeout/retries/ranking, dependencies, manifests/inputs hoặc schema DB.
- [Contract và bàn giao](../guides/search-failure-diagnostics-w8.md) mô tả
  các nhóm timeout/transport/response_validation/remote_http_error/
  service_not_ready/unclassified; phase không có thì unknown.

## Kiểm chứng local ngày 09/12/2026

Tests chạy trên baseline cộng diff local trước commit công bố; không gán kết
quả cho main hiện hành hoặc CI chưa chạy. Môi trường backend venv hiện có;
retrieval/error/model/DB trong unit tests là fixtures có ghi rõ.

| Lượt kiểm | Kết quả | Giới hạn |
|---|---|---|
| Nhóm logging/retrieval timing ban đầu | 74 passed, 40.61 s, exit 0 | Trước ba cases bổ sung và mở rộng suite; không cộng thành tổng coverage |
| Hồi quy API/core/OpenAPI mở rộng | **167 passed, 20.71 s, exit 0**, không skip | Có cases mới về cause/source/cycle/depth, privacy, 503/500 và concurrent context |
| Failure/recovery boundary | Không mở session/không add/commit event khi retrieval lỗi; request sau thành công commit đúng một event | Session fixture, không là lượt PostgreSQL persistence mới |
| API contracts | Error envelope/status, X-Request-ID, 4 OpenAPI profiles/exports giữ tương thích | Không ghi lại exports hoặc chạy model |
| Scope Git | Retrieval/embedding/runtime adapters/dependencies/compose không có diff | Chi có thể tiếp tục phần của mình độc lập |

Lệnh hồi quy mở rộng đã chạy từ repo root:

```powershell
rtk proxy backend/.venv/Scripts/python.exe -X utf8 -B -m pytest backend/tests/unit/test_search_failure_diagnostics.py backend/tests/unit/test_request_logging.py backend/tests/unit/test_search_phase_logging.py backend/tests/unit/test_retrieval_timing.py backend/tests/unit/test_text_search_contract.py backend/tests/unit/test_text_search_api.py backend/tests/unit/test_image_search_api.py backend/tests/unit/test_feedback_api.py backend/tests/unit/test_api_error_envelope.py backend/tests/unit/test_openapi.py backend/tests/unit/test_openapi_profiles.py -q -p no:cacheprovider
```

Docker Engine tắt tại lượt unit ban đầu; sau khi người dùng yêu cầu kiểm với
Docker, đã khởi động và chạy PostgreSQL integration ở mục bổ sung dưới đây.
Chưa chạy model/Qdrant server hoặc full semantic E2E mới. Các lượt main 19/20,
subset 4/4, full 20/20 và audit 26/10 của Khuê giữ provenance cũ.

## Bổ sung kiểm PostgreSQL thật — 09/12/2026

- Application code `160f51d` cộng test integration local mới; không gọi đây là
  lượt kiểm main `393c54e`. Test mới được công bố cùng cập nhật này.
- Docker Engine 29.8.2; chỉ khởi động PostgreSQL 17 của project mới
  `issue170-api-db-20261209`, port loopback 18542, DB
  `test_issue170_api_diagnostics`, password ngẫu nhiên giữ ngoài Git. Không
  khởi động backend/model/frontend của project test; không thao tác các
  container của môn cũ. Mỗi case dùng schema UUID riêng, migrate/check tới
  0004 và dọn đúng schema do fixture tạo.
- Thêm **6 integration cases**: text/image × timeout/transport/response JSON
  validation. Dùng encoder/count fixtures nhưng đi qua implementation retrieval
  và adapters thật hiện có; exception Qdrant ResponseHandlingException thật bọc
  lỗi được tiêm, không phải sự cố mạng/Qdrant server hoặc CLIP inference mới.
- Request lỗi trả 503/SEARCH_UNAVAILABLE, log group/phase đúng qdrant_count và
  request ID. Kết nối PostgreSQL mới READ ONLY xác nhận không có event/feedback;
  pool checkedout=0. Cùng app sau phục hồi trả 200, lưu đúng một event có
  query type/versions/result snapshot, feedback vẫn 0; log thành công không
  mang diagnostics request trước. Privacy giữ nguyên.

| Lượt kiểm DB | Kết quả | Giới hạn |
|---|---|---|
| Cases mới + search events/text/image/feedback stack hiện có | **35 passed, 22.13 s, exit 0, không skip** | PostgreSQL thật; retrieval/encoder/error injection là fixtures |
| Sau đổi tên file để tránh trùng module unit/integration, chạy chung helper unit + 6 cases DB | **34 passed, 8.11 s, exit 0, không skip** | Có overlap lượt trước, không cộng thành 69 tests khác nhau |

File mới: `backend/tests/integration/test_search_failure_diagnostics_stack.py`.
Lượt 35 cases chạy trước đổi tên file; chỉ đổi tên/docstring, không đổi logic.
Lượt 34 xác nhận collection chung và tests sau đổi tên. Lệnh chuẩn để kiểm lại
DB suite (đặt TEST_DATABASE_URL local test_* qua môi trường riêng, không ghi URL
vào command log/Git):

```powershell
rtk proxy backend/.venv/Scripts/python.exe -X utf8 -B -m pytest backend/tests/integration/test_search_failure_diagnostics_stack.py backend/tests/integration/test_search_events.py backend/tests/integration/test_text_search_stack.py backend/tests/integration/test_image_search_stack.py backend/tests/integration/test_feedback_stack.py -q -p no:cacheprovider
```

[JSON bổ sung kiểm DB](issue170-api-diagnostics-db.json) giữ counts, lệnh và
hashes JUnit/log. Raw nằm ngoài Git trong
`data/processed/issue170/api-diagnostics/db-20261209/`. Sau kiểm đã stop đúng
PostgreSQL project test, giữ container/volume; không xóa dữ liệu người khác.

**Kết luận:** diagnostics và persistence/error recovery đã được kiểm với DB
thật. Chưa tái hiện hoặc chứng minh sửa nguyên nhân sự cố chập chờn gốc #170;
timeout/transport trong tests là lỗi được tiêm. Còn phối hợp Chi điều tra và
Khuê kiểm stack/model thật trên SHA tích hợp, giữ gate phát hành mở.

## Việc còn chờ và tiêu chí bàn giao

- [x] Phần API/core log nhóm lỗi an toàn, mapping/privacy/context/commit boundary
      được kiểm bằng regression phù hợp.
- [x] Đọc gói evidence và đối chiếu checksum/source quanh quan sát lỗi gốc.
- [ ] Chi review cách lấy nhóm exception từ chain và phối hợp điều tra Qdrant.
- [ ] Có raw exception category/khả năng tái hiện và quyết định root cause hoặc
      disposition tồn đọng có owner/lý do/ảnh hưởng được chấp thuận.
- [x] PostgreSQL integration đạt trên application patch và tests mới; không skip.
- [ ] Stack image/E2E/audit phù hợp trên SHA tích hợp; chưa chạy model/Qdrant thật.
- [ ] Push/PR/CI/review/merge develop rồi release PR/main theo quy trình nhóm.
- [ ] Quỳnh Anh tiếp nhận kết luận #170/#174 và quyết định tag/release riêng.

Không tự đóng #170, đánh dấu READY hay xóa quan sát 503 từ patch này.
