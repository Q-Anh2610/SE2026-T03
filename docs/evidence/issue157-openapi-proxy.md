# Sửa proxy runtime OpenAPI — Issue #157

Ngày kiểm chứng: 29/11/2026 (UTC+7). [Issue #157](https://github.com/Q-Anh2610/SE2026-T03/issues/157)
tách lỗi A từ [Draft PR #156](https://github.com/Q-Anh2610/SE2026-T03/pull/156)
và [Issue #149](https://github.com/Q-Anh2610/SE2026-T03/issues/149).

Owner chính: **Đoàn Thị Minh Khuê (@doanminhkhue25)** — nginx/Docker.
Phối hợp/review UI: **Nguyễn Văn Duy (@nvndy27)**; đã
[review test, bằng chứng và logic UI](https://github.com/Q-Anh2610/SE2026-T03/issues/157#issuecomment-7243210500),
chưa xác nhận runtime trên bản sửa nginx. Bản sửa ở nhánh `fix/157-openapi-proxy`,
tạo từ `origin/develop` tại `213472bdeff7b6eef9b9f7ac6c54c79099831589`.
Các lượt đo chạy trên source local chưa commit (`dirty=true`).

## Vấn đề và thay đổi

Feedback client đọc schema runtime trước khi POST để kiểm chế độ lưu.
Nginx chỉ proxy `/api/` và `/healthz`, nên `/openapi.json` đi vào SPA fallback:
HTTP 200 nhưng `text/html`, UI báo lỗi và không POST feedback.

- [Nginx](../../frontend/nginx.conf): thêm `location = /openapi.json`
  chuyển nguyên đường dẫn tới `http://backend:8000`.
- [Verifier Docker](../../scripts/verify_docker_stack.ps1): kiểm cả hai origin
  trả JSON OpenAPI 3, nội dung giống nhau, và deep route vẫn trả React root.
  Check này cũng chạy trong workflow Docker smoke hiện có.
- [Runbook Docker](../guides/docker-clean-setup-w7.md): ghi rõ proxy contract runtime.

Không đổi API/schema, client, model/index, dependencies, timeout hoặc retry.

## Kiểm chứng thực tế

Tái sử dụng project local riêng `issue149-w7`, DB/index 200 asset và CLIP offline
đã chuẩn bị cho #149; không seed/rebuild lại hoặc thay frozen config W6.
Frontend production được build lại từ nhánh sửa; backend image/cache/volumes cũ
được dùng lại, source backend mount read-only. Có health probes local giống Compose
chuẩn để chạy verifier. Đây không phải lượt dựng trên máy sạch.

| Kiểm tra | Kết quả |
|---|---|
| Verifier mới với image nginx cũ | Exit 1 đúng tại lỗi OpenAPI không phải JSON; health, migration đã đạt |
| Docker build frontend | Exit 0; build React dùng cache, nginx config mới được copy vào image |
| `nginx -t` trong container mới | Exit 0 |
| Verifier sau rebuild | Exit 0, `infrastructure_verified`; OpenAPI, health, API assets, SPA và Qdrant đạt |
| `/openapi.json` và `/openapi.json?probe=157` qua frontend | 200 `application/json`, SHA256 body khớp backend |
| `/openapi.json/extra` | 200 HTML React; exact route không chiếm prefix của SPA |
| Bộ E2E #149, desktop/mobile | **15 passed / 1 failed / 0 skipped**, retries=0, 73,592 giây |
| Sáu ca OpenAPI + feedback UI | **6/6 đạt**; text/ảnh × desktop/mobile có POST 201 và UI báo đã lưu |
| Audit bằng connection PostgreSQL mới, transaction READ ONLY | `persistence_verified`: 20 search events, 6 receipts (4 UI + 2 API trực tiếp) |
| Qdrant sau test | Đủ 200 IDs/count, cấu hình và payload versions khớp manifest |
| Editor diagnostics và `git diff --check` | Không lỗi |

Audit đối chiếu từng receipt với event/asset/relevance và event versions/results.
DB có sẵn dữ liệu các lượt #149; tổng sau lượt này là 200 assets, 70 search events,
10 feedbacks. Sáu receipts nêu trên chỉ thuộc lượt mới, không phải toàn bộ feedback DB.

Harness lấy từ PR #156 tại `dd714aa739173740cd14eff780ae2582737356d5` vì chưa có
trên develop. Bản copy local chỉ đổi đường dẫn imports/config/output; giữ nguyên
assertions, timeout, retries và input/hash. Không đưa harness #149 vào nhánh sửa này.
Thông tin snapshot/model/máy của input cũ xem
[báo cáo #149 đã pin](https://github.com/Q-Anh2610/SE2026-T03/blob/dd714aa739173740cd14eff780ae2582737356d5/docs/evidence/issue149-w7-search-e2e.md).

[Summary JSON](issue157/proxy-verification.json) ghi kết quả, cases, hashes của source,
report/harness và probe OpenAPI. Raw reports/trace, Compose/env/helper local nằm ở
`data/runtime/issue157/` (ngoài Git). Baseline verifier đã đọc source nginx sửa,
nhưng container vẫn dùng config cũ: hash `dad77615f37588122e308319b02d51d08603ace87622e6b948f25ee4fe5b101f`.
Hash nginx sau sửa ghi trong summary; không dùng hash source mới để mô tả image cũ.
`source_sha256` giữ hash bytes working tree lúc kiểm chứng; `source_git_blob_sha256`
ghi hash blob sau khi Git chuẩn hóa CRLF thành LF lúc stage. Đã đối chiếu nội dung
giữa hai bản chỉ khác line endings, không gán hash Git mới cho lượt đo trước.

## Tái lập và việc còn chờ

Dựng stack riêng theo [runbook Docker](../guides/docker-clean-setup-w7.md), chạy
verifier chuẩn trước/sau rebuild; không cần seed/model cho check proxy:

```powershell
rtk proxy docker compose -p issue157-local -f docker-compose.yml up --build -d --wait --wait-timeout 180
rtk proxy powershell -NoProfile -File scripts/verify_docker_stack.ps1 -ProjectName issue157-local
```

Để tái lập feedback thật, dùng handoff/index riêng đã kiểm chứng và harness từ PR
#156 theo runbook E2E ở commit đã pin; chạy đủ desktop/mobile, sau đó audit receipts
với PostgreSQL. Không thay bằng mock để nghiệm thu feedback thật.

Lượt mới còn **một lỗi**: request ảnh đầu desktop bị hủy (`net::ERR_ABORTED`) sau
khoảng 15 giây. Không thay timeout/retry hay sửa lỗi này trong #157. Quỳnh Anh chủ
trì chẩn đoán cold-start, phối hợp Chi/Duy/Khuê theo bàn giao #149/#156.
Không kết luận toàn bộ #149/M6 đã đạt. Chờ Duy kiểm chứng runtime và tích hợp
theo phân quyền. Trạng thái chia sẻ nhánh, PR, CI và review theo dõi tại Issue #157;
các lượt đo local ở trên không thay thế CI hoặc review của bản được công bố.

## Phản hồi review của Duy

Duy đã rà assertions của các ca text/ảnh, receipt và OpenAPI trong PR #156;
chưa chạy bản sửa vì nhánh còn local và stack đã dừng sau lượt kiểm chứng.
Comment này là review code/evidence, chưa phải approval PR hoặc xác nhận runtime.

Giới hạn coverage được Duy chỉ ra: bốn feedback UI đã kiểm chứng đều dùng nút
**Phù hợp** (`relevance=true`); `relevance=false` chỉ được kiểm bằng API trực tiếp.
Không coi các receipts API này là kiểm thử end-to-end nút **Không phù hợp**.
Nếu mở rộng matrix của #149, thêm ca UI tương ứng trên nhánh E2E; không đưa harness
chưa có trên develop vào nhánh proxy.

Khi stack local này đang chạy, frontend là `http://127.0.0.1:8249`, API là
`http://127.0.0.1:8149`. Đây là loopback trên máy chạy stack, không phải URL dùng
được từ máy khác. Reviewer dùng máy khác cần dựng stack riêng theo runbook và
chuẩn bị handoff/cache hợp lệ; checkout source không tự cung cấp dữ liệu/model.

Các bước kiểm tra UI: mở frontend `/openapi.json`, xác nhận JSON/schema
`LiveFeedbackResponse`; tìm text `wooden chair`, gửi feedback tại một kết quả;
chuyển sang tìm ảnh với ảnh được pin trong `suite-input.json` của lượt #149,
gửi feedback và ghi event/asset/relevance, HTTP 201, trạng thái **Đã lưu đánh giá.**
Nếu gặp timeout ảnh lần đầu, ghi riêng trước khi thử lại; không che lỗi bằng retry
tự động. Xác nhận persistence vẫn cần owner stack audit DB bằng connection mới,
không suy ra chỉ từ thông báo UI.
