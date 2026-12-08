# Kiểm tra release PR và main — W8 / Issue #168

Ba workflow kiểm thử dùng lại các job hiện có cho PR vào `develop`/`main`,
`push` vào `main` và `workflow_dispatch`. `branch-policy` chỉ kiểm PR.
`run-name` ghi event, ref và `github.sha` để phân biệt candidate của PR với
commit đã vào `main`; checkout giữ mặc định của `actions/checkout`.
Không tạo pipeline phát hành, đổi quyền token hoặc chạy model/benchmark mới.

## Bảng kiểm tra

| Workflow / check name | PR nhiệm vụ → develop | Release PR develop → main | main sau merge / chạy lại | Nội dung |
|---|---|---|---|---|
| CI / `Backend tests and health smoke` | Có | Có | push main hoặc dispatch | Backend + PostgreSQL test, checksum frozen W6, evaluation regression, `/healthz` |
| CI / `Frontend checks` | Có | Có | push main hoặc dispatch | Lint, typecheck, unit/component, build |
| Frontend and API contract / `frontend` | Có | Có | push main hoặc dispatch | Lint/typecheck/coverage/build và Playwright desktop/mobile dùng fixture/mock |
| Frontend and API contract / `api-contract` | Có | Có | push main hoặc dispatch | Backend cùng checkout, HTTP contract fixture, asset UI/PostgreSQL test |
| Docker stack smoke / `Clean Docker infrastructure and repeat startup` | Có | Có | push main hoặc dispatch | Build/start stack mới, migrations/UI/proxy/DB/Qdrant và repeat startup |
| Branch policy / `branch-policy` | Kiểm tên nhánh nhiệm vụ | Chỉ cho develop cùng repo vào main | N/A: không có PR | Quy tắc nhánh hiện có, giữ nguyên |

Các tên job/check được giữ nguyên để không làm lệch cấu hình required checks.
Không có path filter: thay đổi chỉ ở docs/workflow vẫn cần các kiểm tra trên.
Push nhánh nhiệm vụ hoặc `develop` không tạo thêm lượt CI push trùng với PR.

## Required checks thực tế

Đã đọc trực tiếp giao diện GitHub Rulesets ngày **02/12/2026**:

| Nhánh | Ruleset | Trạng thái | Required status checks hiển thị | Required approvals hiển thị |
|---|---|---|---|---|
| develop | [25145651](https://github.com/Q-Anh2610/SE2026-T03/rules/25145651) | Active | `branch-policy` (GitHub Actions) | 0 |
| main | [25145218](https://github.com/Q-Anh2610/SE2026-T03/rules/25145218) | Active | `branch-policy` (GitHub Actions) | 0 |

Cả hai ruleset hiển thị Require a pull request, Restrict deletions và Block
force pushes. Đây là snapshot quan sát, cần mở lại ruleset trước phát hành.
Trang Settings/branches trả 404 trong phiên này; các giá trị trên đọc từ
trang Rulesets và phần Show additional settings của từng ruleset.

Hiện danh sách required checks quan sát được chỉ có `branch-policy`.
Không suy rằng các job kiểm thử đã được GitHub bắt buộc chỉ vì workflow tồn tại.
Quỳnh Anh cần phối hợp xác nhận/cấu hình các check ở bảng trên nếu muốn GitHub
bắt buộc toàn bộ; thay đổi cấu hình repository là việc riêng ngoài #168.
Quy trình nhóm vẫn yêu cầu CI đạt, một reviewer khác tác giả approve và xử lý
trao đổi chặn trước merge, dù giao diện hiện hiển thị Required approvals = 0.

## Kiểm chứng thay đổi CI và release PR

1. Mở PR nhiệm vụ #168 vào `develop` sau khi được giao commit/push/mở PR.
   Trên HEAD mới nhất, đợi đủ sáu check trong bảng; ghi kết quả thật và run URL.
   Local lint/YAML chỉ kiểm cấu hình, không thay bằng chứng Actions.
2. Khi chọn candidate trong nhiệm vụ phát hành, ghi SHA đầy đủ của head `develop`
   và base `main`, PR URL, merge candidate SHA cùng các run/check URL.
   Release PR phải là `develop → main` của chính repository.
3. PR chạy theo `pull_request`: mặc định `github.ref` là
   `refs/pull/<number>/merge`, `github.sha` và checkout là merge candidate.
   SHA này khác head `develop` và khác merge commit main sau phát hành.
   Run API `head_sha` của PR không thay được bằng chứng SHA checkout;
   đối chiếu cả `run-name` và bước Checkout của từng job.
4. Kiểm tất cả job đạt trên candidate hiện tại. Khi head/base thay đổi,
   kiểm tra candidate/lượt chạy mới và CI theo quy trình; không dùng run cũ
   hoặc một check `branch-policy` xanh để xác nhận toàn bộ CI.

Phần triển khai #168 không yêu cầu mở release PR thật. Kết quả release PR thật
chỉ ghi sau khi candidate đã được nghiệm thu và người được giao mở PR.

## Kiểm đúng SHA main sau merge

Sau merge được giao, `push` vào `main` tự kích hoạt **ba** workflow kiểm thử.
Không cần workflow điều phối hoặc push trực tiếp vào nhánh chung.

1. Ghi SHA merge commit từ release PR và commit thực tế trên `main`.
   Kiểm ref remote bằng `rtk proxy git ls-remote origin refs/heads/main`.
2. Trong Actions, mở ba workflow, chọn run có event **push**, branch **main**
   và SHA đúng commit cần kiểm. Tên run chứa `push`, `main` và SHA đầy đủ.
3. Đối chiếu SHA trong run/Checkout; ghi run URL, run ID/attempt, tên từng job
   và conclusion. Cần đủ năm job kiểm thử; `branch-policy` không chạy trên push.
   Run `pending`, `skipped`, `cancelled`, thiếu job hoặc thất bại chưa đạt gate.
4. Nếu `main` đã tiến thêm, giữ bằng chứng gắn với SHA đã ghi. Muốn xác nhận
   main hiện tại phải kiểm các run của SHA mới; không gán run cũ cho SHA mới.

Khi có GitHub CLI đã đăng nhập, có thể đọc metadata/kết quả mà không tải logs:

```powershell
rtk proxy gh run list --repo Q-Anh2610/SE2026-T03 --branch main --event push --limit 20 --json databaseId,workflowName,headBranch,headSha,status,conclusion,url
```

Với run ID thật, dùng `gh run view <run-id> --repo Q-Anh2610/SE2026-T03
--json databaseId,attempt,event,headBranch,headSha,status,conclusion,url,jobs`
(qua `rtk proxy`) để đọc check names và kết quả từng job.
Với push/dispatch trên main, `headSha` phải khớp SHA main cần nghiệm thu.

## Chạy lại

- Run thất bại do môi trường: dùng **Re-run all jobs** trên đúng run, ghi attempt
  mới và kết quả. Re-run giữ SHA/ref gốc; không chứng minh main mới hơn đã đạt.
- Cần lượt mới trên main hiện tại: Actions → chọn workflow → **Run workflow**
  → chọn branch **main**, chạy lần lượt cả ba workflow. Kiểm SHA của từng run;
  main có thể đổi giữa các lần bấm, không gộp ba SHA khác nhau thành một gate.
- CLI tương đương (chỉ chạy khi đã được giao kiểm main):

```powershell
rtk proxy gh workflow run ci.yml --repo Q-Anh2610/SE2026-T03 --ref main
rtk proxy gh workflow run frontend-contract.yml --repo Q-Anh2610/SE2026-T03 --ref main
rtk proxy gh workflow run docker-stack.yml --repo Q-Anh2610/SE2026-T03 --ref main
```

Dispatch chỉ có sau khi phiên bản workflow hỗ trợ nó đã có trên default branch
`main`. Lượt dispatch trên nhánh nhiệm vụ/develop hoặc SHA khác không nghiệm thu
main. Muốn kiểm lại commit main cũ, re-run run gốc của commit đó.

## Phạm vi bằng chứng và bàn giao

CI nhanh giữ fixtures/mock, DB test và Docker infrastructure như trước;
Playwright contract không nạp CLIP/E5 hoặc index dữ liệu thật. Docker mặc định
search/feedback mock. Không bật `test:semantic`, `test:stack`, tải model/dataset
hoặc benchmark held-out cho mọi PR.
Semantic E2E/model smoke trên release candidate thuộc [#169](https://github.com/Q-Anh2610/SE2026-T03/issues/169);
kiểm main và bàn giao thuộc [#170](https://github.com/Q-Anh2610/SE2026-T03/issues/170).
Xem [readiness W7/W8](../release/w7-integration-readiness.md),
[Docker runbook](docker-clean-setup-w7.md) và [E2E W7](e2e-search-w7.md).

Mỗi bản ghi bàn giao cần: PR/commit URL, head/base/candidate hoặc main SHA,
workflow/event/ref, run URL/ID/attempt, check names + conclusions, thời điểm,
người kiểm và giới hạn. Chỉ lưu thông tin cần thiết; không đính `.env`, credentials
hoặc raw trace nhạy cảm. Lượt PR không thay lượt main, CI không thay review.
Trạng thái local/Actions của chính #168 ở [bằng chứng triển khai](../evidence/issue168-release-ci.md).
