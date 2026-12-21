# Chuẩn bị chốt candidate cho #169 — #174

> Cập nhật 16/12/2026 tại A2 #207. v1.0.0 đã phát hành, #169/#170/#173/#174
> đã đóng. Xem [release notes chính thức](v1.0.0.md) và mục 9 cuối file.
> Mục 1–8 giữ các lượt chuẩn bị/kiểm chứng ngày 05–11/12 cùng giới hạn ban đầu.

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

## 6. Tổng hợp hiện hành ngày 10/12/2026

Mục 1–5 giữ nguyên hồ sơ **05/12**, không phải trạng thái release hiện tại.
Phần này tổng hợp Git/GitHub và bằng chứng owner; không chạy lại ứng dụng.
[Bản release notes nháp tại mốc 10/12](https://github.com/Q-Anh2610/SE2026-T03/blob/68383925165f819d5f6a8233d3aab9406e11c5b4/docs/release/v1.0.0-draft.md) và
[snapshot metadata](../evidence/issue174-release-preparation-20261210.json)
ghi phạm vi hiện hành. Chưa có tag/release v1.0.0 tại lần kiểm này.

### Các mốc đã tích hợp

| Mốc | Kết quả và source |
|---|---|
| Bàn giao W8 | #171 CI; #175 SRS/kiến trúc; #176 evaluation; #178 đóng góp; #179 ingestion; #181 UI — đã merge, SHA/URL trong snapshot |
| Candidate | [#182](https://github.com/Q-Anh2610/SE2026-T03/pull/182) chuẩn bị; [#183](https://github.com/Q-Anh2610/SE2026-T03/pull/183) nghiệm thu/sửa selector harness; #186 đồng bộ ancestry; #185 bằng chứng demo API/DB |
| Tiếp nhận candidate | [Quỳnh Anh READY](https://github.com/Q-Anh2610/SE2026-T03/issues/174#issuecomment-7517008322) trên `81c6f7b69feca42e78effd2f6e429459f9da98d8`, cho release PR #184; không phải quyết định tạo tag |
| Release PR | [#184](https://github.com/Q-Anh2610/SE2026-T03/pull/184) đã merge vào main `393c54e147fc0e2e0ab2314e2307cb640bea3e1f`; tree `9b4e67d8c35945c7905f7887c5133bce78c6ead6` trùng candidate 81c6f7b |
| Diagnostics sau kiểm main | [#187](https://github.com/Q-Anh2610/SE2026-T03/pull/187) đã merge vào develop `56fd6fd14568255a05f24081dbc20d3f748ff36e`; tree `518e2caa67c95eb917c6623d38f3e6b6b6b69efd` |

Main hiện tại chưa chứa diagnostics. So main → develop có 10 file +697/-4,
đúng phạm vi #187; không thêm migration/dependency. `main` hiện **chưa là tổ tiên
của develop** sau merge #184; đây là kiểm Git tại snapshot, không phải khẳng định
PR mới đang bị GitHub chặn. Trước release PR tiếp theo cần kiểm lại ancestry/
up-to-date và đồng bộ qua PR nếu cần, giữ merge ancestry theo quy trình nhóm.
Lượt chuẩn bị tài liệu này không thực hiện đồng bộ hay tạo release PR.

### Bảng bằng chứng và phạm vi áp dụng

| Nguồn | Đã có | Giới hạn / còn chờ |
|---|---|---|
| [#169 readiness](issue169-candidate-readiness.md), [tiếp nhận #174](https://github.com/Q-Anh2610/SE2026-T03/issues/174#issuecomment-7517008322) | Candidate đã được nghiệm thu/tiếp nhận, gồm các thay đổi docs/ancestry được đối chiếu | Không thay kiểm main và thay đổi diagnostics sau đó |
| [Khuê kiểm main #170](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7542005768) | Main 393c54e: đầu 19/20; subset 4/4; full xác nhận 20/20, retries=0; audit READ ONLY 26 events/10 receipts, 200 points; 216 file input không đổi | Cùng máy vật lý/cache; không phải máy mới. Image search 503 lần đầu chưa có kết luận nguyên nhân |
| [Demo API/DB](../evidence/issue173-manual-demo.json), PR #185 | Swagger do Quỳnh Anh báo đã chạy; PostgreSQL được đọc độc lập xác nhận 2 events/4 feedbacks | Runtime b0e17b0, không phải 56fd6fd; không tự xác nhận trình bày của 5 thành viên |
| [Diagnostics tác giả](../evidence/issue170-api-diagnostics.md), [DB evidence](../evidence/issue170-api-diagnostics-db.json) | 167 unit; 35 PostgreSQL integration; 34 ca kiểm lại có giao nhau — không cộng thành tổng độc lập | Retrieval/encoder/Qdrant lỗi giả lập; chưa kiểm semantic stack thật trên patch |
| [Chi review #187](https://github.com/Q-Anh2610/SE2026-T03/pull/187#issuecomment-7559985836) | Tương thích interface/timing, 28 unit đạt với fixtures | Chưa kết luận nguyên nhân gốc 503 |
| [Khuê review #187](https://github.com/Q-Anh2610/SE2026-T03/pull/187#issuecomment-7560432092) | 167 tests độc lập đạt; đọc CI backend 1499 passed, gồm 6 PostgreSQL diagnostics cases; kiểm allowlist/privacy/context | Không gọi tests fixtures hoặc Docker health smoke là nghiệm thu CLIP semantic thật |
| [Duy #173](https://github.com/Q-Anh2610/SE2026-T03/issues/173#issuecomment-7590844058) | Xác nhận hàng W8/UI và bàn giao #181; không có UI blocker trong phạm vi review | Không phải lượt UI rerun trên diagnostics/main mới; các xác nhận demo còn lại tiếp tục ở #173 |

Báo cáo #170 giữ lỗi gốc request ID `be5694f1-c506-4379-9dbf-d638755fb475`,
`2026-12-09T05:29:58.097391Z`, `SEARCH_UNAVAILABLE`, `qdrant_count` 7361.502 ms.
Thời gian này không tự chứng minh loại timeout/transport hay nguyên nhân gốc.
ZIP 47 checksums được Khuê bàn giao tại comment #170, SHA-256
`2670f9e3360e13137eb75a599a9985081b6da1a8d206b8c5b8ac6d6b2acb2a60`.
Giữ report đầu và các lượt sau; không đổi timeout/retries hoặc nới assertions để đạt.

### CI đã kiểm, phân biệt head và checkout

| Source | Runs thành công | Ý nghĩa |
|---|---|---|
| Push main `393c54e147fc0e2e0ab2314e2307cb640bea3e1f` | [CI 48071945481](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/48071945481), [Frontend/API 48071946064](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/48071946064), [Docker 48071945645](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/48071945645) | 3 workflows / 5 jobs, đúng main sau #184; chưa chứa #187 |
| PR #187 head `4babb936f776df09f15adcb3aafd0ff4ace5bf3e` | [CI 48360330454](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/48360330454), [Frontend/API 48360331160](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/48360331160), [Docker 48360330301](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/48360330301), [branch-policy 48585417988](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/48585417988) | 6 job contexts đạt; ba workflow kiểm thử checkout PR merge `74ded0792fc98506e6ce1ec88ee507fb9b043b41`, tree trùng develop 56fd6fd |

Không đổi các run PR thành run push develop/main; tài liệu mới trên nhánh #174
cần checks/review của PR riêng. CI thành công không thay kết luận #170.

### Phần cần bổ sung sau

1. **Chi — #170:** điều tra nguyên nhân 503 hoặc bàn giao phương án/tồn đọng có
   bằng chứng, owner và ảnh hưởng. Review compatibility #187 đã hoàn thành;
   không yêu cầu làm lại review đó như thể còn thiếu.
2. **Khuê — #170:** tiếp nhận [SHA develop 56fd6fd đã công bố](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7591980160),
   kiểm stack thật/UI/API/DB với inputs/bindings cố định; ghi SHA, versions,
   kết quả và diagnostics nếu lỗi. Sau tích hợp bổ sung vào main, kiểm đúng
   SHA main và CI tương ứng. Lượt sau không lỗi không tự kết luận đã sửa root cause.
3. **Quỳnh Anh — #174:** tiếp nhận kết luận/đề xuất của Chi/Khuê và ghi quyết
   định blocker; đối chiếu diff/hashes/CI khi candidate đổi. Hoàn thiện release
   notes, bàn giao/review PR tiếp theo và tổng hợp demo cả 5 người tại #173.
4. Chỉ khi gate main/blocker/demo được chấp thuận mới chốt ngày/SHA, tạo
   tag/release v1.0.0. Chưa tích hoàn tất #174 hoặc M7 từ bản nháp này.

Lượt 10/12 chỉ fetch/pull, đối chiếu Git, metadata GitHub, liên kết và JSON;
không khởi động Docker hoặc chạy lại pytest/model/benchmark/E2E.

## 7. Bổ sung kiểm chứng local — hoàn tất 11/12/2026

Đoạn cuối mục 6 mô tả **lượt soạn tài liệu ban đầu**. Theo yêu cầu tiếp theo,
đã chạy stack thật và regression; [report](../evidence/issue174-local-verification-20261211.md)
và [JSON](../evidence/issue174-local-verification-20261211.json) ghi đầy đủ
source e966385, kết quả cuối đạt, các lần thử lỗi và giới hạn binding.

Backend 1499/1499 và evaluation 34/34 đạt trên checkout LF sạch; frontend
616 tests/coverage, typecheck/lint/build đạt. Fixture E2E 52/52 và semantic E2E
20/20 được ghi riêng. Audit READ ONLY kiểm 26 events/10 receipts, đủ 4 UI âm;
walkthrough riêng kiểm 19 HTTP checks và 7 events/4 feedbacks. Chưa có 503 trong
43 POST search quan sát ở lượt stack bổ sung này; không suy lỗi cũ đã sửa.

Gói local giữ cùng source200/previews/model/config nhưng ready/index/collection
mới, khác binding #170. Khuê cần review phạm vi kế thừa hoặc kiểm lại binding
đã chấp thuận nếu cần; Chi vẫn cần phối hợp kết luận/disposition 503. Đã dừng project test và giữ
bằng chứng; chưa phát hành/tag hoặc tự nhận main mới đã được kiểm.

Bổ sung mới nhất: [Chi đã bàn giao lượt trên 56fd6fd](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7593134675)
với ready hash gốc 050ebe41…, 20/20 và audit 26 events/10 receipts. Đã
[review API/DB/source và ZIP 33/33 checksums](../evidence/issue174-chi-handoff-review-20261211.json),
đối chiếu 687 Git tree entries/hash checkout. **Subcheck Chi chạy stack/bàn giao
đã hoàn thành**; không yêu cầu làm lại. Đây là review archive, không phải kết
nối mới tới DB Chi. Khuê còn review/tiếp nhận; Quỳnh Anh chốt disposition lỗi
gốc và theo dõi main/tag. Hai lượt pass chưa được gọi là root cause đã sửa.

### Tổng hợp nguồn demo của cả 5 thành viên

| Người | Bằng chứng đã có để đưa vào hồ sơ | Giới hạn / tiếp nhận |
|---|---|---|
| Quỳnh Anh | [API/DB và thao tác Swagger/SQL #173](../evidence/issue173-api-db-demo.md), [đối chiếu 2 events/4 feedbacks](../evidence/issue173-manual-demo.json) | Thao tác do người dùng báo cáo, SQL được kiểm độc lập; người nhận xác nhận demo còn theo dõi ở #173 |
| Huyền | [Bàn giao ingestion #177, mục 6–8](../reports/issue177/ingestion-handoff-w8.md): PostgreSQL 8 tests; demo tự động retry 5 ca/pipeline 3 ca | Các ca demo nằm trong 222 unit; preview/network/sleep giả lập, không nhận là tải dữ liệu mới hoặc buổi trình bày trực tiếp |
| Chi | [Demo HTTP #161](../guides/issue161-search-demo.md): 3 ca text/image/empty và audit; [xác nhận W1–W8](https://github.com/Q-Anh2610/SE2026-T03/pull/178#issuecomment-7371267056) | Giữ source 281f50b và giới hạn ảnh self-match, không chuyển thành UI/main mới |
| Duy | [Demo UI #180](../guides/frontend-w8-demo.md), [xác nhận dòng W8 tại #173](https://github.com/Q-Anh2610/SE2026-T03/issues/173#issuecomment-7590844058) | Backend local đã chuẩn bị; không thay candidate/main verification |
| Khuê | [Evaluation/reproducibility #167](../guides/evaluation-reproducibility-w8.md), [kiểm main #170](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7542005768) kèm demo số học/archive | Metric demo không chạy retrieval mới; semantic stack có lỗi gốc được giữ riêng; chưa tự nhận Khuê đã xác nhận toàn bảng #173 |

Đã tập hợp các nguồn demo theo từng người. Việc tiếp nhận hồ sơ nhóm, kết luận
blocker #170, CI/review cho các thay đổi tiếp theo và tag/release vẫn là các mục
riêng; không tích M7 chỉ vì đã có bảng tổng hợp hoặc lượt local đạt.

## 8. Quyết định 503 và điều kiện phát hành

Các mục 1–7 giữ hồ sơ theo thời điểm ghi. Trạng thái hiện hành ngày 11/12/2026
được chốt tại [bản ghi known issue 503](issue170-503-known-issue.md):

- Chi đã bàn giao đúng 10 request ảnh tuần tự trên develop 56fd6fd: 10 HTTP 200,
  0 HTTP 5xx, retries=0; đủ request-ID/completion log và 10 event được audit READ ONLY.
  DB 200/28/10 → 200/38/10; không feedback mới. Giữ stack/binding develop trước,
  không recreate/rebuild/reset; không phải collection lịch sử của lỗi main.
- [Khuê đã tiếp nhận gói mới](https://github.com/Q-Anh2610/SE2026-T03/pull/188#issuecomment-7618428945):
  ZIP 66493 bytes, SHA-256 8355c8e1…06d3ca, 45/45 checksum, response–log
  extract–audit/binding nhất quán theo phạm vi review archive. Không kết nối lại
  DB máy Chi hoặc thu lại raw độc lập.
- [Quỳnh Anh đã chốt chấp nhận tồn đọng có điều kiện](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7618557164)
  trong baseline 200. Nguyên nhân/tần suất 503 vẫn chưa biết; giữ ảnh hưởng
  có thể gián đoạn tìm ảnh. Chi retrieval/Qdrant, Quỳnh Anh API/logging/release,
  Khuê kiểm main; đánh giá lại trên SHA main sau tích hợp diagnostics trước tag.
  Nếu 5xx tái hiện: giữ raw/request-ID/category/phase và dừng nghiệm thu để đánh giá,
  không rerun lấy pass hoặc kéo dài budget.

Đã hoàn tất bàn giao protocol, tiếp nhận và quyết định 503; không còn yêu cầu
Chi/Khuê xác nhận lại các phần đó. PR #188 chỉ cần review chính thức, checks trên
commit mới nhất và merge theo quy trình; có thể chuyển Ready for review.
Kiểm main/CI, hồ sơ demo #173 và tag/release thuộc phần phát hành sau tích hợp,
không phải điều kiện phải hoàn thành trước khi merge PR tài liệu #188.
Giữ nguyên các số liệu/provenance của từng lượt; chưa đánh dấu #170/#174 hoặc M7 xong.

## 9. Chốt phát hành và cập nhật sau v1.0.0 — 16/12/2026

| Mốc | Kết quả và nguồn |
|---|---|
| Bản nộp gốc | [v1.0.0](https://github.com/Q-Anh2610/SE2026-T03/releases/tag/v1.0.0), phát hành 11/12/2026 tại `68383925165f819d5f6a8233d3aab9406e11c5b4` sau #189, có asset verification đúng SHA |
| Tiếp nhận main gốc | [Quỳnh Anh tiếp nhận bổ sung sau phát hành](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7627752393), không hồi tố thành review trước tag |
| Bản vá 503 sau phát hành | #191/#192 đã merge, main `7b5e5d6` có bounded count retry. [#170 đã chốt](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7654837892), nguyên nhân hạ tầng vẫn chưa rõ |
| Hồ sơ nhóm | #173/#174/#180 đã đóng. [#177 đã chốt](https://github.com/Q-Anh2610/SE2026-T03/issues/177#issuecomment-7686903866) với giải thích bằng văn bản, không gọi là demo trực tiếp/video |
| Phần tích hợp mới | Main `0d18ab6` sau #200 có cập nhật tiến độ và C2/Model Card. Develop `fd999b2` sau #202 có C3 và đã [bàn giao A3](https://github.com/Q-Anh2610/SE2026-T03/issues/198#issuecomment-7703744468), chưa bật RRF trên HTTP |

[Release notes](v1.0.0.md) là điểm đọc hiện hành. [Tổng kết tuần](../weekly-progress.md)
và [đóng góp](../contributions.md) dẫn đầu ra của từng người theo đúng hình thức.
Việc nộp bản gốc không cần chờ kế hoạch hoàn thiện sau v1.0.0.

Demo laptop dùng [hướng dẫn offline](../guides/offline-demo-v1.md), với dữ liệu,
model cache và index chuẩn bị ngoài Git. Bằng chứng diễn tập 16/12 là lượt
local riêng, không thay kiểm main của Khuê hoặc chứng nhận đã deploy máy chủ.
Lượt soạn A2 chỉ đối chiếu hồ sơ/Git/GitHub và kiểm tài liệu, không chạy lại
model, database, benchmark hoặc E2E.
