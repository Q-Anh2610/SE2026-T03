# #147 — Bằng chứng local diagnostics retrieval của Chi

Ngày bàn giao: 29/11/2026. Base nhánh nhiệm vụ: develop `8af9670ec0ae17ebe1a9fc217476d1c1c396334f`.
Source được chuẩn bị và kiểm thử trước commit, trong bản sao workspace; không
gán SHA tương lai cho phép đo. Chưa có CI/approval/merge hoặc cold E2E mới.

## Kết quả

| Lượt | Kết quả | Phạm vi |
|---|---|---|
| Unit mới | 12 passed, 6.02 s | Fixture encoder + in-memory Qdrant; không tải model |
| Regression lần đầu | 234 passed / 6 failed | Thư mục kiểm thử thiếu 4 OpenAPI exports nguyên bản; không phải kết luận lỗi runtime |
| Regression sau bổ sung exports | 240 passed, 9.35 s | Encoder CLIP/SigLIP, store, text/image search/runtime/API, logging, health và OpenAPI profiles |
| Overlay source tích hợp #159 `021060079a3748f2f08976fa9a988896e88f9906` | 34 passed, 6.84 s | 12 tests mới + 11 phase-log + 4 warmup + 5 DB bootstrap + 2 kiểm log kết hợp |

Hai lượt sandbox ban đầu bị kẹt khi TestClient tạo socketpair cục bộ; đã dừng đúng
process của lượt kiểm thử. Chạy lại với quyền socket cục bộ đạt, không bỏ checks.
Đây là tests fixture/model giả lập và in-memory Qdrant, không phải cold E2E,
benchmark hay xác nhận latency cải thiện. Không kết nối PostgreSQL thật.

## Tái lập

Từ backend, dùng Python venv của repo:

```text
python -B -m pytest tests/unit/test_retrieval_timing.py tests/unit/test_clip_encoder.py tests/unit/test_clip_text_encoder.py tests/unit/test_siglip2_encoder.py tests/unit/test_qdrant_store.py tests/unit/test_text_search_service.py tests/unit/test_image_search.py tests/unit/test_text_search_runtime.py tests/unit/test_request_logging.py tests/unit/test_text_search_api.py tests/unit/test_image_search_api.py tests/unit/test_openapi_profiles.py tests/unit/test_health.py -q -p no:cacheprovider
```

Sau khi tích hợp #159, có thể chạy thêm:

```text
python -B -m pytest tests/unit/test_retrieval_timing.py tests/unit/test_search_phase_logging.py tests/unit/test_search_runtime_warmup.py tests/unit/test_search_database_bootstrap.py tests/harness/issue147_combined_logs.py -q -p no:cacheprovider
```

Harness cuối yêu cầu module search_timing của #159; chỉ gọi trực tiếp sau tích hợp.
Hai ca kiểm log kết hợp khi đo dùng bản sao byte-identical của harness được bàn
giao ở tests/harness/issue147_combined_logs.py. Không dùng kết quả overlay thay
regression trên commit tích hợp mà Quỳnh Anh sẽ công bố.

## Bàn giao

Ba trường mới: retrieval_phases_ms, retrieval_phase_calls, retrieval_failed_phases
trong cùng request.completed/X-Request-ID. Đơn vị ms; spans cha/con không cộng
thành tổng request. [Hướng dẫn boundaries và đọc log](../guides/retrieval-phase-timing-147.md).

Quỳnh Anh review request_logging và ghép giữ cả fields API + retrieval; chạy
regression rồi gửi SHA mới. Khuê tái lập full E2E, text-first/image-first sau
restart và persistence audit; giữ timeout 15 giây, retries=0 và bằng chứng lỗi cũ.
Không sửa model/preprocessing math/index/config khóa, dependencies hoặc HTTP
contract; source code hashes thay đổi do instrumentation, không sửa hashes lịch sử.

## Môi trường và hashes reports local

- Python 3.13.7; pytest 9.1.1; torch 2.8.0; qdrant-client 1.15.1.
- `issue147-timing-unit-approved.xml`: `4fdcc3351f452a57dcf36fe5f9b87f008a91675aa4026d58d16087b98560a79d` (JUnit giữ ngoài Git).
- `issue147-timing-base-regression.xml`: `66e8f7b317b3cb524facd70cdf8425cbbf85834a0c680551bb7eb5b39b9db456` (JUnit giữ ngoài Git).
- `issue147-timing-base-regression-r2.xml`: `6a91bc826b72630284467c3d6c821ac9c610e0050c5272d34896a3e4e0648248` (JUnit giữ ngoài Git).
- `issue147-timing-integrated-regression.xml`: `0a13375bd6c9159184ba21f8aa6e835a7c524ce02fe56e73ea804f9edf4f38af` (JUnit giữ ngoài Git).
