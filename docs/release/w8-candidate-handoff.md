# Chuẩn bị chốt candidate cho #169 — #174

Ngày 05/12/2026, Quỳnh Anh/Codex hỗ trợ; nhánh `docs/174-candidate-readiness`.
Đây là hồ sơ preflight và phần bổ sung trước khi chốt SHA, không là nghiệm thu
candidate/main/release. Không mở release PR, push vào develop/main hoặc tạo tag.

## 1. Yêu cầu Khuê đang chờ

[Yêu cầu tại #169](https://github.com/Q-Anh2610/SE2026-T03/issues/169#issuecomment-7373333009):
người điều phối xác nhận **SHA develop đầy đủ**, danh sách PR thuộc bản nộp/
phần còn chờ, CI đúng source và blockers. Sau đó Khuê dựng stack cô lập, kiểm
UI desktop/mobile, text-first/image-first sau restart riêng và audit DB/Qdrant.
Comment tiếp nhận trước đây chưa phải xác nhận SHA candidate cuối.

## 2. Source và phạm vi tích hợp đã kiểm

Develop đã kéo về máy tại:
`fa2c4598a52d72cd345e766815badcd8cc1ab8ca`.
Đây là **base dự kiến**, chưa tự gọi là SHA cuối bao gồm bản sửa tài liệu local này.

| Phần W8 | PR / commit tích hợp |
|---|---|
| CI release | [#171](https://github.com/Q-Anh2610/SE2026-T03/pull/171), `f0b9962e9288bb6762d96522fbfba8d9cb183d29` |
| Evaluation tổng hợp | [#176](https://github.com/Q-Anh2610/SE2026-T03/pull/176), `d8947c0032f3945029552cb7d72eea5415ad8976` |
| Dataset card/ingestion W8 | [#179](https://github.com/Q-Anh2610/SE2026-T03/pull/179), `72a86f0` |
| SRS/architecture | [#175](https://github.com/Q-Anh2610/SE2026-T03/pull/175), `de7a7f356825f5a8e58a7b1bd7a1c66bf2d92f34` |
| Tổng hợp đóng góp | [#178](https://github.com/Q-Anh2610/SE2026-T03/pull/178), `7171843` |
| UI bản nộp | [#181](https://github.com/Q-Anh2610/SE2026-T03/pull/181), `fa2c4598a52d72cd345e766815badcd8cc1ab8ca` |

Base kế thừa API/DB/retrieval, Docker/E2E/performance và rebuild W7 ở
[readiness W7](w7-integration-readiness.md). Không tự bật RRF API, đổi dataset/
model/index hoặc benchmark. Candidate #169 dùng inputs/bindings đúng bàn giao;
sample5 và snapshot354 không tự thay candidate200.

Phần bổ sung trên nhánh #174 chỉ sửa tài liệu: liên kết #167 tại SRS FR-11/
mục 7–8, kiến trúc mục 7 và evidence lịch sử; ghi đóng góp timing `830189e` của
Chi, xác nhận theo người và các bàn giao #176/#179/#181. Các báo cáo gốc giữ
source riêng. Nhánh cần review/tích hợp bằng PR trước khi dùng SHA develop
**bao gồm** phần bổ sung đó; không lấy SHA feature branch thay SHA develop.

## 3. Kiểm chứng local vừa chạy

Source code kiểm là base `fa2c459`; phần frozen/archive dùng detached checkout
sạch với `core.autocrlf=false` và byte policy của repo. Frontend dùng checkout
nhánh #174 từ cùng base, dependencies hiện có; trong lúc chạy chỉ sửa docs,
không đổi runtime/lockfile. Không cài hoặc tải model/dataset mới.

| Lệnh từ repo root (frontend chạy tại frontend/) | Kết quả |
|---|---|
| `rtk proxy npm.cmd run typecheck` | Exit 0 |
| `rtk proxy npm.cmd run lint` | Exit 0 |
| `rtk proxy npm.cmd run test:coverage` | **616 passed**, exit 0; statements 99.45%, branches 98.17%, functions 99.63%, lines 100% |
| `rtk proxy npm.cmd run build` | Exit 0 |
| `rtk proxy npm.cmd exec -- playwright test` | **52 passed**, 0 skipped/unexpected/flaky, retries=0; 106.085 s; Chrome desktop/mobile với fixtures/HTTP interception |
| `python -X utf8 -B scripts/verify_issue114_frozen_config.py --repo . --expected-sha256 1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5` | Exit 0 trên checkout sạch, chỉ tracked pins |
| `python -X utf8 -B scripts/verify_issue167_evaluation_archives.py --repo . --output <output-mới-ngoài-Git>` | Exit 0; raw/qrels/report 54 queries và accounting 178 calls khớp, **66 protected files** không đổi raw bytes |

Lượt `20261205-59740907`: 16:53:32–16:57:10 UTC ngày 05/12
(23:53–23:57 Asia/Bangkok). Raw logs/summary/audit tại
`data/processed/issue174/20261205-59740907/`, ngoài Git. Kết quả cũ ở
`frontend/test-results` và `coverage` được chuyển vào thư mục `*-before` của
lượt mới trước khi chạy, không xóa bằng chứng cũ. Worktree sạch không dirty
trước/sau, đã remove thành công; không khởi động/dọn Docker project dùng chung.
[Evidence gọn](../evidence/issue174-preflight-20261205.json) giữ scope/checks và hashes.

Không chạy pytest backend mới, PostgreSQL integration, Docker, model inference,
semantic `test:stack` hoặc benchmark ở lượt này. Backend không đổi sau các PR
đã dẫn; các bằng chứng đó là CI/owner reports riêng. 52 E2E fixture không thay
20 ca stack thật của Khuê hoặc demo trực tiếp API/DB của Quỳnh Anh.

## 4. CI: source đã có bằng chứng và khoảng trống SHA

API Actions được kiểm cho `fa2c459` với events pull_request/push/workflow_dispatch:
**chưa có run trực tiếp** tại lần đọc. Workflow hiện không chạy push develop;
default branch main mới có branch-policy, chưa chứa ba workflows kiểm thử.
Chưa có GitHub CLI trên máy. Không merge/push main chỉ để làm xuất hiện CI.

Các run PR #181 sau đều **success**, các job/steps đã được đọc qua connector:

| Run | Job thành công |
|---|---|
| [CI 47539387137](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/47539387137) | Frontend checks; Backend tests and health smoke |
| [Frontend/API 47539387233](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/47539387233) | frontend; api-contract |
| [Docker 47539387130](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/47539387130) | Clean Docker infrastructure and repeat startup |

Run-name ghi checkout `refs/pull/181/merge`, SHA
`4c560e55236c9dafa213a2c204a06b852ba1ac11`; head PR là
`d2975c6a605d5ad3feaf069c5433d61cbff35bde`. Đã fetch đúng object để so:

```text
git rev-parse fa2c4598a52d72cd345e766815badcd8cc1ab8ca^{tree}
git rev-parse 4c560e55236c9dafa213a2c204a06b852ba1ac11^{tree}
83d37dcd9d69e87d7c26448bfec75bf1f0973ebd
83d37dcd9d69e87d7c26448bfec75bf1f0973ebd
```

Nội dung toàn tree trùng là bằng chứng đối chiếu source mạnh hơn chỉ cùng tên
nhánh; **không đổi run thành CI trực tiếp trên SHA fa2c459**. Bản sửa docs mới
làm tree khác và cần checks của PR bổ sung. Nếu gate #169 yêu cầu Actions run
gắn chính xác SHA develop, phối hợp Khuê về cơ chế chạy/xác minh phù hợp;
không tự tích gate đó từ tests local. [Runbook CI](../guides/release-ci-w8.md)
phân biệt head, merge candidate và main sau merge.

## 5. Các bước còn lại để gửi xác nhận cuối

1. Đẩy/mở PR nhánh #174 khi được giao, nhận checks và review cho phần docs bổ sung;
   người có quyền merge vào develop. Không tự approve/merge trong lượt chuẩn bị.
2. Fetch và ghi **SHA develop sau tích hợp**, PR list, thay đổi so với base đã
   kiểm. Docs-only không tự biến thành lượt runtime/E2E mới; kiểm lại links và
   CI/source tương ứng, ghi rõ phần kế thừa và khoảng trống còn lại.
3. Gửi xác nhận SHA/phạm vi/CI tại #169 hoặc #174 khi đã quyết định, không chỉ
   comment “đã tiếp nhận”. Người điều phối xác định rõ phần hoãn ngoài đợt.
4. Khuê thực hiện nghiệm thu semantic stack #169, tách startup/text-first/
   image-first, UI/DB/index audit và config/versions. Có lỗi thì giữ repro và
   chọn regression sau sửa; không thay model/timeout để che lỗi.
5. Chỉ sau candidate đạt mới mở release PR develop → main; #170 kiểm SHA main
   sau merge, sau đó mới quyết định tag v1.0.0. Demo/trình bày của các thành viên
   chưa được bằng chứng tự động thay thế, vẫn theo dõi ở #173/#174.

Nhánh local này **chưa được đẩy, chưa là candidate đã công bố tại #169** và
không đóng #169/#174. Comment/handoff cuối phải thay bằng SHA thực tế sau PR,
không copy base dự kiến như thể đã có cả bản sửa đang nằm trên feature branch.
