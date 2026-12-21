# A3 #215 — API RRF và event provenance

## Source và phạm vi

- Base develop `98731c5`; code API tại `79aca014b72c2e5172916255132e77e3ef0a60f3`.
- Nhánh local `feat/215-text-rrf-api`. Chưa push/PR/CI/review/merge trong lượt này.
- Dùng nguyên C3 #198/#202, frozen config SHA
  `1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5`.
- Không sửa module retrieval/embedding, frozen config, queries/qrels/threshold,
  reference index, image API hoặc tag v1.0.0. Checkout query được trả về raw LF
  đúng pin sau khi phát hiện Windows CRLF; Git content không đổi.

## Kiểm chứng thật — 17/12/2026

[Raw report](issue215-http-smoke-20261217.json) có samples, response và 22 file hashes.
Runner: [`scripts/verify_rrf_api.py`](../../scripts/verify_rrf_api.py).

| Hạng mục | Kết quả |
|---|---|
| Models | CLIP `3d74acf9...` và E5 `614241f6...`, nạp offline từ cache đúng revision. |
| Index/data | Hai bản sao Qdrant local từ ZIP bàn giao; metadata 200 asset từ pinned source vào DB test riêng. |
| HTTP | Uvicorn loopback, POST thật, không dùng TestClient/fixture retrieval. |
| Latency | 20 request tuần tự, 4 query viết tay lặp 5 lần, limit12; p50 **1044,19 ms**, p95 **1159,16 ms**, min871,42/max1232,69 ms. |
| Startup/first HTTP | Nạp model + warmup **8989,90 ms**; request HTTP đầu tiên **1517,06 ms**, tách khỏi 20 mẫu. |
| Chức năng | Phân trang sau fusion, license filter, không có kết quả và trang ngoài phạm vi đạt; IDs/rank/total/versions/score_type hợp lệ. |
| DB | Migration/check đạt; **26 events** commit, đối chiếu IDs trang và provenance hai nguồn khớp response. |
| Lỗi | 400 validation; DB CHECK cố ý từ chối → 500, rollback và request sau phục hồi; đóng adapter → 503, không event/fallback. |
| Lifecycle | Pool checked-out **0**; server/clients đóng, schema test runner tạo được xóa sau lượt. |
| Bảo toàn | Hash toàn bộ pins/reference storage trước/sau khớp; chỉ query các bản sao runtime. |

Môi trường: Windows11 build26300, Intel64 Family6 Model141 Stepping1,
Python3.13.7, PyTorch2.8.0+cpu, **2 threads**, PostgreSQL17 Docker, Qdrant local.
Lượt này có backend regression chạy đồng thời trên laptop; số đo mô tả điều
kiện đó, không phải máy idle, concurrency/load test hoặc xác nhận SLA.
Không chạy lại benchmark chất lượng/held-out để tune config.

Hai ZIP đã kiểm SHA toàn gói và từng member:

- Inputs: `289b3b9b0851a92a14ee2181257e794cf5b8fe757b3e4cdd9b4675c6e015e371`.
- Storage: `9bf6cfa67179387e249d9089af54e66564de81b201f9f60f4238a1b387235ee4`.

[`prepare_rrf_api_inputs.py`](../../scripts/prepare_rrf_api_inputs.py) đã chạy
thành công, khôi phục 22 pinned files và tạo hai bản sao storage riêng.
E5 cache đã bổ sung từ nguồn Hugging Face chính thức đúng revision; thời gian
tải không nằm trong latency. Runtime/runner nạp `local_files_only=True`.

## Tests fixtures/PostgreSQL

[Tóm tắt tests và hashes source](issue215-checks-20261217.json) ghi các lượt
kiểm riêng, không gộp kết quả trùng nhau hoặc coi local tests là CI.

- 32 tests CLIP text/image API/runtime cũ đạt.
- 18 tests API RRF + search events + text stack với PostgreSQL đạt ở lượt đầu.
- 17 tests RRF/migration/database đạt sau bổ sung kiểm ví dụ Swagger và
  upgrade/downgrade giữ event cũ. Không cộng các lượt thành số test duy nhất.
- Regression rộng cuối: **1583 passed, 0 skipped**, 312,94 giây:
  `python -m pytest tests/unit tests/integration -q --maxfail=1`, với
  `TEST_DATABASE_URL` test riêng; không export `DATABASE_URL` cho unit tests.
- Sau đó bổ sung test shutdown chờ request đang chạy; chạy lại file
  `tests/unit/test_rrf_api.py`: **9 passed**, 11,39 giây, gồm PostgreSQL thật.
  Không cộng các lượt trùng nhau thành tổng tests.
- Export OpenAPI đạt; bốn profile cũ không có diff. `git diff --check` đạt;
  các liên kết local trong hai tài liệu A3 tồn tại. Script chuẩn bị inputs chạy
  lại trên output mới đạt, từ chối output cũ và giữ receipt nguyên trạng.

Lượt rộng đầu dừng vì query raw bị CRLF. Sau khôi phục pin, lượt kế tiếp đạt
653 tests trước khi dừng ở 3 tests image API: launcher vô tình export cả
`DATABASE_URL`, khiến startup tạo engine trong tests đang giả định không có
config DB. Đã sửa launcher chỉ truyền `TEST_DATABASE_URL`; không sửa hành vi
sản phẩm hoặc giảm kiểm tra để né lỗi. Các lượt dừng này không được ghi là pass.

## Đầu ra bàn giao và phần còn lại

- [Runbook/contract D2](../guides/issue215-text-rrf-api.md),
  [OpenAPI RRF](../openapi-text-rrf.json), Swagger example hợp lệ, DTO và
  migration0005. Các profile OpenAPI CLIP/image/mock/feedback cũ không đổi.
- Duy tiếp nhận contract cho D2; Khuê tiếp nhận tests/bằng chứng. Đầu vào Chi
  đã đủ, không yêu cầu cung cấp/xác nhận lại artifact.
- Còn push, PR vào develop, CI và review khác tác giả theo quy trình.
  Chưa bật RRF default UI/deploy; chưa làm snapshot1000 hoặc image RRF.
