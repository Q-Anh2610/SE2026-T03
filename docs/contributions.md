# Đóng góp thực tế

Xem [chốt hồ sơ W8 và cập nhật sau v1.0.0 ngày 16/12/2026](#chốt-hồ-sơ-w8-và-cập-nhật-sau-v100--16122026)
để đọc trạng thái hiện hành. Các dòng local/chưa merge/chờ tiếp nhận trong bảng cũ giữ đúng thời điểm ghi.

> Bảng ngay dưới là ghi nhận lịch sử trước Issue #173. Các trạng thái chờ
> CI/review/merge tại lúc ghi được giữ nguyên; xem phần đối chiếu ngày 03/12 bên dưới
> để đọc trạng thái cập nhật. Không coi bảng lịch sử là trạng thái hiện tại.

Chỉ ghi phần có bằng chứng; local tests, CI, review và merge được theo dõi riêng.

| Tuần | Thành viên | Issue/PR | Kết quả + kiểm thử | Review/hỗ trợ | Blocker/tải tuần tới |
|---|---|---|---|---|---|
| W8 | Đoàn Thị Minh Khuê (Codex hỗ trợ) | [#167](https://github.com/Q-Anh2610/SE2026-T03/issues/167), [PR #176](https://github.com/Q-Anh2610/SE2026-T03/pull/176), docs/167-evaluation-handoff đã push, unmerged; commit triển khai e2392e3 | [Báo cáo tổng hợp](evaluation/issue167-w8-evaluation-report.md), [runbook/demo](guides/evaluation-reproducibility-w8.md), [bằng chứng](evidence/issue167-w8-evaluation-checks.md). 141 fixture tests đạt; freeze tracked pins đạt; archive audit khớp 54 query W6 và accounting 178 calls W7, 66 protected files giữ raw bytes; không chạy model benchmark mới | [Phản hồi nguồn số liệu/NFR và tái lập trên PR #175](https://github.com/Q-Anh2610/SE2026-T03/pull/175#issuecomment-7369949970); cần Chi review metric/model/index và Quỳnh Anh review phạm vi #167, chưa có xác nhận | Local-input verifier exit 2 thiếu manifest/index CLIP #89; cần handoff/cache/storage đúng pins nếu rerun model. CI trên HEAD mới, review/merge và #169/#170 còn riêng |
| W8 | Đoàn Thị Minh Khuê (Codex hỗ trợ) | [#168](https://github.com/Q-Anh2610/SE2026-T03/issues/168), [PR #171](https://github.com/Q-Anh2610/SE2026-T03/pull/171), chore/168-release-ci, unmerged; commit triển khai ff67074 | Trigger release PR/frontend-contract và push main cho ba workflow; [runbook CI](guides/release-ci-w8.md), [bằng chứng công bố/Actions](evidence/issue168-release-ci.md). actionlint 1.7.12 đạt 4 workflow; 21/21 event/ref cases, jobs/steps/permissions giữ nguyên so với base 182f22f; diff check đạt | Đã đọc ruleset develop/main trực tiếp trên GitHub; chỉ branch-policy đang được liệt kê là required, Required approvals = 0. Actions đã kích hoạt; kết quả HEAD mới nhất theo mô tả PR, chưa có review độc lập tại lúc ghi | Chờ CI HEAD mới nhất và review/merge theo quy trình; release candidate/main thật kiểm ở #169/#170, cấu hình ruleset phối hợp Quỳnh Anh riêng |
| W6–W7 | Nguyễn Văn Duy (@nvndy27) | [#151](https://github.com/Q-Anh2610/SE2026-T03/issues/151), [PR #155](https://github.com/Q-Anh2610/SE2026-T03/pull/155) | [Bằng chứng UI](evidence/w6-search-navigation.md). Sau khi đồng bộ `develop` tại `5dd0918` (merge `c97f539`): lint/typecheck/build đạt, 606/606 tests, 52/52 Playwright tests; E2E dùng fixture/HTTP giả lập. | Điều hướng, reset/focus, skip link, keyboard/screen reader cơ bản, bố cục 320 CSS px và hướng dẫn frontend được ghi trong evidence. User test xác nhận Back khôi phục truy vấn `glb`; ảnh và giới hạn browser/version được ghi rõ. | PR #155 Ready for review; chờ review độc lập, approval và merge. |
| W8 | Lê Thị Linh Chi (@LLC536) | [#161](https://github.com/Q-Anh2610/SE2026-T03/issues/161), [#162](https://github.com/Q-Anh2610/SE2026-T03/pull/162) merge 1751e61, [#163](https://github.com/Q-Anh2610/SE2026-T03/pull/163) merge b89e523; phần demo mới ở nhánh test/161-search-demo, chưa có PR tại lúc cập nhật | [Bàn giao phiên bản](guides/issue161-w8-retrieval-handoff.md), [tổng kết](evaluation/issue161-retrieval-summary.md), [demo](guides/issue161-search-demo.md), [evidence 01/12](evidence/issue161-demo-20261201.json). Trên 281f50b: 390 regression passed với fixture encoder/DB test thật; CLIP CPU offline HTTP text/image/empty 3/3 đạt, 3/3 persistence audit + log correlation, hai index copy 200 points/fingerprint giữ nguyên; 207 reference files unchanged | [Review encoder/search #149](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7258268126), [Quỳnh Anh tiếp nhận](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7275685643); [review evidence benchmark #165](https://github.com/Q-Anh2610/SE2026-T03/pull/165#issuecomment-7309904339). Ghi đúng evidence UI của Khuê/Duy qua #159/#164, không nhận là lượt Chi chạy | Runtime gate đã đạt, #147/#149 closed; còn công bố/review binding demo mới, CI/approval/merge PR mới và cập nhật #161. #150/#165, main/release do owner điều phối riêng |

301 fixture tests và verifier frozen/local inputs ngày 30/11 thuộc nền fb9d0b2;
390 regression và model HTTP demo ngày 01/12 thuộc 281f50b, không cộng thành suite.
Runner lúc đo ở ngoài checkout, user báo dirty=false; commit công bố sau không
được gán ngược cho phép đo. [Status](evidence/issue161-w8-status.md) phân biệt phần
local đã đạt với CI/review/merge mới chưa xảy ra. Không ghi cả M7/release hoàn tất.

## Đối chiếu bổ sung W1–W8 — 03/12/2026

Issue [#173](https://github.com/Q-Anh2610/SE2026-T03/issues/173), nhánh
`docs/173-w8-contributions-progress`; nền develop
`f0b9962e9288bb6762d96522fbfba8d9cb183d29`. Đây là tổng hợp từ Issue/PR,
code/docs và evidence đã công bố, **không phải lượt chạy lại kiểm thử**.
Local tests, CI, review, merge và demo được tách theo nguồn. Phân tuần theo
phạm vi ROADMAP, không theo ngày merge muộn; PR dùng chung nhiều tuần không
được đếm thành nhiều sản phẩm. Mỗi dòng bên dưới chờ owner xác nhận phần mình.

### Điều chỉnh trạng thái bảng lịch sử

- PR #171 đã merge tại `f0b9962`, #168 đóng; không còn chờ triển khai CI.
- PR #155 đã merge tại `dafdafd`, #151 đóng; giữ bằng chứng user testing/UI cũ.
- PR #166 đã merge tại `39e3f88`, #161 đóng; demo/binding mới đã công bố.
  Các số đo vẫn thuộc source gốc `281f50b`, không đổi sang commit công bố/merge.
- PR #154 đã merge tại `182f22f`, #146 đóng; phần tái lập model local còn giới
  hạn trong report, không biến việc đóng issue thành lượt model mới đã chạy.

### W1–W3

| Tuần | Thành viên | Issue/PR | Kết quả + kiểm thử | Review/hỗ trợ | Blocker/tải tuần tới |
|---|---|---|---|---|---|
| W1–W3 | Vũ Nguyễn Quỳnh Anh ([@Q-Anh2610](https://github.com/Q-Anh2610)) | [PR #12](https://github.com/Q-Anh2610/SE2026-T03/pull/12), [PR #23](https://github.com/Q-Anh2610/SE2026-T03/pull/23), [PR #24](https://github.com/Q-Anh2610/SE2026-T03/pull/24), [PR #50](https://github.com/Q-Anh2610/SE2026-T03/pull/50), [PR #51](https://github.com/Q-Anh2610/SE2026-T03/pull/51), [PR #55](https://github.com/Q-Anh2610/SE2026-T03/pull/55), [PR #64](https://github.com/Q-Anh2610/SE2026-T03/pull/64), [PR #67](https://github.com/Q-Anh2610/SE2026-T03/pull/67), [PR #78](https://github.com/Q-Anh2610/SE2026-T03/pull/78) | SRS, FastAPI/ORM/Alembic, contract/mock API; list/detail PostgreSQL; text search và search events thật. [Tổng kết W1–W3](weekly-progress.md) giữ nguồn/số kiểm thử gốc. | Bàn giao contract và kiểm chứng API/UI theo các PR; không nhận test của bên khác thành lượt mình chạy. | Lịch sử đã tích hợp; bổ sung/đính chính nếu owner chỉ ra bằng chứng khác. |
| W1–W3 | Trịnh Thị Thu Huyền ([@TrinhHuyen05](https://github.com/TrinhHuyen05)) | [PR #30](https://github.com/Q-Anh2610/SE2026-T03/pull/30), [PR #40](https://github.com/Q-Anh2610/SE2026-T03/pull/40), [PR #52](https://github.com/Q-Anh2610/SE2026-T03/pull/52), [PR #61](https://github.com/Q-Anh2610/SE2026-T03/pull/61), [PR #74](https://github.com/Q-Anh2610/SE2026-T03/pull/74) | Source Adapter/manifest, download/cleaning/checksum/retry/chống trùng; curate candidate200 và mở rộng snapshot354. [Bàn giao 354](guides/home-interior-354-handoff.md). | Inputs bàn giao retrieval/evaluation; giữ benchmark200 riêng snapshot354. | Không suy dedup mesh hoặc chất lượng retrieval từ kiểm checksum. |
| W1–W3 | Lê Thị Linh Chi ([@LLC536](https://github.com/LLC536)) | [PR #21](https://github.com/Q-Anh2610/SE2026-T03/pull/21), [PR #53](https://github.com/Q-Anh2610/SE2026-T03/pull/53), [PR #57](https://github.com/Q-Anh2610/SE2026-T03/pull/57), [PR #75](https://github.com/Q-Anh2610/SE2026-T03/pull/75) | PoC CLIP, batch embeddings/Qdrant, keyword baseline và CLIP text retrieval/filter/manifest; kiểm 200 asset thật và chạy lại. [Text retrieval](guides/clip-text-retrieval.md). | Phối hợp ranked results cho baseline của Khuê ở PR #77. | Không tính metric do Khuê chạy thành phép đo riêng của Chi. |
| W1–W3 | Nguyễn Văn Duy ([@nvndy27](https://github.com/nvndy27)) | [PR #18](https://github.com/Q-Anh2610/SE2026-T03/pull/18), [PR #25](https://github.com/Q-Anh2610/SE2026-T03/pull/25), [PR #29](https://github.com/Q-Anh2610/SE2026-T03/pull/29), [PR #56](https://github.com/Q-Anh2610/SE2026-T03/pull/56), [PR #68](https://github.com/Q-Anh2610/SE2026-T03/pull/68) | React, HTTP client/contract, list/detail/filters/pagination và text-search UI; PR #68 đã merge. [Lịch sử](weekly-progress.md). | Phối hợp kiểm UI/API ở các bàn giao text search. | Bằng chứng mock/HTTP fixture và model thật theo từng report, không trộn. |
| W1–W3 | Đoàn Thị Minh Khuê ([@doanminhkhue25](https://github.com/doanminhkhue25)) | [PR #27](https://github.com/Q-Anh2610/SE2026-T03/pull/27), [PR #31](https://github.com/Q-Anh2610/SE2026-T03/pull/31), [PR #43](https://github.com/Q-Anh2610/SE2026-T03/pull/43), [PR #45](https://github.com/Q-Anh2610/SE2026-T03/pull/45), [PR #69](https://github.com/Q-Anh2610/SE2026-T03/pull/69), [PR #73](https://github.com/Q-Anh2610/SE2026-T03/pull/73), [PR #77](https://github.com/Q-Anh2610/SE2026-T03/pull/77), [PR #84](https://github.com/Q-Anh2610/SE2026-T03/pull/84) | Evaluation CLI/metrics, hướng dẫn nhãn/split, status UI preview và baseline CLIP 70 query; smoke text trên web. [Baseline](evaluation/home-interior-clear-200-v3-clip-baseline.md). | Nhận retrieval/inputs của Chi/Huyền; status thật chuyển sang W5. | Các tag/milestone không tự được xác nhận chỉ từ PR đã merge. |

### W4

| Tuần | Thành viên | Issue/PR | Kết quả + kiểm thử | Review/hỗ trợ | Blocker/tải tuần tới |
|---|---|---|---|---|---|
| W4 | Vũ Nguyễn Quỳnh Anh ([@Q-Anh2610](https://github.com/Q-Anh2610)) | [#79](https://github.com/Q-Anh2610/SE2026-T03/issues/79), [#80](https://github.com/Q-Anh2610/SE2026-T03/issues/80), [#81](https://github.com/Q-Anh2610/SE2026-T03/issues/81), [PR #82](https://github.com/Q-Anh2610/SE2026-T03/pull/82), [PR #86](https://github.com/Q-Anh2610/SE2026-T03/pull/86), [PR #93](https://github.com/Q-Anh2610/SE2026-T03/pull/93) | Upload/validation ảnh, CLIP image API và event, feedback PostgreSQL. [Image HTTP](evidence/issue80-image-search-http.json), [feedback HTTP](evidence/issue81-feedback-http.json). | Phối hợp contract ảnh với Chi và UI/feedback với Duy; nguồn trong guides/PR. | Giữ rõ event/feedback thật khác mock. |
| W4 | Trịnh Thị Thu Huyền ([@TrinhHuyen05](https://github.com/TrinhHuyen05)) | [#92](https://github.com/Q-Anh2610/SE2026-T03/issues/92), [PR #94](https://github.com/Q-Anh2610/SE2026-T03/pull/94) | Chốt snapshot354, kiểm IDs/source/checksum và độ phủ; [handoff](guides/home-interior-354-handoff.md). | Bàn giao snapshot retrieval/labels theo #92. | Không tuyên bố dedup hình học; không thay frozen candidate200. |
| W4 | Lê Thị Linh Chi ([@LLC536](https://github.com/LLC536)) | [#76](https://github.com/Q-Anh2610/SE2026-T03/issues/76), [PR #83](https://github.com/Q-Anh2610/SE2026-T03/pull/83), [PR #85](https://github.com/Q-Anh2610/SE2026-T03/pull/85), [PR #111](https://github.com/Q-Anh2610/SE2026-T03/pull/111) | Image retrieval CLIP, adapter/smoke SigLIP 2 và harness cấu hình; [so sánh smoke](evidence/issue76-image-model-smoke-comparison.json). | Bàn giao adapter/versions cho API image; chưa suy model tốt hơn khi không có so sánh tương đương. | SigLIP 2 không tự trở thành default HTTP API. |
| W4 | Nguyễn Văn Duy ([@nvndy27](https://github.com/nvndy27)) | [#80](https://github.com/Q-Anh2610/SE2026-T03/issues/80), [#81](https://github.com/Q-Anh2610/SE2026-T03/issues/81), [PR #97](https://github.com/Q-Anh2610/SE2026-T03/pull/97) | Image upload/preview/filters/detail/feedback UI; 371 component tests, 36 E2E theo PR. [Guide và giới hạn](guides/frontend-image-w4.md). | Client kiểm runtime OpenAPI và cặp event/asset; phối hợp backend #80/#81. | Fixture/HTTP interception không thay smoke model/DB thật. |
| W4 | Đoàn Thị Minh Khuê ([@doanminhkhue25](https://github.com/doanminhkhue25)) | [#87](https://github.com/Q-Anh2610/SE2026-T03/issues/87), [#88](https://github.com/Q-Anh2610/SE2026-T03/issues/88), [#89](https://github.com/Q-Anh2610/SE2026-T03/issues/89), [#90](https://github.com/Q-Anh2610/SE2026-T03/issues/90), [PR #95](https://github.com/Q-Anh2610/SE2026-T03/pull/95), [PR #96](https://github.com/Q-Anh2610/SE2026-T03/pull/96), [PR #98](https://github.com/Q-Anh2610/SE2026-T03/pull/98), [PR #99](https://github.com/Q-Anh2610/SE2026-T03/pull/99) | Image/filter E2E, index preflight, image query/labels và freeze; [latency HTTP #88](evaluation/issue-88-image-search-latency.md) có 200 samples; không nhập vào benchmark W7. | Phối hợp candidate/labels với Huyền/Chi; các lượt có snapshot/config riêng. | Giữ provenance và phân biệt similarity/same-ID. |

### W5

| Tuần | Thành viên | Issue/PR | Kết quả + kiểm thử | Review/hỗ trợ | Blocker/tải tuần tới |
|---|---|---|---|---|---|
| W5 | Vũ Nguyễn Quỳnh Anh ([@Q-Anh2610](https://github.com/Q-Anh2610)) | [#115](https://github.com/Q-Anh2610/SE2026-T03/issues/115), [#116](https://github.com/Q-Anh2610/SE2026-T03/issues/116), [#117](https://github.com/Q-Anh2610/SE2026-T03/issues/117), [#118](https://github.com/Q-Anh2610/SE2026-T03/issues/118), [PR #119](https://github.com/Q-Anh2610/SE2026-T03/pull/119), [PR #120](https://github.com/Q-Anh2610/SE2026-T03/pull/120), [PR #122](https://github.com/Q-Anh2610/SE2026-T03/pull/122), [PR #125](https://github.com/Q-Anh2610/SE2026-T03/pull/125), [PR #126](https://github.com/Q-Anh2610/SE2026-T03/pull/126) | Jobs/status, explanation, reindex và kiểm coexistence/search/feedback/rollback. [Evidence #118](evidence/issue118-w5-integration.md) giữ smoke thật và lượt full E2E bổ sung riêng. | Duy review explanation; phối hợp Admin UI của Khuê qua PR #121/#123. | Index mới không tự activate; không coi tests fixtures là operation model thật. |
| W5 | Trịnh Thị Thu Huyền ([@TrinhHuyen05](https://github.com/TrinhHuyen05)) | [#101](https://github.com/Q-Anh2610/SE2026-T03/issues/101), [PR #102](https://github.com/Q-Anh2610/SE2026-T03/pull/102) | Dataset card/corpus E5, recipe và audit READ ONLY DB–CLIP–E5 candidate200; [audit](evidence/issue101-metadata-payload-audit-20261115.json). | Recipe/input được Chi tiếp nhận; phối hợp Quỳnh Anh phần DB. | Audit không lệch nên không thêm writer đồng bộ; DB test không là DB nghiệp vụ. |
| W5 | Lê Thị Linh Chi ([@LLC536](https://github.com/LLC536)) | [#91](https://github.com/Q-Anh2610/SE2026-T03/issues/91), [PR #100](https://github.com/Q-Anh2610/SE2026-T03/pull/100), [PR #106](https://github.com/Q-Anh2610/SE2026-T03/pull/106), [PR #107](https://github.com/Q-Anh2610/SE2026-T03/pull/107), [PR #108](https://github.com/Q-Anh2610/SE2026-T03/pull/108), [PR #109](https://github.com/Q-Anh2610/SE2026-T03/pull/109), [PR #110](https://github.com/Q-Anh2610/SE2026-T03/pull/110) | E5 metadata index/service, experimental fusion RRF, validation runner/results và query-hash erratum; [validation](evaluation/issue91-e5-rrf-validation-20261114.md). | Nhận corpus Huyền; bàn giao phương pháp/outputs để Khuê tổng hợp. | Dùng validation để chọn config; giữ test và raw artifacts, không tự bật fusion API. |
| W5 | Nguyễn Văn Duy ([@nvndy27](https://github.com/nvndy27)) | [#116](https://github.com/Q-Anh2610/SE2026-T03/issues/116), [PR #127](https://github.com/Q-Anh2610/SE2026-T03/pull/127) | Search experience/explanation/cosine labels, URL query/filter/page và feedback. Theo PR: 601 component, 46 E2E fixture, 4 image E2E và 8 HTTP integration đạt; các nhóm không cộng gộp. | Tiếp nhận contract #116 và dẫn bằng chứng model/DB thật riêng của #118. | Fixture HTTP không là benchmark hoặc semantic smoke mới. |
| W5 | Đoàn Thị Minh Khuê ([@doanminhkhue25](https://github.com/doanminhkhue25)) | [#103](https://github.com/Q-Anh2610/SE2026-T03/issues/103), [#104](https://github.com/Q-Anh2610/SE2026-T03/issues/104), [#105](https://github.com/Q-Anh2610/SE2026-T03/issues/105), [PR #121](https://github.com/Q-Anh2610/SE2026-T03/pull/121), [PR #123](https://github.com/Q-Anh2610/SE2026-T03/pull/123), [PR #124](https://github.com/Q-Anh2610/SE2026-T03/pull/124) | Admin jobs/status API thật, UI reindex và báo cáo so sánh ban đầu; [smoke Admin](evidence/issue104-admin-reindex.md), [evaluation](guides/issue105-w5-evaluation-report.md). | Tiếp nhận API #115/#117; review/bàn giao kiểm chứng W5 theo PR. | Không nhận UI/API operation khi chưa có receipt/report thực tế. |

### W6

| Tuần | Thành viên | Issue/PR | Kết quả + kiểm thử | Review/hỗ trợ | Blocker/tải tuần tới |
|---|---|---|---|---|---|
| W6 | Vũ Nguyễn Quỳnh Anh ([@Q-Anh2610](https://github.com/Q-Anh2610)) | [#136](https://github.com/Q-Anh2610/SE2026-T03/issues/136), [#137](https://github.com/Q-Anh2610/SE2026-T03/issues/137), [#138](https://github.com/Q-Anh2610/SE2026-T03/issues/138), [PR #139](https://github.com/Q-Anh2610/SE2026-T03/pull/139), [PR #140](https://github.com/Q-Anh2610/SE2026-T03/pull/140), [PR #141](https://github.com/Q-Anh2610/SE2026-T03/pull/141) | Chuẩn hóa lỗi parser, request logging/CORS và jobs/runner failure handling; [#136](evidence/issue136-api-db-error-review.md), [#137](evidence/issue137-request-logging.md), [#138](evidence/issue138-job-failures.md). #138 ghi 451/451 hồi quy sau lượt lỗi và smoke reindex thật. | Xác nhận contract DB cho Huyền tại [#131](https://github.com/Q-Anh2610/SE2026-T03/issues/131#issuecomment-7013490872). | Giữ lượt fail lịch sử; không suy job terminal khi commit DB lỗi. |
| W6 | Trịnh Thị Thu Huyền ([@TrinhHuyen05](https://github.com/TrinhHuyen05)) | [#131](https://github.com/Q-Anh2610/SE2026-T03/issues/131), [PR #132](https://github.com/Q-Anh2610/SE2026-T03/pull/132) | Incremental/full-record ingestion tests, cache-hit persistence/rollback/error; tác giả báo 203 ingestion unit +8 PostgreSQL integration đạt. [Contract](contracts/ingestion-incremental-w6.md). | Chi/Quỳnh Anh xác nhận phạm vi; [Khuê nhận tests #129](https://github.com/Q-Anh2610/SE2026-T03/issues/131#issuecomment-7030080522). | Không có PATCH, writer Qdrant mới hoặc đồng bộ DB–Qdrant trong #131. |
| W6 | Lê Thị Linh Chi ([@LLC536](https://github.com/LLC536)) | [#114](https://github.com/Q-Anh2610/SE2026-T03/issues/114), [PR #130](https://github.com/Q-Anh2610/SE2026-T03/pull/130) | Chọn cấu hình từ validation, ADR/frozen config k20/candidate200 và handoff hashes; [ADR](adr/0001-w6-retrieval-config.md). | Bàn giao pins/config cho Khuê chạy held-out; review guard payload [#131](https://github.com/Q-Anh2610/SE2026-T03/issues/131#issuecomment-7012835522). | Không tune theo held-out; default HTTP vẫn CLIP. |
| W6 | Nguyễn Văn Duy ([@nvndy27](https://github.com/nvndy27)) | [#151](https://github.com/Q-Anh2610/SE2026-T03/issues/151), [PR #155](https://github.com/Q-Anh2610/SE2026-T03/pull/155) | Phần điều hướng/Back/Forward, drafts, reset/focus và component tests trong PR dùng chung W6–W7; [evidence](evidence/w6-search-navigation.md). | Phản hồi user test ghế/category/glb được ghi trong evidence. | Cùng PR #155 với W7, không tính là hai PR độc lập. |
| W6 | Đoàn Thị Minh Khuê ([@doanminhkhue25](https://github.com/doanminhkhue25)) | [#128](https://github.com/Q-Anh2610/SE2026-T03/issues/128), [#129](https://github.com/Q-Anh2610/SE2026-T03/issues/129), [PR #133](https://github.com/Q-Anh2610/SE2026-T03/pull/133), [PR #134](https://github.com/Q-Anh2610/SE2026-T03/pull/134) | Held-out quality benchmark theo freeze: 42 text/12 image queries thành công; integration/evaluation CI. [Report #128](evaluation/issue128-w6-test-benchmark.md). | Nhận tests #131 cho #129; giữ split/pins và phân biệt fixture CI/model thật. | Không gọi similarity là same-ID hoặc metric tiếng Anh thành chất lượng tiếng Việt. |

### W7

| Tuần | Thành viên | Issue/PR | Kết quả + kiểm thử | Review/hỗ trợ | Blocker/tải tuần tới |
|---|---|---|---|---|---|
| W7 | Vũ Nguyễn Quỳnh Anh ([@Q-Anh2610](https://github.com/Q-Anh2610)) | [#145](https://github.com/Q-Anh2610/SE2026-T03/issues/145), [#147](https://github.com/Q-Anh2610/SE2026-T03/issues/147), [#146](https://github.com/Q-Anh2610/SE2026-T03/issues/146), [PR #153](https://github.com/Q-Anh2610/SE2026-T03/pull/153), [PR #158](https://github.com/Q-Anh2610/SE2026-T03/pull/158), [PR #159](https://github.com/Q-Anh2610/SE2026-T03/pull/159), [PR #154](https://github.com/Q-Anh2610/SE2026-T03/pull/154) | API docs/OpenAPI, proxy fix, diagnostics/warm-up integration và readiness. [#146](evidence/issue146-integration-readiness.md) ghi smoke checkout sạch, 144 fixture tests và raw review; model rerun local bị chặn inputs. | [Chấp nhận API/DB evidence #149](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7275685643); tích hợp timing của Chi và lifecycle từ Khuê. | PR #154 đã merge 182f22f, #146 đóng; không coi đó là phát hành. |
| W7 | Trịnh Thị Thu Huyền ([@TrinhHuyen05](https://github.com/TrinhHuyen05)) | [#142](https://github.com/Q-Anh2610/SE2026-T03/issues/142), [PR #143](https://github.com/Q-Anh2610/SE2026-T03/pull/143) | Sample 5 deterministic/provenance/attribution; bản cuối 222 ingestion tests, 19 exporter tests theo [bàn giao](https://github.com/Q-Anh2610/SE2026-T03/issues/142#issuecomment-7221999189). Preview 5/5 kiểm hash/decode. | [Khuê tái lập và đối chiếu preview](https://github.com/Q-Anh2610/SE2026-T03/issues/142#issuecomment-7209048098); Chi xác nhận source pins. | Sample5 không thay candidate200; license metadata chưa tự cấp quyền phân phối ảnh. |
| W7 | Lê Thị Linh Chi ([@LLC536](https://github.com/LLC536)) | [#135](https://github.com/Q-Anh2610/SE2026-T03/issues/135), [PR #144](https://github.com/Q-Anh2610/SE2026-T03/pull/144) | Rebuild CLIP/E5 200/200 mỗi loại, reopen/smoke; report ghi 0 vector khác reference và 310 fixture regressions. Chi còn triển khai retrieval phase timing tại [830189e](https://github.com/Q-Anh2610/SE2026-T03/commit/830189ec16559332dd9f2148eb6af7bf97a42e3d), tách lock wait/locked, encoder/Qdrant và payload/ranking; [Quỳnh Anh tích hợp](evidence/issue147-chi-integration.md) qua PR #159. Instrumentation không tự chứng minh cải thiện latency. [Evidence](evidence/issue135-w7-rebuild-20261126.md). | Huyền approve #144; Khuê tái lập độc lập theo nội dung PR. [Review timing #149](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7258268126). | Review mapping không tự cấp binding benchmark mới hoặc activate index. |
| W7 | Nguyễn Văn Duy ([@nvndy27](https://github.com/nvndy27)) | [#151](https://github.com/Q-Anh2610/SE2026-T03/issues/151), [PR #155](https://github.com/Q-Anh2610/SE2026-T03/pull/155) | Phần responsive/keyboard/screen reader cơ bản và UI docs; 606 component +52 Playwright fixture tests theo evidence W6–W7. PR đã merge dafdafd. | [UI dương](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7284116130) và [UI âm 4/4 +audit](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7286107028) trên runtime 2cd0e5a. | Không cộng bộ tests W6/W7; không suy chứng nhận accessibility toàn bộ. |
| W7 | Đoàn Thị Minh Khuê ([@doanminhkhue25](https://github.com/doanminhkhue25)) | [#148](https://github.com/Q-Anh2610/SE2026-T03/issues/148), [#149](https://github.com/Q-Anh2610/SE2026-T03/issues/149), [#150](https://github.com/Q-Anh2610/SE2026-T03/issues/150), [PR #152](https://github.com/Q-Anh2610/SE2026-T03/pull/152), [PR #156](https://github.com/Q-Anh2610/SE2026-T03/pull/156), [PR #164](https://github.com/Q-Anh2610/SE2026-T03/pull/164), [PR #165](https://github.com/Q-Anh2610/SE2026-T03/pull/165) | Docker clean setup, E2E/audit thật và service performance; [UI âm](evidence/issue149-negative-feedback-ui.md) có riêng 4/4 và full20/20; [#150](evaluation/issue150-w7-performance.md) 178/178 calls. | Độc lập sample #142/rebuild #135; phối hợp nhận diagnostics và UI với Quỳnh Anh/Chi/Duy. | Không cộng hai suite UI; service benchmark không là HTTP/UI SLA. |

### W8

| Tuần | Thành viên | Issue/PR | Kết quả + kiểm thử | Review/hỗ trợ | Blocker/tải tuần tới |
|---|---|---|---|---|---|
| W8 | Vũ Nguyễn Quỳnh Anh ([@Q-Anh2610](https://github.com/Q-Anh2610)) | [#172](https://github.com/Q-Anh2610/SE2026-T03/issues/172), [#173](https://github.com/Q-Anh2610/SE2026-T03/issues/173), [#174](https://github.com/Q-Anh2610/SE2026-T03/issues/174), [PR #175](https://github.com/Q-Anh2610/SE2026-T03/pull/175) | SRS/architecture #172 đã push 2c7ee1b, PR #175 Open/Ready, chưa merge; 4 OpenAPI presets/123 links được kiểm theo report của #172. #173 hiện là bản tổng hợp local. | [Approve CI release #171](https://github.com/Q-Anh2610/SE2026-T03/pull/171#pullrequestreview-6164299123). Chưa có xác nhận bảng đóng góp #173 từ các thành viên. | Chờ review #175, xác nhận bảng #173 và bằng chứng demo API/DB W8; release #174 còn mở. |
| W8 | Trịnh Thị Thu Huyền ([@TrinhHuyen05](https://github.com/TrinhHuyen05)) | [#101](https://github.com/Q-Anh2610/SE2026-T03/issues/101), [#131](https://github.com/Q-Anh2610/SE2026-T03/issues/131), [#142](https://github.com/Q-Anh2610/SE2026-T03/issues/142) | Có nền pipeline/card/tests từ W5–W7 để chốt bản nộp. Chưa có bàn giao demo retry/idempotency W8 được liên kết trong bảng này. | Cần Huyền xác nhận dòng đóng góp và bổ sung liên kết phần chốt/demo W8. | Không ghi W8 hoàn thành chỉ từ #101/#131/#142 đã đóng. |
| W8 | Lê Thị Linh Chi ([@LLC536](https://github.com/LLC536)) | [#161](https://github.com/Q-Anh2610/SE2026-T03/issues/161), [PR #162](https://github.com/Q-Anh2610/SE2026-T03/pull/162), [PR #163](https://github.com/Q-Anh2610/SE2026-T03/pull/163), [PR #166](https://github.com/Q-Anh2610/SE2026-T03/pull/166) | Chốt retrieval/model/index và demo; #161 đóng, PR #166 merge 39e3f88. Trên 281f50b: 390 fixture/DB regressions và CLIP offline HTTP text/image/empty 3/3, audit/log 3/3; [report](evidence/issue161-demo-20261201.json). | [Review benchmark #165](https://github.com/Q-Anh2610/SE2026-T03/pull/165#issuecomment-7309904339); source của từng lượt 301/390/demo giữ riêng. | Không còn chờ merge #166; chỉ chờ Chi xác nhận dòng tổng hợp #173, không yêu cầu chạy lại demo đã có. |
| W8 | Nguyễn Văn Duy ([@nvndy27](https://github.com/nvndy27)) | [#151](https://github.com/Q-Anh2610/SE2026-T03/issues/151), [#180](https://github.com/Q-Anh2610/SE2026-T03/issues/180), nhánh `feat/180-w8-ui-demo`, chưa merge | UI đã tích hợp #97/#127/#155; #180 chốt giao diện bản nộp và [demo tìm kiếm/filter/feedback](guides/frontend-w8-demo.md) trên backend thật local, [evidence](evidence/issue180-ui-demo.json) (Claude Code hỗ trợ). Local: 616/616 unit, 52/52 Playwright fixture. | UI thật trước đó tại #149. Chờ review và CI cho #180. | Demo local không thay nghiệm thu candidate #169 hoặc `main` #170. |
| W8 | Đoàn Thị Minh Khuê ([@doanminhkhue25](https://github.com/doanminhkhue25)) | [#168](https://github.com/Q-Anh2610/SE2026-T03/issues/168), [#167](https://github.com/Q-Anh2610/SE2026-T03/issues/167), [#169](https://github.com/Q-Anh2610/SE2026-T03/issues/169), [#170](https://github.com/Q-Anh2610/SE2026-T03/issues/170), [PR #171](https://github.com/Q-Anh2610/SE2026-T03/pull/171) | CI release #168 đóng, PR #171 merge f0b9962; [evidence](evidence/issue168-release-ci.md) có Actions/approval. #167/#169/#170 còn mở. | Quỳnh Anh đã approve #171; chờ Khuê xác nhận dòng đóng góp #173 và bàn giao evaluation/demo khi có. | Candidate kiểm trước release; main kiểm sau merge. Không biến CI triển khai thành semantic nghiệm thu hay tag. |

### Xác nhận và demo còn chờ

Tại lúc rà soát 03/12, #173 chưa có comment; chưa ai được ghi là đã duyệt bảng
mới này. Xác nhận kỹ thuật trước đây tại #131/#142/#149 không tự là xác nhận
đóng góp #173. Mỗi người chỉ cần kiểm dòng mình, bổ sung/sửa kèm link bằng chứng;
không cần commit/PR giả hoặc chạy lại nguyên bộ tests đã có.

| Thành viên | Cần phản hồi / bổ sung | Trạng thái |
|---|---|---|
| Quỳnh Anh | Đối chiếu phần API/DB/tích hợp và review đã ghi; ghi demo W8 thực tế gồm request/response, event/feedback PostgreSQL, versions và giới hạn | Có evidence kỹ thuật W5–W7; chưa nhận là demo trực tiếp W8 của Quỳnh Anh |
| Huyền | Xác nhận các dòng dữ liệu; link phần chốt pipeline/card/tests và demo retry/idempotency hoặc evidence phù hợp được kế thừa | Chờ phản hồi, không tự đánh dấu W8 xong |
| Chi | Xác nhận các dòng retrieval/review và demo #161 đã dẫn đúng người/source/phạm vi | Demo đã có; chờ xác nhận bảng tổng hợp, không chờ làm lại demo |
| Duy | Xác nhận các dòng UI/review; link demo tìm kiếm/filter/feedback W8 hoặc chỉ ra evidence cũ còn áp dụng | Đã có [demo #180](guides/frontend-w8-demo.md); chờ Duy xác nhận dòng đóng góp và review |
| Khuê | Xác nhận evaluation/E2E/CI và hỗ trợ độc lập đã ghi; bàn giao #167 và demo phần mình; theo dõi #169/#170 | CI #168 đã xong; phần còn mở giữ rõ |

Kịch bản demo API/DB của Quỳnh Anh có thể kế thừa hướng dẫn
[API W7](guides/api-reproducibility-w7.md), [feedback](guides/feedback-api.md),
[W5 integration](guides/w5-api-integration.md): chọn đúng service/database modes,
text/image → nhận event/versions → detail/filters → gửi true/false → đối chiếu DB
bằng kết nối mới; ghi một ca validation/unavailable theo môi trường thực tế.
Đây là kịch bản chuẩn bị, **chưa thực hiện mới trong #173**. Không dùng demo của
Chi hoặc bộ test tự động làm bằng chứng Quỳnh Anh đã trực tiếp trình bày.

Không yêu cầu kết quả main/tag trước khi tổng hợp; phần phát hành phát sinh sau
được bổ sung tại [#174](https://github.com/Q-Anh2610/SE2026-T03/issues/174).
Không đánh dấu toàn M7 hoặc 20% tải/người đã đạt chỉ từ bảng/đếm commit.


## Cập nhật bàn giao trước candidate — 05/12/2026

Đối chiếu develop `fa2c4598a52d72cd345e766815badcd8cc1ab8ca` cho #174/#169.
Các bảng 03/12 giữ thời điểm/source lịch sử; trạng thái hiện tại đọc tại đây.
Không gán kết quả tests/model/demo cũ cho SHA develop mới.

| Người / phần việc | Bàn giao mới đã có | Phần còn chờ |
|---|---|---|
| Quỳnh Anh — #172/#173 | [PR #175](https://github.com/Q-Anh2610/SE2026-T03/pull/175) merge de7a7f3, [PR #178](https://github.com/Q-Anh2610/SE2026-T03/pull/178) merge 7171843. Nhánh #174 bổ sung liên kết evaluation đã nhận và phản hồi timing của Chi | Demo API/DB W8 trực tiếp của Quỳnh Anh chưa được xác nhận từ lần cập nhật này. Sửa tài liệu #174 cần PR/CI/review riêng |
| Huyền — #177 | [PR #179](https://github.com/Q-Anh2610/SE2026-T03/pull/179) merge 72a86f0; [report W8](reports/issue177/ingestion-handoff-w8.md): 222 unit, 8 PostgreSQL integration; 5 retry +3 pipeline cases nằm trong 222, không cộng thêm. Demo tự động/source baseline f0b9962 | Tách buổi trình bày và nghiệm thu candidate khỏi tests/demo tự động; không coi PR merge là người nhận đã trình bày |
| Chi — #161/#147 | [Xác nhận W1–W8](https://github.com/Q-Anh2610/SE2026-T03/pull/178#issuecomment-7371267056) và đề nghị ghi đóng góp timing đã tiếp nhận tại dòng W7 ở hai bảng. Demo #161 giữ source 281f50b | Không yêu cầu chạy lại demo đã đủ bằng chứng, không gọi instrumentation là bằng chứng latency cải thiện |
| Duy — #180 | [PR #181](https://github.com/Q-Anh2610/SE2026-T03/pull/181) đã merge fa2c459, [guide](guides/frontend-w8-demo.md), [evidence](evidence/issue180-ui-demo.json). Theo PR: 616 component, 52 fixture E2E, 8 feedback PostgreSQL được audit 8/8 trên stack local chuẩn bị sẵn | Demo này không là nghiệm thu candidate #169; trang job/reindex mới chỉ kiểm fixture. Stack suite theo dõi cùng Khuê |
| Khuê — #167/#168 | [PR #176](https://github.com/Q-Anh2610/SE2026-T03/pull/176) merge d8947c0, [báo cáo](evaluation/issue167-w8-evaluation-report.md), [runbook/demo](guides/evaluation-reproducibility-w8.md). CI #168/PR #171 đã tích hợp | #169 chờ SHA candidate và CI có provenance rõ; #170 kiểm main sau release. Chưa ghi Khuê đã xác nhận toàn bảng #173 |

Phản hồi theo người trên PR #178: [Huyền xác nhận W1–W7](https://github.com/Q-Anh2610/SE2026-T03/pull/178#issuecomment-7371668620),
[Duy xác nhận W6–W7](https://github.com/Q-Anh2610/SE2026-T03/pull/178#pullrequestreview-6165393279),
Chi xác nhận W1–W8 và Approve. Các phản hồi này không tự thành xác nhận W8/demo
của cả nhóm. Huyền W7 có 19 exporter tests **nằm trong** 222 ingestion tests;
không ghi thành 241. Nội dung bổ sung này là rà hồ sơ, không chạy lại tests của owner.

Phần cần gửi Khuê để tiếp tục #169: SHA develop đầy đủ được chọn, danh sách PR
đã tích hợp/phần ngoài phạm vi và CI đúng source/checkout. Bản #174 hiện mới
chuẩn bị hồ sơ; không tự coi candidate/main/tag đã nghiệm thu. Chi tiết kiểm
tra local và CI đối chiếu tại [readiness #174](release/w8-candidate-handoff.md).

## Kiểm chứng và bàn giao candidate của Khuê — 06/12/2026

Khuê/Codex tiếp nhận SHA `2c245aeed6706d57806f8b5522b34fffa5568d73` do Quỳnh Anh chốt tại #169.
[Báo cáo nghiệm thu kỹ thuật](release/issue169-candidate-readiness.md) và
[evidence](evidence/issue169-w8-rc-checks.json): dựng project/DB/Qdrant riêng,
CLIP offline 200/200; harness nguyên bản 18 đạt/2 lỗi selector, sau sửa hai locator
đạt 20/20; audit READ ONLY xác nhận 26 events/10 receipts, đủ 4 UI âm.
Hai request đầu sau restart riêng trả 200; giữ cả lỗi giả định request ID của observer.
Nhánh bàn giao `test/169-rc-acceptance`; PR, CI và trạng thái review được theo dõi tại #169.
Còn review/tích hợp sửa harness, thành viên khác tác giả hướng dẫn dựng/smoke
độc lập và owner tiếp nhận readiness; không ghi #169/#170/M7 hoặc release đã hoàn tất.

## Bổ sung chuẩn bị demo API/DB #173 — 08/12/2026

Trên source `b0e17b0`, nhánh `docs/173-api-db-demo`, Codex hỗ trợ Quỳnh Anh
chuẩn bị và chạy walkthrough HTTP với FastAPI/CLIP thật, PostgreSQL/Qdrant riêng.
[Report và kịch bản](evidence/issue173-api-db-demo.md),
[evidence](evidence/issue173-api-db-demo.json): **19 HTTP checks đạt**, encode
200/200 previews offline, migration 0004; 7 search events và 4 feedback được
đối chiếu qua kết nối PostgreSQL mới READ ONLY. Text/image, filters AND,
pagination/detail/empty, true/false feedback và validation được kiểm; 202 file
source/ready/preview cũ giữ nguyên. Không chạy lại UI E2E hoặc benchmark.

Đây là hoạt động chuẩn bị/kiểm chứng kỹ thuật **do Codex chạy**, chưa là buổi
Quỳnh Anh trực tiếp trình bày W8. Môi trường Swagger và câu SQL đã sẵn sàng
cho thao tác/trình bày tiếp; còn bổ sung người thao tác/người nhận, kết quả và
bằng chứng thực tế tại #173. Xác nhận của các thành viên vẫn theo phạm vi đã
ghi, không tự suy Khuê hoặc cả nhóm đã xác nhận toàn bảng. PR/CI/review/merge
của bổ sung này chưa xảy ra tại lúc ghi; không đóng #173/M7 từ report tự động.

Các mục cũ giữ trạng thái tại lúc ghi: [Quỳnh Anh đã tiếp nhận READY cho
candidate #169](https://github.com/Q-Anh2610/SE2026-T03/issues/169#issuecomment-7483640989)
trên `b0e17b0`. Review đó và lượt kỹ thuật mới này không thay phần trực tiếp
trình bày của từng thành viên hoặc kiểm chứng main/phát hành.

## Bổ sung Quỳnh Anh trực tiếp thao tác demo #173 — 08/12/2026

Quỳnh Anh báo đã thực hiện các bước Swagger/SQL theo kịch bản và đều đạt;
gửi output PostgreSQL cho **hai events text/image và bốn feedback true/false**.
Codex đối chiếu lại đúng các IDs qua kết nối mới READ ONLY: query, filters,
trang ba result IDs, versions, asset và relevance đều khớp. [Bản ghi thao tác](evidence/issue173-api-db-demo.md#bổ-sung-thao-tác-trực-tiếp-của-quỳnh-anh--08122026),
[JSON](evidence/issue173-manual-demo.json) phân biệt lời user báo cáo, output
SQL và phạm vi kiểm độc lập. Các feedback lưu lúc 13:58–14:01 Asia/Bangkok.

Đã có bằng chứng Quỳnh Anh trực tiếp thao tác phần API/DB, khác lượt Codex
chuẩn bị/kiểm tự động ở trên. Chưa ghi người xem hoặc người nhận xác nhận demo;
cần reviewer tiếp nhận bản ghi và hoàn tất các xác nhận đóng góp còn lại trước
khi đóng #173. Không cộng số kiểm chứng này vào suite 19 HTTP checks hoặc
20/20 E2E của #169; không phát sinh benchmark/main/release mới.

## C2 - so sánh CLIP/SigLIP 2 của Chi - 13/12/2026

Lê Thị Linh Chi (@LLC536) thực hiện [#196](https://github.com/Q-Anh2610/SE2026-T03/issues/196),
Codex hỗ trợ triển khai và chạy theo phạm vi user đã chốt. Nhánh
`test/196-clip-siglip2-comparison`, commits code `7bdfe22`/`567aa6e`; source đo
`567aa6ec2d6290a2fa7d67153660bd2d54a4d0f1`, working tree sạch do user cung cấp.

Bổ sung SigLIP 2 text adapter, runner/protocol và [Model Card](model-card.md).
77 adapter tests và 56 runner/metrics/worker fixture tests đạt ở hai khối riêng;
không cộng thành suite. Sau khôi phục đúng hashes của 20 ảnh/3 tokenizer files,
chạy một workflow validation -> decision -> test trên cùng 200 candidates:
588 service calls, 0 lỗi. [Báo cáo](evaluation/issue196-clip-siglip2-comparison.md)
và [audit](evidence/issue196-c2-audit.json) phân biệt model benchmark, local tests,
CI và review. SigLIP 2 được chọn trên validation, có đánh đổi latency cao hơn;
HTTP/UI vẫn CLIP. Frozen artifacts/source stores giữ nguyên.

Đây là lượt kỹ thuật Codex thực thi theo giao việc, không ghi thành Chi trực tiếp
demo/witness hoặc review của Khuê. Tài liệu/kết quả bổ sung còn local tại mốc ghi;
PR vào develop, required checks, review độc lập và merge chưa được xác minh.
Không tự đóng #196, thay model web hoặc phát hành từ kết quả benchmark này.

## C3 - service text CLIP+E5/RRF của Chi - 14/12/2026

Lê Thị Linh Chi (@LLC536) thực hiện [#198](https://github.com/Q-Anh2610/SE2026-T03/issues/198),
Codex hỗ trợ code/tests/tài liệu trên nhánh `feat/198-text-rrf-service` từ develop
`6550813` (user cung cấp output Git). Tái sử dụng fusion/RRF #91 và frozen loader
#114; bổ sung source binding theo pins W6, factory có dependencies tường minh,
lock request/post-audit và [interface/runbook A3](guides/issue198-text-rrf-service.md).

Suite bốn file đạt **188 pytest tests**, encoder fixtures/Qdrant tạm; byte checker
xác nhận frozen/local inputs đúng hashes, không nạp model/mở reference Qdrant.
[Bằng chứng và giới hạn](evidence/issue198-c3-local-checks.md) tách fixture tests,
readiness thật, latency lịch sử và các bước còn chờ. Không chạy benchmark hoặc
HTTP/E2E mới, không đổi default/image search, frozen artifacts hay reference index.

Code/tài liệu còn local, chưa commit tại mốc ghi. Chờ Quỳnh Anh tiếp nhận interface
và PR vào develop, CI/review/merge theo quy trình; không ghi thay các bước đó hoặc
coi hoạt động Codex là Chi đã trực tiếp demo/model benchmark.

## Chốt hồ sơ W8 và cập nhật sau v1.0.0 — 16/12/2026

Lượt đối chiếu A2 #207 dựa vào Git/GitHub và báo cáo đã có, không chạy thêm
tests hoặc xác nhận thay người thực hiện. Các ghi nhận dưới đây bổ sung
trạng thái, giữ nguyên provenance của bảng lịch sử.

| Thành viên | Công việc và kết quả | Review/bàn giao và giới hạn |
|---|---|---|
| Quỳnh Anh | Điều phối #174 và release v1.0.0 tại 6838392, tổng hợp #173. Sau phát hành thực hiện A1 qua #191/#192, rà API/DB và tiếp nhận main có bản vá. | [Release](https://github.com/Q-Anh2610/SE2026-T03/releases/tag/v1.0.0), [READY API/persistence](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7654370559), [tiếp nhận C3](https://github.com/Q-Anh2610/SE2026-T03/issues/198#issuecomment-7703744468). Giữ review sau tag là bổ sung sau phát hành. |
| Huyền | #177/#179 chốt dataset card, ingestion tests và demo retry/idempotency. 222 unit/8 PostgreSQL trên baseline f0b9962; 4 retry cases mới tại 55825f1. | [Comment tổng kết](https://github.com/Q-Anh2610/SE2026-T03/issues/177#issuecomment-7686903866), được Quỳnh Anh/Khuê nghiệm thu giải thích bằng văn bản. Không nhận đã trình bày trực tiếp hoặc DB đã được chạy lại ở comment mới. |
| Chi | #161 chốt retrieval W8, review A1; C2 #196/#197 đã merge ở 6550813, C3 #198/#202 đã merge ở fd999b2. | [C2](evaluation/issue196-clip-siglip2-comparison.md), [C3 bàn giao](https://github.com/Q-Anh2610/SE2026-T03/issues/198#issuecomment-7699728580), [Quỳnh Anh tiếp nhận A3](https://github.com/Q-Anh2610/SE2026-T03/issues/198#issuecomment-7703744468). Các dòng “chưa commit/merge” trong mục C2/C3 phía trên là mốc local lịch sử. C3 có 188 tests fixtures, không nhận là HTTP/model/E2E mới. |
| Duy | #180/#181 chốt UI và hướng dẫn demo, đã merge tại fa2c459. Đã review UI candidate và bàn giao đóng góp W8. | [Xác nhận tại #173](https://github.com/Q-Anh2610/SE2026-T03/issues/173#issuecomment-7590844058), [guide UI](guides/frontend-w8-demo.md). #180 đóng, D2 chưa được ghi hoàn thành từ C3. |
| Khuê | Hoàn tất #167/#168/#169/#170, kiểm main 7b5e5d6 sau bản vá với 63 focused tests, 20/20 E2E và audit 26 events/10 receipts. Tiếp nhận ingestion và giải thích #177. | [Chốt kiểm main](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7654837892), [đối chiếu #177](https://github.com/Q-Anh2610/SE2026-T03/issues/177#issuecomment-7686637932). Không cộng tests Chi chạy riêng hoặc nhóm demo vốn thuộc suite gốc. |

**A2 đang làm local tại #207.** Quỳnh Anh giao Codex đồng bộ release notes,
ROADMAP, hồ sơ bàn giao, tiến độ/đóng góp và hướng dẫn demo offline. Kiểm tài
liệu và Git được ghi trong bản bàn giao commit, chưa nhận CI/review/merge PR.
Không có thay đổi API/schema/model/index hoặc lần chạy mới benchmark/E2E trong A2.

Lượt diễn tập laptop trước đó được ghi riêng ở [summary offline](evidence/issue207-offline-v1-demo.md).
Codex chạy source v1.0.0 trên dữ liệu sao chép riêng, bổ sung cấu hình phục vụ
preview local và các nút mở/tắt ngoài Git. Không ghi thành người dùng trực tiếp
demo, một deploy máy chủ hoặc chức năng mới đã có trong tag.

## K1 — Test Plan và bàn giao setup bản 200 asset

Codex tổng hợp tài liệu cho [Issue #203](https://github.com/Q-Anh2610/SE2026-T03/issues/203),
do Đoàn Thị Minh Khuê chủ trì. [Test Plan](evaluation/issue203-test-plan.md)
dẫn các lượt kiểm theo đúng source và người chạy. [Runbook](guides/issue203-setup-handoff.md)
ghi pins, cách nhận và xác minh đầu vào cùng giới hạn tái lập. Lượt này kiểm
liên kết tài liệu và SHA-256 của hai ZIP #114, source manifest, frozen config
và protocol #150. Kết quả runtime trong ma trận lấy từ bằng chứng hiện có.
Đầu ra local chờ review và tích hợp theo quy trình repo.

## K2 — Benchmark ảnh same-ID bản 200 asset

Codex thực hiện [Issue #204](https://github.com/Q-Anh2610/SE2026-T03/issues/204)
do Đoàn Thị Minh Khuê chủ trì. Đã khóa 15 ảnh render khác preview trên
candidate200 và đo CLIP thật trên bản sao index #89. Test 9 query đạt
Hit@1 3/9, Hit@5 6/9 và Hit@10 7/9. Kiểm thử local đạt 125 evaluation
tests và 77 unit tests backend liên quan. [Report](evaluation/issue204-image-same-id.md)
dẫn SHA chạy, raw ranking, ZIP ảnh và phạm vi kết quả. Commit local chờ review.

## A3 — API text CLIP+E5/RRF (#215), 17/12/2026

Quỳnh Anh giao Codex tích hợp service C3 vào HTTP trên nhánh
`feat/215-text-rrf-api`. Code `79aca01` thêm mode RRF opt-in, DTO/contributions,
mapping/phân trang, provenance hai nguồn và migration0005; giữ CLIP mặc định
cho service và image API. [Runbook/bàn giao D2](guides/issue215-text-rrf-api.md)
và [bằng chứng](evidence/issue215-text-rrf-api.md) dẫn tests PostgreSQL, smoke
HTTP với CLIP/E5 thật: 20 mẫu, 26 events, kiểm rollback/503 và reference hashes
không đổi. Đây là kiểm chứng do Codex chạy local, chưa nhận là demo của người
dùng, CI hoặc approval/merge. Chưa push/PR ở thời điểm ghi.
Regression backend cuối đạt 1583 tests; file RRF mới nhất đạt 9 tests sau bổ sung
kiểm shutdown chờ request đang chạy. Không cộng các lượt trùng nhau thành tổng.

## C5 — Chuẩn bị inputs/index snapshot1000 (#218), 18/12/2026

Lê Thị Linh Chi giao Codex hỗ trợ khối chuẩn bị trên nhánh
`feat/218-snapshot1000-index`, từ source `dd9ee916e7f757d076e8d3c741d3776a054ee0af`.
Đã rà implementation và đầu vào đã nhận; thêm script chuẩn bị offline tái sử dụng
recipe metadata, tạo ready/corpus/UUID mapping/checksums/config dự thảo, fixture
tests và [kế hoạch C5](guides/issue218-index-plan.md). Chi tự chạy hai file tests
chuẩn bị/corpus trong Git Bash: **33 passed in 1.49s**, theo output đã gửi.
Khối inputs đã commit tại `6fad23868df67ab2988c42c67ea5142bf8578260`; Chi xuất
`prepared-01` đủ 1.000 asset và kiểm **1.009 checksum, 0 mismatch**. Xem
[bằng chứng inputs](evidence/issue218-input-preparation.md). Codex bổ sung module
build/audit C5 riêng và fixtures vectors giả. Chi chạy module mới cùng inputs
và guards E5/C3 cũ: **118 passed in 138.28s (0:02:18)**. Không cộng lượt33
trước vào tổng118; đây là local fixtures, không phải inference hoặc CI.
Module build/audit đã commit `a19a67b`. Khối kế tiếp thêm runner plan/preflight/run,
guards giao việc và ngân sách, smoke trên copies, receipts/đóng gói cùng
[runbook C5](guides/issue218-runner.md). Chi chạy nhóm runner/build-audit:
**36 passed in 13.78s** sau khi Codex sửa thiếu import fixture `package`
(lượt đầu24 passed/12 lỗi setup). Không cộng36 với118 do có tests trùng.
Runner commit `24f140a`, plan/preflight và giao việc lượt đầu đã có. Chi chạy
`build-01`: encode1.000 CLIP assets rồi partial ở kiểm idempotency, E5/smoke0;
preservation flags đều đạt. Codex sửa false-positive do normalization RAM
float32/add và float64/update, giữ exact persisted comparisons; Chi chạy nhóm
runner/build-audit: **38 passed in13.14s**. Luồng adoption/recovery dùng lại vectors
và ngân sách còn lại đã qua nhóm tests recovery/build-audit: **46 passed in16.88s**,
sau sửa lỗi lọc summary gốc khỏi ZIP (lượt trước45 passed/1 failed).
Không cộng các lượt tests trùng. Xem
[bằng chứng partial/recovery](evidence/issue218-partial-run-recovery.md).
Chi commit bản sửa `b1c349b9f66b35cb5002e7dcddb53d26694a5685` và tự chạy
recovery thành công: CLIP/E5 đều đủ 1.000 points, CLIP asset encodes mới 0,
E5 passages 1.000, 7 query encodes/7 searches (5 success/2 valid_empty).
Persistence/idempotency và mọi preservation flag đạt; gói ZIP 33.546.883 bytes,
SHA-256 `a5247b16cd26a2c2dc4cfad2a297c158dd8f7df4c9f78551fbb29747505055ca`.
Codex kiểm độc lập 2.045 checksum entries, không nạp model/mở client. Xem
[kết quả C5](evidence/issue218-c5-index-results.md) và
[hướng dẫn nhận gói](guides/issue218-index-handoff.md). Đủ đầu ra kỹ thuật để
bàn giao #224/#205. Chi đã [công bố gói](https://github.com/Q-Anh2610/SE2026-T03/issues/218#issuecomment-7845764658);
Codex tải kiểm không đăng nhập qua URL `?download=1`, hashes hai phần/checksum
và bytes ZIP ghép lại đều khớp bản local. Còn PR vào develop, CI, approval và merge.
Không benchmark; giữ DB/API/UI/default, frozen200 và output lượt cũ nguyên trạng.

## Bổ sung runtime C5 cho API text/ảnh — #205

Lê Thị Linh Chi giao Codex triển khai adapter opt-in theo yêu cầu của Khuê tại
[#205](https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7898213625),
trên nhánh `feat/205-c5-api-runtime` từ develop `16dd56b`. Tái sử dụng native
manifest/auditor C5, CLIP encoder và hai search services; lifespan dùng chung
encoder/client/store/lock, thêm settings, fixtures tests và
[runbook](guides/issue205-c5-api-runtime.md). Mặc định vẫn tắt; không rebuild
asset vectors, sửa gói #218 hoặc thay factory frozen200.

Phần bổ sung còn local, chưa commit/PR/CI/review/merge. Chi chạy tests mới:
25 passed/2 failed in 40.09s; Codex sửa fixture override mất dependency graph
trong hai ca validation/bootstrap-failure, giữ assertions 400/503. Chi chạy lại:
**27 passed in 15.77s**. Regression tám file đạt **101 passed, 3 skipped in16.25s**;
ba ca RRF/PostgreSQL skip vì thiếu TEST_DATABASE_URL test riêng, không nhận là
đã đạt. Không cộng các lượt trùng; ghi riêng tests mới và regression.
Chưa có lượt model/DB/HTTP thật từ adapter này. Xem
[bằng chứng và giới hạn](evidence/issue205-c5-api-runtime.md). Kết quả build C5,
reconciliation #224 và kiểm chứng runtime mới được ghi tách riêng.

## A4 — CLIP threshold API (#221), 18/12/2026

Quỳnh Anh giao Codex triển khai C4 decision vào text CLIP trên nhánh
`feat/221-clip-query-threshold`, core commit `12c412a`. Bổ sung khai báo ngôn ngữ,
scope/identity guard, bốn trạng thái, phân trang và provenance event; tái sử dụng
migration0005, không đổi RRF/image hoặc bật default. Smoke HTTP với CLIP thật
ghi 9 events và kiểm rollback/503/reference hashes; tests tập trung 78 đạt,
Frontend contract 156 đạt. [Hồ sơ kiểm chứng](evidence/issue221-clip-threshold-api.md)
và [bàn giao D3](guides/issue221-clip-threshold-api.md) ghi phạm vi cụ thể.
Đây là kiểm chứng Codex local, chưa nhận CI/approval/merge hoặc demo người dùng.
Regression backend cuối đạt 1.623 tests, không skip; nhóm explanation/text/image
sau sửa fixture example đạt 55 tests. Không cộng các lượt overlapping thành tổng.

## A5 — PostgreSQL/API snapshot 1.000 (#201), 18/12/2026

Quỳnh Anh giao Codex chuẩn bị phần DB/API trước trên nhánh
`feat/201-snapshot1000-postgres`. Tái sử dụng DatabaseWriter/CLI/migrations/API;
thêm offline cache guard và verifier pinned package #199. DB test riêng nạp đủ
1.000 records hai lượt, IDs/metadata/protected fields khớp; HTTP 20 pages/1.000
detail cùng filters/errors đạt. Tests tập trung 277 đạt, có PostgreSQL guard/
rollback probes riêng. [Report](evidence/issue201-snapshot1000-db.md) và
[runbook/bàn giao](guides/issue201-snapshot1000-db.md) dẫn bằng chứng thật và
reader/tái lập test DB. Chưa push/PR/CI/review/merge; C5 #218 và đối chiếu
manifest–DB–Qdrant còn chờ, chưa đổi default hoặc nhận benchmark 1.000 đã chạy.

## Duy — D2, D3, README và favicon, 18–20/12/2026

Nguyễn Văn Duy ([@nvndy27](https://github.com/nvndy27)), Claude Code hỗ trợ. Cả bốn PR
đã được Quỳnh Anh approve và merge vào `develop`; chưa đưa lên `main` tại lúc ghi.
Kết quả test là lượt local ghi trong từng PR, không chạy lại khi viết mục này.

| Việc | Issue/PR | Kết quả + kiểm thử | Còn thiếu |
|---|---|---|---|
| D2 hiển thị kết quả CLIP+E5/RRF | [#220](https://github.com/Q-Anh2610/SE2026-T03/issues/220), [PR #223](https://github.com/Q-Anh2610/SE2026-T03/pull/223) merge `906b9de` | Điểm RRF, đóng góp theo nguồn, contract tests; typecheck/eslint/build đạt, vitest 630/630 | Không chạy backend sống; UI đã đọc response thật của #215 qua [PR #236](https://github.com/Q-Anh2610/SE2026-T03/pull/236), vitest 650/650, chờ review |
| README, giấy phép, bảo mật | [#225](https://github.com/Q-Anh2610/SE2026-T03/issues/225), [PR #227](https://github.com/Q-Anh2610/SE2026-T03/pull/227) merge `fcb3d4b` | README mới kèm 3 ảnh, `LICENSE` (MIT), `SECURITY.md`, `CODE_OF_CONDUCT.md`; kiểm liên kết nội bộ | Không; cả nhóm đồng ý MIT trên group chat (Duy xác nhận 21/12) |
| Favicon | [#228](https://github.com/Q-Anh2610/SE2026-T03/issues/228), [PR #229](https://github.com/Q-Anh2610/SE2026-T03/pull/229) merge `0879455` | SVG, ICO, biểu tượng iOS; build và eslint đạt, `/favicon.svg` trả 200 | Không; Duy xem icon trên tab Firefox ngày 21/12 |
| D3 trạng thái ngưỡng CLIP | [#232](https://github.com/Q-Anh2610/SE2026-T03/issues/232), [PR #233](https://github.com/Q-Anh2610/SE2026-T03/pull/233) merge `16dd56b` | Thông báo riêng khi bị ngưỡng loại, kiểm contract với 2 response thật của #221; typecheck/eslint/build đạt, vitest 648/648 | Chưa kiểm trực quan; UI chưa gửi `query_language` nên người dùng chưa thấy thông báo này |

### Cải thiện query tiếng Việt — #240 (local, chưa merge)

Lê Thị Linh Chi (@LLC536): module dịch Việt–Anh opt-in dùng lại CLIP/index C5,
cache/provenance/version guards, fixture tests, protocol và runner validation
retrieval riêng. Khuê bàn giao 12 query/12.000 qrels validation tại #240; bản
nhận đã đối chiếu ZIP và hashes CSV/receipt. Operator chạy **122 tests đạt / 53,23 giây**;
8 file translator cache khớp hashes, dependencies đã pin. Preflight còn thiếu RAM
(1,08 GiB trống / tối thiểu 2 GiB), chưa chạy model/validation, chưa có PR hoặc
kết luận cải thiện. [Bằng chứng local](evidence/issue240-local-checks.json). [Runbook và giới hạn](guides/issue240-vi-query-retrieval.md).
API/UI và test độc lập tiếp tục theo owner sau bàn giao; OOD ngoài phạm vi.

Bổ sung runner nhẹ v2 trước model run: gate RAM một lần trước worker,
coordinator không import runtime retrieval; giữ nguyên gate 2 GiB, cap 3 GiB/
600 giây, native worker audits và protocol chất lượng. V1/evidence lịch sử giữ
nguyên. Bản sửa v2 đang local, chờ fixture tests và validation của operator.

Kết quả #240 v2: operator chạy 15 tests runner đạt / 0,72 giây và một lượt model
validation thành công (36 service calls, 6 generations, không rebuild). Việt
Recall@10 13,54%→38,89%, nDCG@10 10,17%→38,84%; ranking Anh/cache ổn định,
reference giữ nguyên. Audit offline 12.000 qrels/36 samples/14 source hashes đạt.
Peak worker tự báo ~0,96 GiB; không dùng số 4 MiB của supervisor để kết luận RAM
hoặc xác nhận RSS guard realtime. [Report](evaluation/issue240-vi-query-validation.md)
và [ADR](adr/0002-vi-query-translation.md). Chưa có PR/CI/owner review/tích hợp
API/UI hoặc test độc lập; không cộng hai lượt fixture tests có phần trùng.

### OOD text C5 tiếng Việt — #244 (local, fixture tests đạt)

Lê Thị Linh Chi (@LLC536), Codex hỗ trợ: triển khai decision/eligibility riêng
ở tầng retrieval qua pipeline dịch #240, native C5 binding/audit, policy có hash
và mặc định tắt; giữ nguyên guard C5/schema/ngưỡng C4. Soạn tests synthetic,
protocol trước model run, input lock/runner40 calls và RSS PID/peak crosscheck.
Operator chạy hai file tests mới: **69 passed in 3.25s**. Chưa chạy model,
chưa xác minh enforcement RSS và chưa có số FR/FA/coverage.

Kiểm kê tái sử dụng6 query Việt ID/positives #240; soạn34 draft để review,
chưa coi draft là nhãn. Còn thiếu review/receipt final cho10 ID,16 OOD,
4 snapshot_missing,4 ambiguous. Giữ policy tắt, threshold null; không tune
theo test K3 đã công bố hoặc dùng score/ranking #240 chọn threshold. C4/#240 và
index/reference giữ nguyên; không rebuild/encode asset hoặc nhận API/UI/CI/
test độc lập của owner. [Kiểm kê/giới hạn](evaluation/issue244-ood-validation.md),
[runbook/interface/bàn giao](guides/issue244-vi-ood-policy.md). Nhánh do operator
tạo: `feat/244-vi-ood-policy`, nền `41b8e635f9ad4de88941e067868bb2c65c0fd792`;
chưa commit/PR/review/merge và chưa đánh dấu Issue hoàn tất.

### #244 — protocol v2 theo nhãn đã review (local, fixture tests đạt)

Chi tiếp nối sau PR247 trên nhánh `feat/244-ood-calibration-v2`: tạo protocol v2
15 ID/16 OOD/5 snapshot_missing/4 ambiguous trước model run, giữ nguyên v1,
6 seed, identity, signal/grid/rate targets và ngân sách40 query. Sửa validator,
runner source receipts, mẫu số metric và tests chống dùng lại định mức v1.
Thông báo ZIP final đã có; còn kiểm bytes/hash/schema rồi khóa input. Chưa có
model output; operator đã chạy73 tests v2 đạt trong3,26 giây,
không cộng với69 tests v1. Policy tiếp tục tắt.

Đã nhận gói final #244 từ comment8072550706, ZIP hash khớp; kiểm tĩnh counts/
groups/seed/positives và receipt đạt. File input nguyên byte giữ trong ignored
`data/processed/issue244/inputs-01/`; tests v2 đã đạt73 passed in3.26s,
chưa lock/model.

Operator khóa input v2 thành công trước model run; protocol SHA-256
`74aac20bc0a27dd60e5263e5ef2a5f7f29731c120d6659f9bb0d7f1b6681c6aa`.
Chưa có preflight/model output hoặc kết luận quality OOD mới.

### #244 — lượt v2-01 và sửa PID supervisor (local)

Operator chạy40 query thành công theo source22fb927; lượt bị từ chối nghiệm thu
vì supervisor đo launcher11456 thay worker22312. Số~4 MiB bị loại; peak~0,96 GiB
chỉ là worker tự báo, không xác nhận enforcement. Reference/source giữ nguyên.
Grid chẩn đoán0/201 điểm đạt; policy tắt, threshold null. Giữ receipts/claim gốc,
không rerun model. Chi sửa handoff/ancestry/process handle và bổ sung tests nhỏ
không nạp model. Operator chạy **82 passed in2.62s**, gồm Windows tiny-worker
PID/memory; không cộng với73 tests cũ và không nhận model v2-01 đã nghiệm thu.
Xem [evidence và giới hạn](evidence/issue244-validation-v2-incomplete.json).

### #244 — chuẩn bị lượt nghiệm thu bổ sung được cho phép (local)

Chi chọn phương án 1 theo comment8074276358: thêm đúng một slot40 query,
giữ nguyên input lock, grid, budget tài nguyên, pipeline và supervisor của
947d318. Bổ sung biên bản ngân sách riêng và admission/claim độc quyền; không
xóa/reset claim cũ hoặc tự retry. Source mới chỉ đổi runner admission/metadata,
không đổi model/index/nhãn/selector. Operator chạy **95 passed in5.06s**,
ba file tests #244; không cộng với82 tests có phần trùng. Chưa chạy model bổ sung;
policy tiếp tục tắt và chưa tích hợp HTTP theo quyết định API owner. Lượt v2-01 vẫn
giữ nguyên là chẩn đoán không nghiệm thu RSS.

### #244 — validation v2-02 hoàn tất, giữ policy tắt (report local)

Operator chạy đúng một lượt bổ sung trên source `5a913e1cc09b2d62e4a690a9cb084a19406769dd` theo ngân sách
comment8074276358, cùng input lock v2/40 query. Runner validation_complete;
worker20524 được đo đúng handle/ancestry,265 phép đo, peak1.028.755.456 bytes
khớp self-report, wall27,16s; gates source/reference/RSS đạt.40 calls/encodes/
generations,0 lỗi/asset encode/rebuild. Coverage100%,0/201 điểm grid đạt FR=0,
FA<=10%; kết luận giữ policy tắt, threshold null. ID known-positive Recall10
29,68%, binary nDCG10 23,71% khi policy giữ tắt; không là test độc lập.

Codex kiểm artifacts offline:21 source hashes,10 raw files,40 samples và201
điểm grid/quality; không chạy model/tests hộ operator. Tests trước đo do operator:
95 passed in5.06s. Gói `issue244-validation-v2-02-complete-evidence.zip` có48 checksum
nội bộ, giữ exact source đo và history; không Qdrant/weights. Hồ sơ cuối đã soạn,
chờ operator commit/đăng PR và reviewer; chưa ghi CI/approval/merge mới. API/UI
giữ nguyên theo quyết định owner. [Report](evaluation/issue244-ood-validation.md)
và [evidence](evidence/issue244-validation-v2-complete.json).
