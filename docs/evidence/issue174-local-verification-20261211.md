# Kiểm chứng local bổ sung cho release #174 — 10–11/12/2026

**Kết luận:** các kiểm tra local cuối cùng đạt; **chưa đủ điều kiện tạo tag/release**.
Đây là lượt Codex thực hiện theo yêu cầu Quỳnh Anh, không xác nhận một buổi
người dùng trực tiếp trình bày. [Evidence JSON](issue174-local-verification-20261211.json)
ghi counts, versions, SHA-256 của raw và các lần thử chưa đạt.

Các kết luận bàn giao bên dưới giữ thời điểm lượt kiểm này. Trạng thái hiện
hành: [Chi đã bàn giao 10 request, Khuê đã tiếp nhận và Quỳnh Anh đã chấp nhận
tồn đọng 503 có điều kiện](../release/issue170-503-known-issue.md).
Đây là cập nhật hồ sơ, không phải một lượt runtime mới.

## Source và môi trường

- Code kiểm: `e966385d3a0f683a520861ded43bba49400f7a98`, nhánh
  `docs/174-release-notes-evidence`, sạch trước khi chạy. Commit này chỉ thêm
  docs trên develop `56fd6fd14568255a05f24081dbc20d3f748ff36e` đã chứa PR #187.
- Backend/evaluation tests và Docker build dùng checkout LF sạch của **cùng
  commit**. Bốn file API/core diagnostics trong container có hash khớp checkout LF.
  Không đổi source ứng dụng, tests, dependencies, migrations, timeout hoặc retries.
- Máy Windows 11/Python 3.13.7/Node 24.19.0, dùng lại cache/dependencies và máy
  cá nhân hiện có. Docker 29.8.2, Compose 5.6.0; không gọi đây là máy vật lý mới.
- Project riêng `issue174-demo-20261210`: PostgreSQL 18552, Qdrant 18553,
  backend 18555, frontend nginx 18556, tất cả bind loopback. Volumes/DB/collection
  riêng; database regression khác database E2E. Runtime CPU đặt OMP/MKL=4.
- Host torch `2.8.0`, container CPU torch `2.8.0+cpu`; transformers `4.57.1`,
  qdrant-client `1.15.1`, Pillow `13.0.0`. Đây không phải môi trường benchmark mới.

## Inputs và giới hạn binding

Encode mới **200/200** preview offline, failed=skipped=0, CLIP revision
`3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`, 512D. Source candidate200 giữ SHA-256
`9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd`.

Máy hiện có inputs local #138, không có gói #87 nguyên bản mà Khuê đã dùng.
Tạo **bản sao ready mới** đổi trường `checksum` thành `preview_sha256`;
metadata, IDs và preview bytes giữ nguyên. Ready mới có SHA-256
`0293c2dd4929f7b202225dbaf70ec52c800b8042b33cc2ef5352fefd99cf23da`,
khác ready #170 `050ebe41f3a33dec671a879b165ee3ecf68b914c20f5f1b62051a643d11143b3`.
202 file nguồn/ready/preview local trước–sau không đổi.

Index `issue174-demo-af6b734087de`, collection mới
`issue174_39741786d15f4f82af96d5d3be4d8515`; dùng
`clip-text-exact-all-filtered-v1-k200` và `image-exact-all-filtered-rgb-v1-k200`.
**Lượt này kiểm chức năng trên index riêng, không thay binding/nghiệm thu gốc
#169/#170**, không activate index sản phẩm và không dùng sample5/snapshot354.

## Kết quả cuối cùng

| Nhóm kiểm | Kết quả | Phạm vi |
|---|---|---|
| Backend pytest, checkout LF + PostgreSQL thật | **1499 passed**, 0 skip/failure/error, 302.425 s theo JUnit | Bao gồm tests diagnostics/DB; encoder/Qdrant trong nhiều tests là fixtures |
| Evaluation regression, checkout LF | **34 passed**, 0 skip/failure/error | Không phải benchmark inference |
| Frontend typecheck/lint/build | Exit 0 | Source không đổi |
| Frontend coverage, lượt chạy tuần tự | **616 passed**; statements 99.45%, branches 98.17%, functions 99.63%, lines 100% | Giữ nguyên thresholds |
| E2E fixture desktop/mobile | **52/52**, 0 skip/flaky/unexpected, retries=0 | HTTP interception; không cộng vào E2E thật |
| Docker build/start + verifier hạ tầng | Đạt; 4 dịch vụ healthy, migration exit 0/revision 0004; UI/proxy/OpenAPI/DB/Qdrant đạt | Verifier chạy thành công với PowerShell 7.6.9 |
| Walkthrough HTTP API/DB thật | **19 HTTP checks**; 7 events/4 feedbacks được đối chiếu PostgreSQL kết nối mới READ ONLY | Text/image, AND filters, detail/page/empty, true/false feedback, validation |
| First request sau restart backend riêng | Image 200; text 200 | 2 quan sát chức năng, không suy p50/p95/SLA |
| E2E semantic thật qua nginx | **20/20**, 0 skip/flaky/unexpected, 1 worker, retries=0, 51.458 s | Desktop/mobile, CLIP/Qdrant/PostgreSQL thật |
| Audit E2E READ ONLY | **26 events/10 receipts**, đủ **4 UI âm**; 200 Qdrant points/IDs/payload versions khớp | DB tổng có 200 assets/37 events/14 feedbacks; không nhận toàn bộ 37 events đã được audit độc lập |
| Frozen W6 | Đạt trên checkout LF, hash đã khóa `1e196205…08d5` | Chỉ tracked pins, không nhận local frozen inputs đã được kiểm |
| Archive evaluation W8 | 54 queries/178 calls khớp; **66 protected files** không đổi | Tính lại archive lịch sử, không chạy model/benchmark mới |

Lệnh chính đã chạy: `python -m pytest -q` trong `backend/` checkout LF;
`python -m pytest -q -c evaluation/pytest.ini evaluation/tests` từ root checkout LF;
`npm run typecheck`, `lint`, `test:coverage`, `build`, `npm exec -- playwright test`,
`npm run test:stack`; verifier Docker, frozen config, archive audit và
`scripts/audit_w7_e2e.py --require-ui-negative` hiện có. JUnit/raw giữ ở thư mục
local nêu trong JSON. Runner điều phối local không được đưa vào Git; tái lập
theo [runbook E2E](../guides/e2e-search-w7.md) với **inputs/binding được owner chấp thuận**.

## Các lần thử chưa đạt được giữ riêng

1. Runner ban đầu truyền nhầm môi trường service thật vào pytest, dẫn tới
   nạp CLIP ngoài ý muốn và Windows access violation (`3221225477`). Đã tách
   môi trường regression khỏi stack thật; không ghi lượt crash là tests passed.
2. Checkout Windows CRLF: 1491 passed/8 failed do raw hash/byte count benchmark.
   Chạy lại toàn bộ trên checkout LF cùng commit đạt 1499/1499; không sửa các hash
   đã khóa hoặc ghi đè inputs trong checkout người dùng.
3. Lượt coverage đầu có 480 tests đạt nhưng 8 worker-start errors, coverage
   không đạt. Chạy lại tuần tự đạt đầy đủ 616 tests, giữ thresholds và log cũ.
4. Docker build đầu lỗi `esbuild ETXTBSY` tại `npm ci`; build tuần tự từ checkout
   LF thành công. Không chỉnh Dockerfile/dependency để bỏ bước cài hoặc kiểm tra.
5. Wrapper Windows PowerShell 5.1 trả exit 0 nhưng **report failed** do không
   resolve được `Get-FileHash`. Không nhận exit 0 đó là nghiệm thu. Chạy lại
   verifier nguyên bản bằng PowerShell 7 với lỗi terminating, report đạt.

## Kết luận 503 và bàn giao

Trong log của lượt stack này có **43 POST search: 37 HTTP 200, 6 HTTP 400 chủ
đích**, không thấy 503/5xx hoặc trường `search_failure`. Lượt đã đạt không xác
minh nguyên nhân request lỗi gốc `be5694f1-c506-4379-9dbf-d638755fb475` của #170.
Ảnh query nằm trong index; không suy chất lượng ảnh ngoài tập hoặc hiệu năng.

- **Chi:** kết luận điều tra/disposition 503 gốc còn chờ; review compatibility
  diagnostics và bàn giao stack trên 56fd6fd đã có. Xem bổ sung bên dưới;
  không yêu cầu làm lại những phần này như thể chưa hoàn thành.
- **Khuê:** review kết quả bổ sung và phạm vi binding mới; phối hợp kiểm trên
  binding/candidate được chấp thuận và đúng SHA main sau tích hợp cần thiết.
  Lượt local này không tự thay xác nhận độc lập của Khuê.
- **Quỳnh Anh:** tiếp nhận kết luận blocker, tổng hợp/tiếp nhận demo nhóm ở #173,
  đối chiếu source/CI/review và quy trình PR develop → main trước khi chốt tag.

Đã dừng đúng project test, giữ containers/volumes/raw. Drupal/Superset được tạm
dừng theo đồng ý của người dùng; không xóa dữ liệu môn cũ. Chưa tạo tag/release,
chưa đóng #170/#174 và không dùng tests local để tích CI/approval/main acceptance.

## Tiếp nhận báo cáo stack mới của Chi tại #170

[Chi đã bàn giao](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7593134675)
một lượt thật trên develop `56fd6fd`: 20/20 desktop/mobile, 1 worker/retries=0,
70.633 s, audit 26 events/10 receipts gồm 4 UI âm; không tái hiện 503.
Ready hash **050ebe41…43b3** của gói gốc được giữ trong lượt của Chi, khác lượt
local mới ở report này. Không gộp hai lượt thành một suite hoặc một binding.

Đã tải ZIP 140980 bytes, đối chiếu SHA-256
`e926646ba5204f89c0692da125b27f5340d0e6c38a061176afcbd5a83e5ccc1c`,
kiểm **33/33 checksums**. Đối chiếu 687 Git tree entries và hash checkout bytes
theo policy raw/LF projection; kiểm liên kết hash E2E report → audit, manifests,
versions, collection, 10 receipt IDs duy nhất và 8 UI receipts. Các số liệu
API/DB trong report nhất quán ở phạm vi đã rà.

[JSON review bàn giao](issue174-chi-handoff-review-20261211.json) phân biệt
review archive với kết nối DB thật: **không kết nối hoặc chạy lại DB/stack máy Chi**,
không tự xác minh per-response request-ID/event vì HTTP attachment thiếu headers.
Chi đã hoàn thành subcheck chạy stack và bàn giao. Còn Khuê tiếp nhận/review,
Quỳnh Anh chốt hướng xử lý/disposition lỗi cũ và các gate release/main/tag;
không tiếp tục ghi chung chung “chờ Chi chạy stack”.
