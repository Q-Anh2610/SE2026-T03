# #147 — Tích hợp timing retrieval của Chi vào diagnostics API

Ngày kiểm chứng: 29/11/2026 (UTC+7). Nhánh `fix/147-api-cold-start`.
Trạng thái lúc đo: HEAD `021060079a3748f2f08976fa9a988896e88f9906`,
working tree đã ghép nhưng **chưa commit/push**. Không gán SHA tương lai cho tests.

## Bàn giao và review

Theo [comment bàn giao của Chi](https://github.com/Q-Anh2610/SE2026-T03/pull/159#issuecomment-7257078671),
đã nhận commit `830189ec16559332dd9f2148eb6af7bf97a42e3d` từ nhánh
`chore/147-retrieval-phase-timing`, base `8af9670`.
Nhận patch vào source #159 đã có warm-up/lifecycle #160 tại `0210600`.

Có hai conflict ở request_logging.py và README. Đã giữ cả nội dung API lẫn
retrieval: request.completed có search_phases_ms/search_failed_phases và ba
fields retrieval, cùng request_id. Reset cả hai context trong finally. Main/
lifespan, warm-up text/ảnh, vòng đời DB engine hiện có được giữ nguyên.

Đã review:

- Helper retrieval dùng ContextVar và allowlist hằng, không import model/HTTP/DB.
  Không có HTTP request phù hợp thì không gọi clock hoặc sinh timing request.
- Lock RLock vẫn acquire/release đúng vòng đời; đo wait tách với khi đã giữ lock.
- Các bước processor, forward, normalization, vector validation, Qdrant calls,
  payload audit, sort/cutoff giữ thứ tự và toán học; spans chỉ bọc implementation.
- Logger giữ UUID/header/error/outcome cũ; không log input/vector/payload,
  credentials hoặc exception text vào fields timing. Không đổi HTTP/OpenAPI.
- Không thêm dependencies, migration, executor, retry, timeout hoặc rebuild index.

Chưa thấy blocker trong phần ghép. Đây là instrumentation để tìm nguyên nhân,
không phải xác nhận đã sửa latency hoặc nghiệm thu cold-start.

## Kiểm chứng sau ghép

| Lượt local | Kết quả | Phạm vi |
|---|---|---|
| Nhóm bàn giao của Chi sau xử lý conflict | 34 passed, 0 skipped/failures/errors, 20,63 giây | Trước khi bổ sung hai ca ASGI abort/cancellation và assertions PG của lần tích hợp này |
| Regression trên source sau các bổ sung | **300 passed, 0 skipped/failures/errors**, 40,69 giây | Encoder/search/store/runtime/API/logging/OpenAPI, context kết hợp và PostgreSQL thật |

Không cộng số tests giữa hai lượt vì có trùng. Không ghi 300 tests là toàn bộ
backend suite. Không chạy lại nhóm frozen/query artifact không bị thay đổi;
lỗi CRLF của lượt rộng trước giữ trong [báo cáo lịch sử](issue147-integrated-review.md).

Các kiểm chứng trực tiếp ở lượt 300 tests:

- Đủ fields timing text/image và call count; nesting, exception và no-context
  không làm đổi kết quả/vectors/index trong fixtures.
- API/retrieval fields cùng log/request ID khi thành công hoặc 503; các request
  đồng thời cách ly; không lộ chuỗi input riêng.
- Hai ca ASGI mới: stream lỗi hoặc cancellation trước body hoàn tất vẫn reset
  cả hai ContextVars **ngay trong ASGI task**, giữ outcome aborted và không nuốt lỗi.
- PostgreSQL thật + Qdrant local của fixture: bootstrap, pagination, event commit
  và cả hai bộ fields trong cùng log. Collection mất trả 503, đánh dấu lỗi ở
  retrieval/collection/adapter, không chạy event_commit và không thêm event.
- Commit-time failure/rollback/request recovery và DB engine startup tests vẫn đạt.
- Health/OpenAPI và các regression CLIP/SigLIP với fixtures vẫn đạt.

Từ backend, dùng venv repo và TEST_DATABASE_URL trỏ DB test_* riêng:

```powershell
python -m pytest tests/unit/test_retrieval_timing.py tests/unit/test_clip_encoder.py tests/unit/test_clip_text_encoder.py tests/unit/test_siglip2_encoder.py tests/unit/test_qdrant_store.py tests/unit/test_text_search_service.py tests/unit/test_image_search.py tests/unit/test_text_search_runtime.py tests/unit/test_request_logging.py tests/unit/test_text_search_api.py tests/unit/test_image_search_api.py tests/unit/test_openapi_profiles.py tests/unit/test_health.py tests/unit/test_search_phase_logging.py tests/unit/test_search_runtime_warmup.py tests/unit/test_search_database_bootstrap.py tests/unit/test_api_error_envelope.py tests/harness/issue147_combined_logs.py tests/integration/test_api_commit_recovery.py tests/integration/test_text_search_bootstrap.py tests/integration/test_text_search_stack.py tests/integration/test_image_search_stack.py tests/integration/test_search_events.py -q --tb=short --junitxml=../data/processed/issue147/pytest-chi-integrated.xml
```

Launcher tạm ngoài Git dựng PostgreSQL 17 container UUID/cổng localhost ngẫu
nhiên, DB test_* và schema UUID. Chỉ truyền TEST_DATABASE_URL cho pytest,
không truyền POSTGRES_* của container; không sửa .env hay dùng DB/index chung.
Container test được dọn sau chạy (cleanup exit 0). Encoder dùng fixtures;
Qdrant trong bộ nhớ/local tạm, không phải server/model CLIP thật của #149.

| JUnit local ignored: data/processed/issue147/ | Tests | JUnit seconds | SHA-256 |
|---|---:|---:|---|
| pytest-chi-combined.xml | 34 | 20,630 | 4fc64fcd966d430bf904a4c05ff28f706b2de15612534be2a4aea2d7fefb574e |
| pytest-chi-integrated.xml | 300 | 40,595 | a00b36786c498fc66a39003a3f5a7685aec52fb98292e506ef58f5b8cf1a02f4 |

Timestamp lượt cuối `2026-11-29T21:16:36.591815+07:00`. Kiểm tra Python syntax,
liên kết tài liệu và git diff --check được thực hiện trước bàn giao.

## Cách dùng và bước tiếp

Không cần env flag/dependency mới. Chạy service qua entrypoint sản phẩm, thu log
app.request mức INFO, lọc event=request.completed và cùng X-Request-ID:

- search_phases_ms: boundary API/DB, trong đó retrieval là span cha.
- retrieval_phases_ms: lock wait/locked, encoder, vector query và audit.
- retrieval_phase_calls: số lần từng phase; retrieval_failed_phases là boundary
  thoát bằng lỗi, không tự kết luận nguyên nhân hoặc browser đã nhận kết quả.

Đơn vị ms. Các span lồng nhau không cộng thành tổng request. Startup warm-up
không có request context, thu riêng bằng lifecycle/container logs. Xem đầy đủ
[boundaries và cách đọc](../guides/retrieval-phase-timing-147.md).

Giữ bằng chứng lỗi trên `0210600`: full E2E của Khuê 15 passed / 1 failed,
request `930a6852-49e2-4cec-b82c-a7ea219b418c` bị UI abort/nginx 499,
retrieval 19.994,037 ms. Không dùng tests fixtures hoặc lượt riêng đạt để xóa lỗi.

Sau khi người dùng commit/push, gửi **SHA mới** và guide trên cho Khuê chạy full
#149, text-first/image-first sau restart riêng, persistence audit READ ONLY.
Giữ snapshot/index 200 assets, model pin, timeout 15 giây, retries=0 và các
assertions hiện hành; ghi startup→first-request gap, phase logs/request IDs và
kết quả cả đạt/lỗi. Không thay đổi model/config/hash lịch sử để làm phép đo đạt.

Duy đã review UI trên SHA cũ `0210600`; không gán kết quả đó cho SHA mới hoặc
coi review COMMENT là Approve. Chưa có cold E2E/CI/approval cho patch local này;
giữ PR #159 Draft và #147/#149 mở đến khi đủ bằng chứng.
