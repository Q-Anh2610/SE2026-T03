# Bằng chứng triển khai CI release W8 — #168

Ngày kiểm: **02/12/2026**. Nhánh `chore/168-release-ci`, base
`182f22f09d8d15d2bd20b196a52a41e4a42a3da6` từ `origin/develop` sau fetch.
Đã công bố commit triển khai `ff670748e606896dec2c36db18f97ee2467ef052`
và mở [PR #171](https://github.com/Q-Anh2610/SE2026-T03/pull/171) vào `develop`.
Kiểm local và Actions được ghi tách biệt; chưa có release PR hoặc kiểm main.

## Thay đổi

- `frontend-contract.yml`: PR vào `main` cũng chạy như PR vào `develop`.
- Ba workflow CI/frontend-contract/Docker: thêm `push` chỉ cho `main`;
  CI thêm dispatch để cả ba có thể chạy lại thủ công.
- Tên run ghi event/ref/SHA. Không đổi tên job, permissions, service, steps,
  test commands, checksum frozen hoặc branch policy.
- [Runbook](../guides/release-ci-w8.md) có bảng PR/release/main, kết quả đọc
  ruleset và hướng dẫn xác minh SHA/chạy lại; readiness W8 liên kết runbook.

## Cấu hình GitHub đã quan sát

Đọc trực tiếp cả hai trang, mở phần chi tiết status checks và PR review:

- [develop ruleset 25145651](https://github.com/Q-Anh2610/SE2026-T03/rules/25145651):
  Active, include `develop`, required check `branch-policy` (GitHub Actions),
  Required approvals = 0.
- [main ruleset 25145218](https://github.com/Q-Anh2610/SE2026-T03/rules/25145218):
  Active, include `main`, required check `branch-policy` (GitHub Actions),
  Required approvals = 0.

Các job kiểm thử khác chưa hiển thị trong required checks quan sát được.
Không sửa ruleset. Quỳnh Anh phối hợp cấu hình riêng; quy trình review của nhóm
vẫn áp dụng. Không kết luận trạng thái của mọi cờ trong Additional settings
chỉ từ tên/description của cờ.

Tên năm job kiểm thử đã được đối chiếu với [Checks của PR #154](https://github.com/Q-Anh2610/SE2026-T03/pull/154/checks)
(head `659522a`). Đây là tham chiếu lịch sử cho tên check, không phải bằng chứng
Actions của thay đổi #168.

## Kiểm chứng local

1. `actionlint` **1.7.12**, bốn file workflow: exit 0, không có lỗi.
   Tải Windows amd64 từ `rhysd/actionlint` chính thức vào thư mục tạm;
   archive SHA-256 khớp checksum phát hành:
   `6e7241b51e6817ea6a047693d8e6fed13b31819c9a0dd6c5a726e1592d22f6e9`.
   Lệnh: `actionlint -no-color -shellcheck= -pyflakes=` kèm đường dẫn bốn file
   `.github/workflows/{ci,frontend-contract,docker-stack,branch-policy}.yml`,
   gọi qua `rtk proxy`. Không có shellcheck/pyflakes trên máy;
   kiểm này xác minh YAML/schema/expressions của Actions, không chạy job.
2. Validator local bằng Node + `js-yaml` có sẵn: **21/21** trường hợp event/ref
   đạt (PR develop/main/nhánh khác; push main/develop/nhánh nhiệm vụ; dispatch).
   Toàn bộ jobs/steps/check names/permissions của ba workflow giống base;
   branch-policy giữ nguyên. Năm liên kết tài liệu tương đối tồn tại.
   Validator dùng trong thư mục tạm, không thêm dependency/script vào sản phẩm.
3. `rtk proxy git diff --check`: exit 0.
4. VS Code Problems cho ba workflow sửa: không có lỗi.

Các bước runtime được kích hoạt bằng Actions khi mở PR, tách khỏi kiểm local.

## Bằng chứng công bố và lượt Actions đầu

PR head `ff670748e606896dec2c36db18f97ee2467ef052`, base develop
`182f22f09d8d15d2bd20b196a52a41e4a42a3da6`.
Tên run CI ghi merge candidate `485bf3259f788ac4c3f3f9273c8b83bac9e8b29a`,
event `pull_request`, ref `171/merge`; đây không phải SHA main.

| Workflow / attempt 1 | Check names | Trạng thái tại lúc ghi bản công bố |
|---|---|---|
| [CI 46902927455](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/46902927455) | Backend tests and health smoke; Frontend checks | Đã kích hoạt, đang chạy; chưa kết luận CI đạt |
| [Frontend and API contract 46902927209](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/46902927209) | frontend; api-contract | Đã kích hoạt; chưa ghi nhận kết luận |
| [Docker stack smoke 46902927325](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/46902927325) | Clean Docker infrastructure and repeat startup | Đã kích hoạt; chưa ghi nhận kết luận |
| [Branch policy 46902927251](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/46902927251) | branch-policy | Đã kích hoạt; chưa ghi nhận kết luận |

Commit cập nhật tài liệu này tạo HEAD và lượt CI mới. Kết quả cuối cùng,
run URLs và SHA của HEAD mới nhất được cập nhật trong mô tả
[PR #171](https://github.com/Q-Anh2610/SE2026-T03/pull/171)
và checklist [Issue #168](https://github.com/Q-Anh2610/SE2026-T03/issues/168).
Không dùng lượt đầu hoặc test local để tự tích CI của HEAD mới.

## Những bằng chứng còn chờ

| Bước | SHA / Actions URL / check names / kết quả |
|---|---|
| PR nhiệm vụ #168 | PR #171 đã mở; đợi đủ sáu check trên HEAD mới nhất và ghi kết quả thực tế trên PR/Issue |
| Release PR develop → main | Chưa thực hiện; kiểm trong bước phát hành, không cần mở release PR để kiểm phần triển khai #168 |
| main sau merge | Chưa thực hiện; cần run push/dispatch của ba workflow, năm job kiểm thử trên cùng SHA main |
| Review/tích hợp | Chưa có approval/merge cho thay đổi này; không tự tích checklist Issue |

Refs [#168](https://github.com/Q-Anh2610/SE2026-T03/issues/168).
Semantic E2E/model smoke thuộc #169, main/bàn giao thuộc #170;
CI fixture và Docker infrastructure không thay thế các bước đó.
