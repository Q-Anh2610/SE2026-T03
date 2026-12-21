# C5 API runtime — triển khai bổ sung cho #205

## Vấn đề và thay đổi

[Khuê yêu cầu adapter C5](https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7898213625)
sau khi preflight xác minh DB/index nhưng hai loader HTTP từ chối native
manifest `issue218-index-manifest-v1`. #218/#230 đã hoàn tất phần build/audit;
đây là nhánh tích hợp API riêng `feat/205-c5-api-runtime`, từ develop `16dd56b`.

- Thêm `app.services.c5_search_runtime` dùng loader/auditor C5 và CLIP profile
  đã pin; kiểm private storage trước model load, không đổi manifest/artifacts.
- Lifespan tạo một runtime cho cả text/image, dùng chung encoder/client/store/
  lock. Dùng lại TextSearchService/ImageSearchService và contract HTTP hiện có.
- Opt-in bằng `APP_C5_SEARCH_ENABLED`; mặc định false. C5 yêu cầu cả hai source
  service, CLIP mode và threshold tắt. Lỗi bootstrap không fallback runtime cũ.
- Thêm tests fixtures cho integrity, fail-closed, lifecycle/concurrency và hai
  route qua ASGI; cập nhật env example và [runbook](../guides/issue205-c5-api-runtime.md).

## Kiểm chứng hiện tại

Mốc kiểm local trước commit/PR: chưa được ghi nhận CI, approval hoặc merge.
Chưa chạy model/cache/HTTP thật hoặc DB mới trong lượt triển khai này.

Chi đã chạy hai file tests mới: lượt đầu **25 passed, 2 failed in 40.09s**.
Hai ca lỗi ở test bootstrap-failure đã override dependency session bằng generator
độc lập, làm mất dependency validation/candidates trước DB. Request rỗng chạm
hàm DB giả và trả 500. Đã sửa fixture để giữ graph thật, chỉ patch hàm mở DB;
giữ nguyên assertions HTTP 400/503 và không fallback. Chi chạy lại đúng nhóm:
**27 passed in 15.77s**. Không cộng hai lượt overlapping thành tổng.

Tests mới dùng synthetic package/vectors, fake encoder/DB và Qdrant tạm;
không lấy reference storage hoặc weights thật. Kiểm tra HTTP `mock=false`
trong fixture chỉ xác minh contract và routing, không thay smoke stack thật.

Lệnh Chi đã chạy từ repo root:

```bash
backend/.venv/Scripts/python.exe -B -m pytest -q backend/tests/unit/test_c5_search_runtime.py backend/tests/unit/test_c5_search_api.py
```

## Regression và giới hạn PostgreSQL

Chi chạy nhóm tám file liên quan Settings/lifespan, text/image API, RRF,
threshold và native C5 index: **101 passed, 3 skipped in 16.25s**.

```bash
backend/.venv/Scripts/python.exe -B -m pytest -q backend/tests/unit/test_config.py backend/tests/unit/test_text_search_runtime.py backend/tests/unit/test_search_runtime_warmup.py backend/tests/unit/test_text_search_api.py backend/tests/unit/test_image_search_api.py backend/tests/unit/test_rrf_api.py backend/tests/unit/test_clip_threshold.py backend/tests/unit/test_snapshot_index.py
```

Ba ca PostgreSQL của `test_rrf_api.py` bị skip theo fixture khi thiếu
`TEST_DATABASE_URL` cho DB `test_*` riêng:

- `test_pages_retry_empty_commit_and_provenance`.
- `test_http_filters_missing_metadata_and_db_rollback`.
- `test_migration_preserves_legacy_events_and_downgrade`.

Không ghi ba ca này là đã đạt. Phần C5 mới dùng mode CLIP; không đổi RRF,
migration hoặc SQL persistence. Kiểm durable events/versions/IDs trên đúng
PostgreSQL và model thật vẫn thuộc bước HTTP stack của Khuê trước đo #205.

Các ví dụ PowerShell trong guide đã được parser kiểm cú pháp, không thực thi
copy, đọc URL private hoặc khởi động API/model khi kiểm tài liệu.

Giữ riêng source/receipts build C5, audit #224, kiểm chứng local mới và các bước
CI/review/merge/HTTP thật. Không chạy lại benchmark hoặc encode/rebuild assets.
