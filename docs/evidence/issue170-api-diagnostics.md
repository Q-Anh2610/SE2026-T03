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

Docker Engine đang tắt tại lần kiểm. Không tự khởi động Docker vì máy đã báo
chậm trước đó; **chưa chạy PostgreSQL integration, model/Qdrant server hoặc
full semantic E2E mới**. Không ghi skipped/fixtures thành kiểm DB thật. Các
lượt main 19/20, subset 4/4, full 20/20 và audit 26/10 của Khuê giữ provenance cũ.

## Việc còn chờ và tiêu chí bàn giao

- [x] Phần API/core log nhóm lỗi an toàn, mapping/privacy/context/commit boundary
      được kiểm bằng regression phù hợp.
- [x] Đọc gói evidence và đối chiếu checksum/source quanh quan sát lỗi gốc.
- [ ] Chi review cách lấy nhóm exception từ chain và phối hợp điều tra Qdrant.
- [ ] Có raw exception category/khả năng tái hiện và quyết định root cause hoặc
      disposition tồn đọng có owner/lý do/ảnh hưởng được chấp thuận.
- [ ] PostgreSQL integration và stack image/E2E/audit phù hợp trên SHA tích hợp.
- [ ] Push/PR/CI/review/merge develop rồi release PR/main theo quy trình nhóm.
- [ ] Quỳnh Anh tiếp nhận kết luận #170/#174 và quyết định tag/release riêng.

Không tự đóng #170, đánh dấu READY hay xóa quan sát 503 từ patch này.
