# A4 #221 — kiểm chứng CLIP threshold API

## Source và phạm vi

- Base develop: `9f04f5c`; nhánh `feat/221-clip-query-threshold`.
- Core implementation: `12c412a` — config mặc định tắt, DTO CLIP bổ sung,
  identity-aware adapter, query-level decision và provenance persistence.
- `3c9aef5` tách riêng Swagger example A4 khỏi example baseline W3; không đổi
  thuật toán/decision hoặc response A4 đã đo trong smoke trước đó.
- C4 decision `issue209-c4-threshold-validation-v1` giữ nguyên. Không sửa
  retrieval/embedding implementation, frozen inputs/index/config, candidate1000,
  ngưỡng, benchmark hoặc tag v1.0.0.
- Tái sử dụng migration0005; không migration/dependencies mới. Đây là triển khai
  local chưa push/PR/CI/review/merge, không tự bật shared runtime.

## Kiểm chứng HTTP/model/DB thật — 18/12/2026

Runner: [`scripts/verify_clip_threshold_api.py`](../../scripts/verify_clip_threshold_api.py).
[Raw report](issue221-http-smoke-20261218.json) chứa request/decision/event IDs,
response examples và hashes reference trước/sau. Private runtime nằm ngoài Git.

| Hạng mục | Kết quả |
|---|---|
| Môi trường | Windows11, Python3.13.7, PyTorch2.8.0+cpu/2 threads, PostgreSQL17 Docker riêng, Uvicorn loopback. |
| Model/index | CLIP đúng revision `3d74acf9...`, nạp offline một lần; pinned200/private Qdrant copy, dùng CLIPTextSource của Chi. Không E5 hoặc rebuild/download model. |
| Accepted | `wooden chair`, declared en, top1 **0.33530337780694486**, giữ ranking. |
| Rejected | `quantum particle collision detector`, declared en, top1 **0.2588403967659146**, results=[], total/pages0. |
| Phân trang | Page2 dùng cùng top1 toàn query, không dùng score đầu trang. |
| Ngoài scope | Không khai báo ngôn ngữ, declared vi và filters khác{} đều not_applied. |
| Empty ngoài scope | Filter category không tồn tại: not_applied + ranking rỗng, không giả threshold rejection. |
| Disabled | Cùng query trước đó bị rejected, khi flagfalse thì not_applied/disabled và total200. |
| Errors | 400 query sai; DB CHECK cố ý từ chối →500/rollback; request sau phục hồi; đóng adapter →503, không fallback/event thành công. |
| Persistence | **9 events** durable, decisions và IDs trang khớp response, pool checked-out0. |
| Cleanup/bảo toàn | Server/clients đóng, chỉ xóa schema test runner tạo; hashes toàn bộ pins/reference bytes giữ nguyên. |

Hai query English viết tay chỉ là smoke vận hành, không đánh giá lại C4 hoặc
chọn ngưỡng theo scores. `0.26` đã cố định trước lượt này. Query Vietnamese
chỉ kiểm nhánh not_applied, không đo chất lượng tiếng Việt. Caller language là
khai báo, không phải kết quả tự nhận diện. Eligible-empty và giá trị biên dùng
fixtures; không phá index200 thật để tạo case rỗng.

Lượt này có regression backend chạy cùng laptop; không dùng duration smoke
làm p50/p95 hoặc kết luận quality/SLA. Mỗi request trả thành công đã đối chiếu
event từ session DB khác, không chỉ kiểm response.

## Tests và contract

- Policy/DTO fixtures: **29 passed**. Bao gồm full precision dưới/bằng/trên
  ngưỡng, scope, identity mismatch ở nhiều thành phần, thiếu identity, nullable
  decision và chặn override policy từ request.
- API/DB/regression tập trung: **78 passed**, 58,53 giây; gồm tests mới và
  CLIP/image/RRF API cùng PostgreSQL thật, transaction/rollback/session.
- Frontend contract hiện có: **156 passed**, hai files
  `contract.test.ts`, `live-contract.test.ts`; không thay source/UI D3.
- Export OpenAPI đạt. Text CLIP trong ba profile service bổ sung DTO mới;
  profile mock và RRF giữ nguyên. Image runtime response/DTO giữ nguyên;
  tách ví dụ image khỏi trường threshold của ví dụ CLIP dùng chung.
- Regression backend cuối: **1623 passed, 0 skipped**, 316,33 giây:
  `python -m pytest tests/unit tests/integration -q --maxfail=1`, với
  TEST_DATABASE_URL trỏ DB test riêng; không export DATABASE_URL cho unit tests.
- Regression explanation/text/image sau tách example: **55 passed**, 2,69 giây.
- `git diff --check`, Python compile runner và kiểm liên kết local đạt.
  Runner từ chối work-root/output nằm trong pins tree trước khi nạp model.
  [Tóm tắt kiểm tra](issue221-checks-20261218.json) ghi các lượt riêng và hashes source.

Lượt regression chọn lọc đầu có một assertion còn kỳ vọng tên schema W3
`LiveTextSearchResponse`; đã sửa thành schema CLIP mới có decision và chạy lại
trong nhóm78 tests đạt. Không bỏ kiểm tra hoặc sửa thuật toán để né lỗi.
Một lượt toàn bộ dừng sau 1.201 tests đạt do test explanation dùng example baseline
bị thêm field A4. Đã sửa bằng cách giữ nguyên EXAMPLE cũ và tạo CLIP_EXAMPLE
riêng, không nới validator hoặc bỏ test. Lượt dừng đó không được ghi là pass.
Không cộng các lượt overlapping thành một tổng tests.

## Bàn giao

[Contract/runbook D3](../guides/issue221-clip-threshold-api.md) mô tả request,
DTO, reasons, pagination, event lifecycle, errors, config và lệnh tái lập.
@nvndy27 tiếp nhận để triển khai D3; @doanminhkhue25 review tests/bằng chứng.
C4 của @LLC536 đã đủ, không yêu cầu xác nhận hoặc chạy lại benchmark.

Phần còn lại là push/PR vào develop, CI và review khác tác giả. D3 hoàn thành
không phải điều kiện nghiệm thu A4. Chưa bật threshold trên web/demo hoặc
áp vào RRF/image/filters khác/tiếng Việt/snapshot1000.
