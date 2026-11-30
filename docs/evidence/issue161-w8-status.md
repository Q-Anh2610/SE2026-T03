# W8 #161: kiểm chứng, blockers và cập nhật theo bằng chứng

Snapshot kiểm chứng ban đầu ngày 30/11/2026 (UTC+7), phần Chi: nhánh
`docs/161-retrieval-handoff`, nền code `fb9d0b22af794e795545ec7d3b94f0e440d564d3`;
301 fixture tests/verifier chạy khi tài liệu chưa commit.
Source/branch/clean status trước khi tạo nhánh lấy từ output Git người dùng cung
cấp, không phải agent tự chạy Git. [Inventory](issue161-artifact-inventory.json)
ghi hashes source modules/pins của snapshot ban đầu; không sửa inventory/raw
reports để gán commit hoặc trạng thái approval/merge mới.

## Cập nhật sau PR tài liệu #162 và gate demo

- [#162](https://github.com/Q-Anh2610/SE2026-T03/pull/162) có head `e45aad9ed837edb8721689f38cedbdd1dd5fb7b6`,
  [Quỳnh Anh Approve](https://github.com/Q-Anh2610/SE2026-T03/pull/162#pullrequestreview-6113903954)
  và merge vào develop tại [1751e61](https://github.com/Q-Anh2610/SE2026-T03/commit/1751e6193bb1b6b5abbdb6391fb11bf640b1969e).
  GitHub có 6/6 check runs success trên head: [CI](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/46414406869),
  [contract/frontend](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/46414406995),
  [Docker](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/46414407050),
  [branch policy](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/46414407077).
  Danh mục required checks chưa xác minh riêng qua API cấu hình; không suy từ merge.
- Người dùng đã cập nhật checklist [#161](https://github.com/Q-Anh2610/SE2026-T03/issues/161)
  và [comment sau merge #162](https://github.com/Q-Anh2610/SE2026-T03/pull/162#issuecomment-7281519728).
  #161 còn mở, ô smoke/demo và required checks chưa tích.
- [Duy đã xác nhận UI trên 2cd0e5a](https://github.com/Q-Anh2610/SE2026-T03/pull/159#issuecomment-7278034570)
  ở phạm vi text/image-first, kết quả/phân trang desktop/mobile và Phù hợp.
  Không phù hợp chưa kiểm; formal Approve #159 chờ Ready. Không ghi Duy chưa phản hồi.
- #159 vẫn Open/Draft tại 2cd0e5a, chưa merge. Phạm vi Chi chốt: **chỉ chạy smoke/demo
  sau khi source runtime được tích hợp vào develop**. Merge #162 là docs, không phải runtime.
- Nhánh nối tiếp `docs/161-demo-evidence` được người dùng tạo từ origin/develop
  1751e61; chưa có commit/PR mới cho phần cập nhật này tại thời điểm chuẩn bị.

Kiểm đầu vào local mới: [preflight JSON](issue161-demo-input-preflight-20261130.json).
200/200 preview khớp SHA-256, source/ready manifests khớp pins, 200 asset IDs và
200 preview hashes duy nhất. Cache đúng CLIP revision có config/tokenizer/processor
và pytorch_model.bin; chỉ kiểm sự hiện diện, không đọc weights/nạp model. Reference
storage có meta.json nhưng không mở client/storage. Không chạy retrieval/benchmark.

Công cụ chưa kết nối được Docker Linux engine (named pipe không có), và path
data/runtime/issue149 không hiện diện trên máy Chi. Đây là quan sát local, không
kết luận môi trường của Khuê/Duy hoặc các runtime paths khác không tồn tại. Chưa
chứng minh readiness DB/index/API/UI hoặc demo đạt. Không tự khởi động/dọn stack,
copy storage đang có writer, tải model hay rebuild để vượt gate.

## Kiểm tra frozen artifacts và byte preservation

Đã chạy trên checkout thật, Python backend 3.13.7:

```bash
backend/.venv/Scripts/python.exe -B scripts/verify_issue114_frozen_config.py --repo . --expected-sha256 1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5 --local-inputs
```

Exit 0, `status=frozen_config_verified`, `local_inputs_verified=true`;
`models_loaded=false`, `live_qdrant_verified=false`, `benchmark_executed=false`,
`test_authorized=false`. Không diễn giải flag cuối thành thiếu handoff lịch sử
hoặc quyền chạy lại test: CLI không xác minh review/approval GitHub.

Đối chiếu SHA raw bằng Python: 10 tracked bindings trong frozen config, 7 local
bindings và 10 entries trong W7 CHECKSUMS khớp. Inventory ghi 46 file lịch sử/source
đã đọc; không mở Qdrant storage, model cache hay chạy held-out queries. Kiểm lại
toàn bộ 46 hashes sau áp dụng tài liệu là gate trước bàn giao diff; kết quả kiểm
được ghi trong báo cáo kiểm tra đi kèm payload.

## Regression fixture W8 mới

Kết quả: **301 passed, 0 failed/errors/skipped**, pytest 98.60 giây.
JUnit ghi duration 98.588 giây. Môi trường Windows 11 build 26200, AMD64,
Python 3.13.7, pytest 9.1.1, torch 2.8.0, transformers 4.57.1,
qdrant-client 1.15.1, pydantic 2.14.1. Không nạp model weights, không socket
HTTP thật, không DB thật hoặc Qdrant server. Qdrant memory/local trong các fixture
là dữ liệu tổng hợp riêng ở temp mới, không phải active/reference index.

Tập kiểm tra gồm đúng bảy file sau, không cộng lượt bị dừng hoặc các lượt W7:

```bash
PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 backend/.venv/Scripts/python.exe -B -m pytest -c backend/pytest.ini -p no:cacheprovider \
  backend/tests/unit/test_search_filters.py \
  backend/tests/unit/test_qdrant_store.py \
  backend/tests/unit/test_index_manifest.py \
  backend/tests/unit/test_image_search.py \
  backend/tests/unit/test_experimental_text_search.py \
  backend/tests/unit/test_rrf.py \
  backend/tests/unit/test_issue114_frozen_config.py \
  --basetemp "${W8_TEST_TMP:?Đặt temp mới riêng cho lượt kiểm tra}" \
  --junitxml "${W8_JUNIT:?Đặt file report mới ngoài repo}" --tb=short -q
```

Lượt công cụ dùng executable của backend .venv, cùng options/tập test trên và
paths temp/JUnit tuyệt đối trong workspace chat. Gói bàn giao có JUnit gốc
`issue161-regression.xml`, SHA-256 `0b93cd7f55d108d5c262e70fe75766d47fafc62dc4eb7c4699d2db1377609b51` (không commit raw JUnit vào repo).
Bao phủ filters AND/missing metadata, exact cosine/ordering/dedup/empty,
manifest/encoder/model/index mismatch, RRF ties/no fallback và frozen policy/bytes.

Lượt đầu chọn thêm `test_image_index_manifest.py` đã xuất hiện errors/failure
nhưng bị dừng trước kết luận/JUnit. Khi đọc sâu helper, phát hiện builder gọi Git
gián tiếp (`rev-parse`, `status`) để ghi provenance; điều này không phù hợp quy
ước người dùng tự chạy mọi lệnh Git. Không coi lượt đó passed, không cộng vào 301,
không kết luận nguyên nhân các lỗi khi chưa có traceback đầy đủ. Không sửa tests,
assertions hoặc raw hashes để ép pass. Nhóm này được tách khỏi lượt agent và để
người dùng chạy trong terminal nếu cần; chưa có kết quả mới cho nhóm đó.

Kết quả 301 là một nhóm kiểm tra xác định trên nền develop, không phải full suite,
CI, regression trên candidate #159, smoke model thật hoặc demo W8.

## Evidence kế thừa, không chạy lại

| Evidence | Trạng thái được kế thừa | Giới hạn |
|---|---|---|
| #114/#130, ADR/config W6 | Đã khóa lựa chọn/pins; #128/#133 báo cáo held-out sau khóa | Text fusion evaluation không phải API CLIP; không tune lại |
| #135/#144 | Chi rebuild CLIP/E5 200/200 và 310 regression; Khuê tái lập độc lập và review mapping PASS | Không đổi raw pending/authorization; chưa có binding benchmark/activation mới |
| #148/#152 | Docker infrastructure đã kiểm/merge | Search/feedback mặc định mock; không phải semantic E2E |
| Timing Chi `830189e` + #159 | Source timing đã tích hợp vào candidate `2cd0e5a` | Không cherry-pick/tạo PR timing trùng |
| Khuê runtime trên `2cd0e5a` | Full 16/16; text-first 1/1; image-first 1/1; audit và fingerprint giữ nguyên | Không gán cho develop/main hoặc Chi tự chạy; chưa chứng minh SLA/độ ổn định cold-start |
| Chi/Quỳnh Anh review #149; Duy comment #159 | Chi hoàn tất review encoder/search; Quỳnh Anh xác nhận API/DB; Duy đã xác nhận UI source mới trong phạm vi bàn giao | Còn UI Không phù hợp, formal review khi Ready và nghiệm thu/tích hợp; không ghi các owner chưa phản hồi phần đã xác nhận |

Nguồn chi tiết và links review ở [tổng kết](../evaluation/issue161-retrieval-summary.md)
và [bàn giao source/index](../guides/issue161-w8-retrieval-handoff.md).

## Blockers và người phối hợp

| Việc còn chờ | Owner/phối hợp | Issue/PR gốc và bước tiếp theo |
|---|---|---|
| Chốt tích hợp runtime; candidate #159 vẫn Open/Draft | Quỳnh Anh, reviewer được giao | [#159](https://github.com/Q-Anh2610/SE2026-T03/pull/159), [#147](https://github.com/Q-Anh2610/SE2026-T03/issues/147); xử lý #160 sau #159, không merge chồng |
| UI Không phù hợp và formal review #159 | Duy + Quỳnh Anh chốt phạm vi | [Duy đã xác nhận UI 2cd0e5a](https://github.com/Q-Anh2610/SE2026-T03/pull/159#issuecomment-7278034570); còn Không phù hợp chưa kiểm và formal review chờ Ready; không yêu cầu lặp các ca đã đạt |
| Source runtime đã tích hợp, index/môi trường và demo mới | Chi + Quỳnh Anh/Khuê/Duy | [#161](https://github.com/Q-Anh2610/SE2026-T03/issues/161); chờ runtime vào develop theo phạm vi đã chốt, sau đó theo [demo guide](../guides/issue161-search-demo.md); đầu vào local đã preflight, Docker/runtime riêng chưa sẵn sàng |
| Nghiệm thu E2E tổng thể/cold-start | Quỳnh Anh + Khuê, các owner | [#149](https://github.com/Q-Anh2610/SE2026-T03/issues/149), #147; giữ lỗi lịch sử, chỉ bổ sung ca owner chỉ rõ, không lặp nguyên bộ đã đạt |
| Báo cáo hiệu năng W7 | Khuê | [#150](https://github.com/Q-Anh2610/SE2026-T03/issues/150); timing chẩn đoán không hoàn tất benchmark này |
| PR tài liệu #162 và phần nối tiếp demo | Chi tự thao tác Git/GitHub, reviewer khác tác giả | #162 đã Approve/merge, 6/6 check runs trên head thành công; #161 còn mở, required checks chờ xác nhận danh mục và smoke/demo còn thiếu |
| Release/main/M7 | Quỳnh Anh + Khuê theo phân công | [#146/#154](https://github.com/Q-Anh2610/SE2026-T03/pull/154); ngoài phạm vi nghiệm thu W8 phần Chi |

## Cách cập nhật checklist #161/PR

Không tự sửa GitHub. Bảng dưới giữ điều kiện bằng chứng cho từng tiêu chí;
trạng thái đã cập nhật sau #162 được ghi ở phần đầu. Các mục đủ bằng chứng đã
được người dùng tích; local không thay CI/review/merge. Smoke/demo còn thiếu.

| Tiêu chí #161 | Bằng chứng hiện có | Phần cần giữ rõ khi cập nhật |
|---|---|---|
| Source/SHA/môi trường/phạm vi | Bàn giao source và môi trường regression trên fb9d0b2 | Source/index demo cuối còn chờ; không tuyên bố release |
| Bảng versions/model/index | Inventory và bảng runtime/W6/W7 đầy đủ cho snapshot hiện tại | Gắn commit/PR thật; dòng index demo vẫn pending |
| Bảo toàn frozen/raw, mapping nếu có | Verifier và byte inventory khớp; không tạo binding mới | Mapping W7 review kế thừa, authorization lịch sử giữ nguyên |
| Tổng kết thí nghiệm/giới hạn | ADR + reports có nguồn, validation/test/boundaries tách rõ | Gắn tài liệu đã push, không ghi chạy benchmark mới |
| Regression/smoke phù hợp | Nhóm fixture 301 + verifier local pins; smoke/evidence W7 kế thừa | Giữ chưa hoàn tất nếu yêu cầu smoke trên source bàn giao cuối chưa đáp ứng |
| Hướng dẫn và bằng chứng demo | Kịch bản đã có | **Chưa tích**: chưa có lượt text/image/empty W8 mới |
| Tồn đọng có owner/status/link | Bảng blockers trên | Cập nhật khi source/UI/CI thay đổi |
| Bàn giao docs/contributions bằng link thật | #162 đã Approve/merge, có link commit/PR thật; người dùng đã cập nhật #161 | Đã bàn giao phần tài liệu; phần demo vẫn còn chờ |

PR #162 đã có local checks, 6 check runs thành công, formal Approve và merge
được quan sát riêng. Ô required checks chưa tích vì chưa xác minh danh mục; không
đánh đồng với 6 check runs. Các PR runtime/nối tiếp có head/checks/review riêng.
Không đóng #161, #147/#149, milestone hoặc phát hành tag khi smoke/demo còn thiếu.
