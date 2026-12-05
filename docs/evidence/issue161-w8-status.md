# W8 #161: kiểm chứng, trạng thái và phần bàn giao còn lại

Cập nhật 01/12/2026 (UTC+7). Owner Chi. Runtime đã tích hợp trước khi chạy:
[#159](https://github.com/Q-Anh2610/SE2026-T03/pull/159) merge `0a61806`,
[#164](https://github.com/Q-Anh2610/SE2026-T03/pull/164) merge
`281f50b56f556a1feb0e5340793878740644e493`. GitHub develop vẫn ở SHA này khi
đối chiếu. [#147](https://github.com/Q-Anh2610/SE2026-T03/issues/147) và
[#149](https://github.com/Q-Anh2610/SE2026-T03/issues/149) đã đóng.

## Lượt W8 mới đã thực hiện

Người dùng tự tạo nhánh `test/161-search-demo` từ origin/develop, tự chạy lệnh
model và xác nhận working tree sạch. Source measured là `281f50b`, dirty=false;
runner ở ngoài checkout. File runner được công bố sau với cùng SHA-256, không
gán phép đo cho commit tài liệu/tool tương lai. [Evidence mới](issue161-demo-20261201.json)
ghi môi trường, versions, input, request/event IDs, selected phase logs và hashes raw artifacts.

| Kiểm chứng | Kết quả | Phạm vi |
|---|---|---|
| Regression source tích hợp | **390 passed**, 0 errors/failures/skipped, pytest 114.48 s | 15 unit files + 5 integration files; encoder fixture, PostgreSQL test thật; không nạp weights hoặc chạy Git |
| Startup CLIP CPU offline | Text/image adapters ready; **12.509 s**, gồm warmup | `service/service`, mock=false; không phải cold-first request test |
| Demo text/image/empty | **3/3 HTTP 200**; 6/6/0 results | Ba requests tuần tự sau readiness, timeout 15 s, retries=0; không browser UI |
| Persistence demo | **3/3** event/query/filter/versions/result IDs khớp | Kết nối PostgreSQL mới với transaction READ ONLY; không dùng response 200 thay audit |
| Request trace | **3/3** X-Request-ID nối request.completed có phases | API/retrieval spans lồng nhau; không cộng thành tổng latency |
| HTTP regression thật | Text 5 events; image 6 cases + recovery; tổng **15 events** kể cả 3 demo | Pagination/detail/filters/empty/versions; invalid input 400, missing collection 503, event failure 500, recovery 200 |
| Index/reference | Hai bản sao **200 points**, fingerprint trước/sau bằng nhau; **207 files** hash giữ nguyên | Không mở reference bằng QdrantClient; không rebuild/index writer/reindex |

Test files, hashes, raw-artifact hashes và số status request được ghi trong JSON.
JUnit mới giữ ngoài repo, SHA có trong evidence. Không cộng 390 với các lượt cũ.
Hai bản sao Qdrant độc lập tránh lock dùng chung. PostgreSQL 17 dùng container
tmpfs mới, chỉ publish localhost; helper migrate 0004 và cuối lượt chỉ xóa schema
UUID do chính nó tạo. Không dọn container/volume hoặc sửa .env của repo.

Binding demo dùng CLIP reference W6, source200 và ready gốc giữ nguyên. Manifest
text mới cùng alias checksum trong text-ready được công bố ở
[binding](issue161-demo-20261201/binding.json) và
[manifest](issue161-demo-20261201/text-index-manifest.json). Image manifest #89 giữ
nguyên k10 lịch sử; HTTP image dùng policy k200. Không thay frozen/W7 raw artifacts,
không tạo benchmark binding. **Review binding demo mới còn chờ reviewer PR này**;
review mapping W7 không tự thay review mới.

## Phần đã bàn giao và việc còn lại

| Phạm vi | Trạng thái và bước tiếp theo |
|---|---|
| Docs #162/#163 | Đã Approve/merge; người dùng đã cập nhật 9/9 checklist từng PR; không sửa lại raw inventory 30/11 |
| Runtime #159, nghiệm thu #147/#149 | #159/#164 merged; #147/#149 closed. Giữ lỗi/provenance lịch sử, không tuyên bố SLA hoặc ổn định cold-start từ lượt warm mới |
| UI Phù hợp/Không phù hợp | Duy/Khuê đã bàn giao qua #159/#164, text/image desktop/mobile; có audit. Không còn blocker “chưa kiểm UI âm”; Chi không chạy lại browser UI |
| W8 #161 của Chi | Regression và demo local đã đạt. Công bố evidence/tool/docs trên nhánh `test/161-search-demo`, rồi CI, reviewer khác tác giả (gồm binding), merge và cập nhật Issue theo bằng chứng |
| #160 | Còn Open/Draft; Quỳnh Anh xử lý sau #159, không merge chồng. Không coi đây là blocker thiếu warmup trong source đã đo |
| Hiệu năng #150/#165 | Khuê phụ trách, #165 còn Draft tại `9ed2283`; Chi đã [gửi review evidence](https://github.com/Q-Anh2610/SE2026-T03/pull/165#issuecomment-7309904339). Không dùng ba ca demo thay benchmark |
| main/release/M7 | Quỳnh Anh/Khuê điều phối riêng; chưa xác minh release/tag trong lượt này |

## Checklist #161 và PR mới

- Hai tiêu chí regression/smoke và demo nay có bằng chứng local đủ để cập nhật
  sau khi liên kết commit/PR công bố. Phân biệt fixture, model thật, HTTP và UI kế thừa.
- Tiêu chí bảo toàn frozen/raw vẫn có hash proof; phần **binding mới được review**
  phải chờ reviewer xác nhận. Nếu cập nhật Issue trước review, ghi rõ phần này còn
  chờ và để tiêu chí ghép đó chưa tích; sau review mới tích lại.
- Local tests/demo không thay CI. Các ô required checks, approval, trao đổi chặn và
  merge của PR mới chỉ tích sau quan sát tương ứng; #162/#163 hoàn tất không thay chúng.
- Không đóng #161 trước khi evidence được bàn giao/review/tích hợp theo quy trình.
  Không thay checklist hoặc tự đóng Issue/PR của owner khác.

## Bằng chứng lịch sử 30/11 giữ đúng source ban đầu

[Inventory gốc](issue161-artifact-inventory.json), [preflight input trước model](issue161-demo-input-preflight-20261130.json)
và nhóm 301 bên dưới thuộc nền `fb9d0b2`; không sửa hashes để gán thành source mới.
Các backend modules được #159 thay đổi hợp lệ được đối chiếu bằng record mới, không
đòi toàn bộ 46 hashes source cũ còn bằng nhau trên source đã tích hợp.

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
