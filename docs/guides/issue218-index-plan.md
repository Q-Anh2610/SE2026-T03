# C5 #218 — chuẩn bị index riêng cho snapshot 1.000 asset

## Trạng thái và phạm vi

Bản chuẩn bị local trên `feat/218-snapshot1000-index`, xuất phát từ
`dd9ee916e7f757d076e8d3c741d3776a054ee0af` (merge PR #217).
SHA này là nguồn bắt đầu rà. Khối chuẩn bị inputs đã commit tại
`6fad23868df67ab2988c42c67ea5142bf8578260`; bộ `prepared-01` đã xuất đủ 1.000
asset và kiểm 1.009 checksum, không mismatch. Xem [bằng chứng inputs](../evidence/issue218-input-preparation.md).
Ngày 18/12/2026, recovery từ `b1c349b9f66b35cb5002e7dcddb53d26694a5685`
đã hoàn tất hai index đủ 1.000 points/profile và 7 smoke observations hợp lệ.
CLIP dùng lại vectors persisted của lượt partial, không encode lại ảnh.
Xem [kết quả thực tế](../evidence/issue218-c5-index-results.md) và
[hướng dẫn nhận/audit](issue218-index-handoff.md). Tests chuẩn bị ban đầu
**33 passed in 1.49s** là fixtures; inference, CI/review/merge được ghi riêng.

[Issue #218](https://github.com/Q-Anh2610/SE2026-T03/issues/218) là đầu việc index.
PDF kế hoạch cập nhật 12/12/2026 là ngữ cảnh lịch sử; không dùng các trạng thái
cũ trong PDF thay trạng thái GitHub đã đọc ngày 18/12/2026:

| Phụ thuộc | Trạng thái đã đọc và ảnh hưởng |
|---|---|
| [#199](https://github.com/Q-Anh2610/SE2026-T03/issues/199) | Đã đóng. Dùng lại gói và xác nhận tiếp nhận kỹ thuật với hashes giữ nguyên. |
| [PR #213](https://github.com/Q-Anh2610/SE2026-T03/pull/213) | Đã merge; giữ provenance gói dữ liệu đã nhận. |
| [#201](https://github.com/Q-Anh2610/SE2026-T03/issues/201) | Còn mở; PostgreSQL được chuẩn bị song song, dùng cùng snapshot/hash. Chưa ghi nhận DB đã nạp. |
| [#205](https://github.com/Q-Anh2610/SE2026-T03/issues/205) | Còn mở, có bản chuẩn bị K3/PR #219; chưa chạy quality/latency/E2E, chờ DB, index #218 và reconciliation của Huyền. |
| [#224](https://github.com/Q-Anh2610/SE2026-T03/issues/224) | Còn mở; Huyền đối chiếu manifest–PostgreSQL–CLIP–E5 sau bàn giao #201/#218. |

Không chạy lại C2/C3/C4; không áp dụng ngưỡng C4 0.26 cho candidate1000.
Giữ baseline 200/354, W6, evidence, DB/API/UI/default nguyên trạng.

## Đầu vào đã tiếp nhận

Snapshot `home-interior-1000-v1`: 1.000 IDs, giữ 354 baseline, bổ sung 646.
ZIP đã có trong workspace 16/12; không cần tải lại.

| Artifact | SHA-256 |
|---|---|
| ZIP | `909ca80fadfb6082ec09515f26fc267ee0cbc263fc72d940e77ff32b075d02ad` |
| `assets.json` | `7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73` |
| `candidate-ids.txt` | `8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64` |
| `package-preview-map.csv` | `b3dfaea8511571eb224eaad16fe3df6a7912d1180c1e1c359f54df9f4d3bed76` |
| `snapshot-manifest.json` | `84af77fa69da651c516df0d5e66d3cb6fd9ce02882ebd7f9f038838533105547` |

Các hash trên đã đọc lại từ file local; ZIP và hai hash công bố khớp Issue.
Bằng chứng tiếp nhận trước ghi 1.041 checksum/schema/mapping/decode đạt;
không nhận đây là lượt review ngữ nghĩa của con người hoặc thẩm định pháp lý.
Chỉ dùng `package-preview-map.csv` với đường dẫn tương đối từ gốc gói.

## Implementation được tái sử dụng và khoảng trống

| Thành phần hiện có | Cách dùng cho C5 |
|---|---|
| `scripts/build_metadata_corpus.py:make_passage` | Import hàm recipe; không gọi `main` hoặc helper Git. Giữ tên recipe đã tiếp nhận `e5-metadata-passage-v1-draft`. |
| `SourceAdapter.normalize_and_validate` | Kiểm schema/unique source pairs; từ chối nếu normalization thay metadata đã nhận. |
| `CLIPEncoder`, `E5Encoder` | Tái sử dụng đúng revision/preprocessing, tạo một lần mỗi profile; luôn `local_files_only=True`. |
| `IndexConfig`, `QdrantStore`, `index_vector_name` | Tái sử dụng UUID5, version/payload/named vector, L2/Cosine và upsert. |
| `IndexManifest` CLIP | Counts không khóa 200; có thể tái sử dụng cho C5 với config/index version mới. Cần kiểm thêm image manifest nếu đóng gói cho image service. |
| `E5IndexManifest`, corpus loader/builder/auditor #91 | Snapshot, source path, counts, collection và schema đang khóa 200. Đã thêm module `snapshot_index.py` cho C5 riêng, qua fixture tests; không bỏ pins của #91. |
| Factory C3/frozen loader | Cố ý khóa candidate200. Giữ nguyên, không truyền artifact1000 vào factory hoặc đổi hash để ép nhận. |
| `prepare_text_search_index.py`, corpus/E5 CLI cũ | Có gọi Git bên trong và tên collection cũ; không chạy các CLI đó cho C5. |
| `embed_assets` | Có fallback re-encode từng ảnh sau lỗi batch. Runner C5 phải chặn fallback nếu ngân sách retry=0, hoặc có ngân sách mới trước khi chạy. |

Code chuẩn bị mới: `scripts/prepare_issue218_inputs.py` chỉ dùng thư viện chuẩn,
Pillow và import hai helper thuần dữ liệu ở trên. Không import encoder/Qdrant
hoặc mở reference storage. Mỗi lần xuất phải dùng thư mục mới. Không ghi metadata
giả, không bỏ ID lỗi và không tự gán searchable/model/index versions cho DB.

## Khối chuẩn bị offline hiện có

Fixture tests kiểm hash mismatch, IDs/order, mapping trùng, đường dẫn ra ngoài
gói, file thiếu/hỏng/dimensions sai, metadata sai, output đã có, determinism,
checksum đầu ra và source không đổi. Subprocess bị chặn trong fixture để phát hiện
Git/helper ngoài ý muốn. Đây chưa phải test vector/index/idempotency thật.

Lệnh kiểm thử từ repo root (Chi chạy, chờ output trước lệnh tiếp theo):

```bash
backend/.venv/Scripts/python.exe -B -m pytest -q backend/tests/unit/test_issue218_inputs.py backend/tests/unit/ingestion/test_metadata_corpus.py
```

Sau tests/review/commit, lấy SHA40 của source chuẩn bị rồi truyền qua
`--source-sha`. Script ghi rõ SHA do operator cung cấp, không tự xác nhận Git
sạch hoặc commit đã chứa đúng code. Chỉ sau đó xuất inputs từ gói đã nhận:

```bash
backend/.venv/Scripts/python.exe -B scripts/prepare_issue218_inputs.py --package-root /c/Users/lelin/Documents/Codex/2026-12-16/https-github-com-q-anh2610-se2026/work/issue199-review/extracted/home-interior-1000-v1 --output data/processed/issue218/prepared-01 --source-sha SOURCE_SHA40
```

`SOURCE_SHA40` phải thay bằng SHA thật sau commit; đây là mẫu chưa giao chạy.
Chuẩn bị có kiểm lại mapping/preview để bảo đảm bytes dùng xuất ready records;
không yêu cầu người bàn giao xác nhận lại hoặc tải lại dữ liệu.

Output: `source.json`, candidate IDs, snapshot/map gốc, `previews/`, `ready.json`,
`corpus.jsonl`, `corpus-manifest.json`, `point-id-map.json`, `config-draft.json`
và `CHECKSUMS.sha256`. Corpus JSONL sắp asset_id, keys sort, UTF-8 không BOM,
compact và LF cuối file. Metadata source không thay đổi; corpus không chứa
prefix, encoder thêm `passage: ` đúng một lần. Có module hashes/recipe hash;
corpus/ready/config hashes chỉ có sau khi xuất thành công.

Bộ `prepared-01` đã xuất theo source `6fad238...` và qua checksum; không chạy lại
chỉ vì module build mới được thêm. Config hash đã đọc:
`a636597433df9bd6350c8e7d3b98030c8f046cf761a0bdf5ff1a02364c44da73`;
corpus hash `0ce74bd0b75d7b83c8e2206e95d2566dc2eb3bc8b6b29d8bf4a0c7e96c7502da`.
Đây vẫn là config dự thảo, không là quyền build/model/smoke.

CLI chỉ cho ghi thư mục con mới dưới `data/processed/issue218/`, đã được ignore;
artifact không vào Git. Không ghi đè/resume output. Nếu lỗi ghi file làm output
dở dang thì giữ để chẩn đoán, chưa được coi là gói hoàn chỉnh.

## Kế hoạch build/smoke dự thảo — chưa được giao thực thi

| Profile | Pins/config dự kiến |
|---|---|
| CLIP | `openai/clip-vit-base-patch32@3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`, 512D, `clip-slow-processor-rgb-l2-v1`, slow processor RGB, text max77, batch8 |
| E5 | `intfloat/multilingual-e5-small@614241f622f53c4eeff9890bdc4f31cfecc418b3`, 384D, `e5-fast-right-truncate512-mask-mean-fp32-l2-v1`, fast/right/max512, batch16 |
| Chung | CPU, FP32/L2, Cosine; torch threads4/interop4, seed0, không warmup/download/retry |
| Mapping | `uuid5(NAMESPACE_URL, 'ai04/asset/{asset_id}')`, 1 point/asset/profile |
| Storage/collection | `data/processed/issue218/build-01/{clip,e5}/qdrant/`; collections `issue218_home_interior_1000_clip_v1`, `issue218_home_interior_1000_e5_v1` |
| Index versions | `issue218-home-interior-1000-v1-clip-v1`, `issue218-home-interior-1000-v1-e5-v1`; manifest bind input/corpus/config hashes. Đổi pin/policy phải dùng version/output mới. |

Tại mốc lập kế hoạch ban đầu, cache được quan sát bằng danh sách file tại
`.cache/huggingface/hub` của tài khoản
chạy: có hai revision đúng ở trên, CLIP có `pytorch_model.bin` 605.247.071 bytes,
E5 có `model.safetensors` 470.641.600 bytes cùng configs/tokenizers. Đây chỉ là
inventory, chưa phải xác minh toàn bộ weights hash hoặc inference readiness.
Mốc inventory chưa nạp model, gọi tokenizer hoặc download. Preflight cuối phải ghi file hashes
và cache root rõ ràng; tuyệt đối không đọc token hoặc `.env`.

Packages được quan sát từ tên dist-info, chưa import model: torch2.8.0,
transformers4.57.1, tokenizers0.22.2, safetensors0.8.0, qdrant-client1.15.1,
pydantic2.14.1, numpy2.5.4, pillow13.0.0, huggingface-hub0.36.2, pytest9.1.1.
Preflight cuối cần đối chiếu runtime metadata/lockfile và ghi Python/OS/CPU/RAM,
disk trống, cache hashes; không dùng inventory này thay runtime check.

Ngân sách ban đầu đã chốt trước build (recovery giữ phần còn lại):

- 1.000 CLIP asset images + 1.000 E5 passages. Không encode lại để kiểm idempotency.
- Smoke 3 text/profile + 1 CLIP image: tối đa 2.007 đối tượng encode và 7 search
  attempts tổng cộng; không query reference storage, không benchmark, không thêm warmup.
- Text 1: `wooden chair`, filters `{}`, mỗi profile một lần.
- Text 2: `table lamp`, filters `{"category":"furniture-home"}`, mỗi profile một lần.
- Text 3: `wooden chair`, category sentinel `__c5_no_match__` sau khi kiểm sentinel
  vắng trong source; mỗi profile một lần, kỳ vọng valid empty, không coi là lỗi.
- Image: preview của candidate ID đầu tiên, filters `{}`, CLIP một lần. Dùng
  image service/decoder hiện có. Top10, IDs duy nhất thuộc snapshot; không yêu
  cầu semantic hit/same-ID như tiêu chí chất lượng.
- Từng profile build xong, đóng client, tạo private cold copy để smoke/audit;
  không query artifact gốc. Dùng encoder đã nạp, không load lần hai. Xong profile
  đầu mới chuyển profile sau để hạn chế peak RAM.
- Trần wall60 phút, RSS process8GiB, disk trống ít nhất2GiB. Đây là giới
  hạn thực thi, không phải đo đạc hoặc cam kết thời gian; số liệu thật ở báo cáo kết quả.

Runner phải fail closed trước model load nếu hash/pin/cache/source/output/budget
sai. Đếm attempts cả khi encoder lỗi, ghi asset IDs và giai đoạn lỗi, dừng profile
phụ thuộc khi có batch lỗi; không âm thầm retry, đổi batch hoặc download. Nếu một
profile đã xong và profile sau lỗi, giữ report partial, không tích đủ hai index.

## Theo dõi thực hiện

- [x] Chi chạy fixture tests: 33 passed in 1.49s (hai file theo lệnh ở trên).
- [x] Kiểm whitespace/stat của khối chuẩn bị trước commit, đúng bốn file.
- [x] Commit code chuẩn bị, lấy SHA40 rồi xuất ready/corpus/config-draft bằng script mới.
- [x] Runner đã soạn cùng fixture tests và [runbook](issue218-runner.md), nhóm runner/build-audit
  đạt36 tests trong13.78s; đã commit `24f140a`, review/CI riêng.
  Module build/audit đã commit `a19a67b`, 118 tests local đạt; review/CI còn riêng.
- [x] Tests vector/payload/count mismatch, persistence và idempotency bằng fixture
  và replay vectors trên storage kiểm tra riêng; không dùng lại full encoder.
- [x] Lượt đầu khóa source `24f140a`, plan `8924b8ce...`, corpus/config và dependency/cache pins.
- [x] Preflight lượt đầu đạt, có máy/RAM/disk/cache hashes, guards output/reference và budget.
- [x] Chi giao lượt đầu; authorization `60e33fad...` được lưu trước model load.
- [x] Giữ lượt đầu partial sau 1.000 CLIP asset encodes; recovery có source/plan/
  authorization riêng và dùng lại toàn bộ vectors, không encode lại ảnh.
- [x] Recovery hoàn tất đủ hai index 1.000 points/profile, persistence/idempotency,
  7 smoke observations, preservation audits và gói ZIP có checksum.
- [x] Công bố URL gói tại [comment #218](https://github.com/Q-Anh2610/SE2026-T03/issues/218#issuecomment-7845764658),
  kiểm tải không đăng nhập và ghép lại đúng bytes/hash ZIP gốc.
- [ ] Bàn giao liên kết code/hướng dẫn cho #224/#205, PR vào develop, CI/review/merge.

Runner có ba bước plan/preflight/run, không suy ra quyền run từ commit/PR.
Config hiện tại cố ý là `draft_not_authorized`, `run_authorization: null`.
Plan thực thi đã ghi source SHA, cache/dependency/reference hashes và tài nguyên.
Trần wall/RSS được kiểm ở checkpoints trước/sau load/encode/search/phase, không
ngắt một lời gọi đang chạy; vượt trần thì dừng trước lời gọi kế tiếp và ghi partial.

Lượt thực tế và lỗi idempotency được giữ tại [bằng chứng partial/recovery](../evidence/issue218-partial-run-recovery.md).
Thay so fingerprint RAM bằng so exact persisted sau mỗi lần replay/đóng/mở;
bản sửa core đạt38 tests trong13.14s. Nhóm tests adoption/recovery/build-audit
sau sửa đóng gói đạt46 tests trong16.88s. Recovery thật từ `b1c349b...`
đã hoàn tất; plan SHA-256
`1b4d320e19be8ffabf480ab48ae6a66f704b936e6d6428950454a38ddca27ed7`.
Không encode lại1.000 ảnh CLIP để sửa lỗi audit; ngân sách recovery
CLIP assets0, E5 passages1.000,7 query encodes và7 searches, trần wall còn3.487s.

Module mới `backend/app/search/snapshot_index.py` load inputs theo external
config hash, kiểm snapshot/IDs/profile/policy và preview hashes. Helper build
nhận encoder đã có cùng callback budget trước mỗi batch, không tự nạp model.
Gọi encoder trực tiếp từng batch để không kích hoạt fallback của `embed_assets`.
Vector lỗi hoặc batch lỗi dừng ngay, ghi attempts/failure receipt. Tái sử dụng
QdrantStore; audit exact submitted vectors sau đóng/mở lại, rồi replay cùng
vectors hai lần trên storage idempotency riêng. Chỉ sau đó ghi manifest C5 mới.
Không gọi retrieval hoặc benchmark trong helper. `load_index` yêu cầu hash
manifest được chốt bên ngoài và bind inputs/config/profile/counts.

Fixture tests module mới ở `backend/tests/unit/test_snapshot_index.py` dùng
vectors giả và Qdrant local mới, không truy cập reference storage. Chi đã chạy
file mới cùng `test_issue218_inputs.py`, `test_e5_index.py` và
`test_frozen_text_search.py`: **118 passed in 138.28s (0:02:18)**. Đây là
lượt local gồm C5 và guards E5/C3 cũ; không cộng 33 tests trước vào tổng này,
không thay kết quả inference, smoke hoặc CI. Lệnh và phạm vi được ghi trong
[bằng chứng](../evidence/issue218-input-preparation.md).

## Kiểm chứng và bàn giao sau build

Audit đúng 1.000 IDs giữa source, candidates, ready/corpus, manifest và Qdrant;
UUID mapping, không thiếu/thừa/trùng; dimension, finite, L2 tolerance1e-5,
Cosine/named vector; payload nguồn giữ nguyên cùng `_index`, model/index version.
E5 có thêm `_corpus` hash/manifest/recipe. Kiểm exact submitted vectors/payload
sau đóng/mở lại theo persistence policy #91; không so hash RAM float32 với raw
persistence rồi nới tolerance để che khác biệt. Không bỏ OS locks.

Reference input/config/evidence được lập hash trước/sau; nếu có reference storage
trong protection set thì hash file ở trạng thái đóng, không mở client trên chúng.
Nếu phát hiện writer đang hoạt động thì dừng phần phụ thuộc. Ghi clients đã đóng,
attempts/successes/failures/skipped, thời gian, source SHA/modules/packages/cache.

Gói ngoài Git cần index/corpus manifests, config, mapping, IDs, ready/source,
receipts/audits/errors, storage và checksum sau đóng client; không kèm weights,
secrets hoặc reference indexes. Ghi hướng dẫn nhận, kiểm checksum, mở private
copies và đóng clients cho Huyền/Quỳnh Anh/Khuê. Huyền đối chiếu với #201 rồi Khuê
mới chạy #205. C5 không cần chờ DB/reconciliation/benchmark xong để chốt phần
index đã bàn giao đủ phạm vi. GitHub checklists chỉ cập nhật theo bằng chứng;
không tích build/smoke/CI/approval/merge từ kết quả fixture.
