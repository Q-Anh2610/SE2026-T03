# Điều tra nguyên nhân lỗi 503, contract 429/503 và rà soát test backend bị skip — #252

Phụ trách: Vũ Nguyễn Quỳnh Anh (`@Q-Anh2610`). Liên quan `#170`, `#245`, `#248`.

## 1. Tổng hợp toàn bộ đường đi trả HTTP `503 SEARCH_UNAVAILABLE`

Rà soát toàn bộ `backend/app/api/`, `backend/app/services/`, `backend/app/core/`, `backend/app/db/` cho thấy mọi mã `503 SEARCH_UNAVAILABLE` trên `POST /api/v1/search/text` và `POST /api/v1/search/image` phát sinh từ 5 nhóm nguyên nhân cụ thể:

| Nhóm nguyên nhân | Điểm phát sinh trong code | `stage` & `search_failure` trong log | Ghi DB `search_events`? |
|---|---|---|---|
| 1. Adapter chưa sẵn sàng / lỗi bootstrap startup | `text_search.py`, `image_search.py`, `rrf_text_search.py` (`service is None`) | `stage="retrieval"`, `{"category": "service_not_ready", "phase": "unknown"}` | Không |
| 2. Adapter đã đóng khi shutdown | `LockedSearchAdapter` (`self.closed == True` → `SearchAdapterClosed`) | `stage="retrieval"`, `{"category": "service_closed", "phase": "unknown"}` | Không |
| 3. Chờ shared lock vượt ngưỡng (nếu bật cap) | `LockedSearchAdapter.acquire_lock()` (`SearchLockTimeout`) | `stage="retrieval"`, `{"category": "timeout", "phase": "adapter_lock_wait"}` | Không |
| 4. Lỗi retrieval / Qdrant / encoder / translator | `vector_search.py` / `vi_query.py` (`SearchUnavailableError`) | `stage="retrieval"`, `category` ∈ `{timeout, transport, response_validation, remote_http_error, unclassified}`, `phase` ∈ retrieval phases (`qdrant_count`, `qdrant_query`, `collection_validate`, ...) | Không |
| 5. Lệch metadata/filters giữa Qdrant và PostgreSQL | `execute_search` (`services/text_search.py`), `execute_rrf_search` (`services/rrf_text_search.py`) → `SearchMetadataDrift` | `stage="metadata"`, `{"category": "metadata_drift", "phase": "metadata"}` | Không |

### Phân tích nguyên nhân gốc và thay đổi đã bổ sung trong `#252`

1. **Nguyên nhân lịch sử `#170` (`httpx.ReadTimeout` tại `qdrant_count`)**:
   - Đã có 1 lần retry có giới hạn cho `qdrant_count` khi gặp `httpx.ReadTimeout` (PR `#191`/`#192`).
   - Tuy nhiên `open_client()` trong `backend/app/services/text_search_runtime.py` trước đây **hardcode `timeout=5` giây** cho mọi Qdrant HTTP call (`validate_collection`, `count`, `query_points`).
   - **Sửa trong `#252`**: thêm `APP_QDRANT_HTTP_TIMEOUT_SECONDS` (mặc định `10.0`, khoảng `1.0..60.0`) để tăng biên chịu tải và cho phép điều chỉnh qua cấu hình.
2. **Thiếu phân loại diagnostics cho 503 ở pha `metadata` và `closed`**:
   - Trước `#252`, khi `execute_search` hoặc `execute_rrf_search` trả `503` do asset trong Qdrant thiếu ở PostgreSQL hoặc lệch filters, log ghi `stage="retrieval"` và `search_failure=null`; adapter đóng ghi `category="unclassified"`.
   - **Sửa trong `#252`**: bổ sung exception nội bộ có kiểu `SearchMetadataDrift`, `SearchAdapterClosed`, `SearchLockTimeout`, giúp 100% ca `503` có `search_failure: {category, phase}` rõ ràng (không lộ query/credentials/exception text).
3. **Hành vi dưới tải đồng thời**:
   - Request vượt ngưỡng tần suất bị chặn trước bởi rate limiter `#248` (`429 RATE_LIMITED`, `stage="rate_limit"`).
   - Request trong ngưỡng tần suất được tuần tự hóa an toàn qua `self.lock` (`RLock`), không tranh chấp Qdrant local và **chỉ mở DB session sau khi retrieval xong** nên không giữ connection PostgreSQL trong lúc chờ lock.
   - Bổ sung tùy chọn `APP_SEARCH_LOCK_TIMEOUT_SECONDS` (mặc định `None` = chờ tuần tự trong ngưỡng rate limit; khi cấu hình số dương `0 < t <= 300`, request chờ lock quá ngưỡng sẽ fail-fast `503` với `category="timeout", phase="adapter_lock_wait"`).

## 2. Tiêu chí phân biệt `429` vs `503` vs `500` cho Khuê (`#245`)

- **`429 RATE_LIMITED`** (`stage="rate_limit"`): vượt ngưỡng `APP_RATE_LIMIT_*`, trả kèm `Retry-After` và `X-RateLimit-*`. Chặn trước decode ảnh, lock, retrieval và DB.
- **`503 SEARCH_UNAVAILABLE`** (`stage="retrieval"` hoặc `"metadata"`): lỗi dependency/bootstrap/closed/timeout/metadata drift; luôn có `search_failure` trong log `request.completed` khớp `X-Request-ID`, không tạo `search_events`.
- **`500 INTERNAL_ERROR`** (`stage="database"` hoặc `"unhandled"`): lỗi kết nối/commit PostgreSQL hoặc lỗi không dự kiến; rollback sạch và trả connection về pool.

## 3. Rà soát toàn bộ test backend bị `skip`

Quét toàn bộ `backend/tests/` (`pytest.skip`, `mark.skip`, `mark.xfail`, `unittest.skip`):

- **Không có test hỏng, test tắt cứng hay `xfail` nào** thuộc phần backend/API của Thành viên 1.
- Toàn bộ **17 vị trí `pytest.skip` hiện có** (cộng thêm file mới `test_search_503_concurrency_stack.py` = 18 vị trí) đều là guard yêu cầu biến môi trường `TEST_DATABASE_URL` trỏ vào DB PostgreSQL test cô lập `test_*` (bảo vệ DB dev):
  - **16 file trong `backend/tests/integration/`** (15 file API/DB của Thành viên 1: `conftest.py`, `test_api_commit_recovery.py`, `test_asset_api_stack.py`, `test_clip_threshold_stack.py`, `test_count_read_retry_stack.py`, `test_feedback_stack.py`, `test_image_search_stack.py`, `test_jobs_stack.py`, `test_reindex_stack.py`, `test_search_events.py`, `test_search_explanation_stack.py`, `test_search_failure_diagnostics_stack.py`, `test_text_search_bootstrap.py`, `test_text_search_stack.py`, `test_w5_api_coexistence.py`; 1 file ingestion của Huyền: `test_ingestion_incremental.py`) + file mới `test_search_503_concurrency_stack.py`.
  - **1 file trong `backend/tests/unit/test_rrf_api.py`** (3 test đã gắn `@pytest.mark.integration`).
- Trong GitHub Actions CI (`ci.yml` và `frontend-contract.yml`), service `postgres:17` luôn cung cấp `TEST_DATABASE_URL`, nên toàn bộ nhóm integration trên **chạy thật và không skip trên CI**.
- Trên máy local chưa bật PostgreSQL: chạy `pytest -c backend/pytest.ini -m "not integration"` để chạy thuần unit tests (0 skip); khi bật PostgreSQL cô lập và đặt `TEST_DATABASE_URL=postgresql+psycopg://...test_...`, chạy `pytest -c backend/pytest.ini backend/tests/integration backend/tests/unit/test_rrf_api.py -m integration` để xác minh toàn bộ nhóm PostgreSQL.

## 4. Bằng chứng kiểm chứng local trên Docker (`postgres:17` + `qdrant/qdrant:v1.15.1`)

- **Bộ PostgreSQL integration tests đầy đủ** (`backend/tests/integration` + `backend/tests/unit/test_rrf_api.py -m integration`, chạy trên container `postgres:17` cô lập `test_issue252`):
  - **138 passed, 0 failed, 0 skipped** (6 deselected là 6 unit tests không gắn `@pytest.mark.integration` trong `test_rrf_api.py`), thời gian 226,57s.
  - Bao gồm toàn bộ 18 file có guard `TEST_DATABASE_URL` (kể cả `test_search_503_concurrency_stack.py` mới và 3 ca PostgreSQL của `test_rrf_api.py`).
- **Bộ unit tests không cần DB** (`-m "not integration"`, 12 file gồm `test_search_503_concurrency.py`, `test_search_failure_diagnostics.py`, `test_rate_limit.py`, OpenAPI, C5, RRF, config):
  - **126 passed, 0 failed, 0 skipped** (3 deselected), thời gian 24,96s.
- **Thử tải đồng thời thật (1.000 points 512D trên Qdrant HTTP `v1.15.1` + 1.000 `Asset` trên PostgreSQL 17, encoder giả lập cố định vector chuẩn hóa L2)**:
  - **Phase 1** (30 request đồng thời: 20 text + 10 image, tắt rate limit): **30/30 HTTP 200**, 0 lỗi `503`/`500`, 30 `search_events` commit đủ, `pool_checkedout=0`, thời gian 5,22s.
  - **Phase 2** (35 request đồng thời: 25 text + 10 image, bật rate limit `text=10/60s`, `image=4/60s`): đúng **10 text 200 + 15 text 429 + 4 image 200 + 6 image 429**, 0 lỗi `503`/`500`, đúng 14 `search_events` mới (0 event cho 21 ca `429`), `pool_checkedout=0`, thời gian 2,64s.
  - Tổng 65 completion logs có cấu trúc: `5xx=0`, `qdrant_count_retries=0`. Lưu ý: lượt probe này dùng vector fixture nhanh (không nạp weights CLIP thật), không thay cho benchmark model thật của Khuê ở `#245`.
