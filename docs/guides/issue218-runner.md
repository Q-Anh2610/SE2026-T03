# C5 #218 — runner, khóa plan và giao lượt thực thi

Runner mới gồm `scripts/run_issue218_indexes.py` và
`backend/app/search/snapshot_run.py`. Không thay service/factory frozen C3,
manifest E5 #91 hoặc cấu hình mặc định HTTP/UI. Tái sử dụng module build/audit
C5, encoder CLIP/E5, QdrantStore, filters, TextSearchService, ImageSearchService
và `search_by_vector`; không viết lại thuật toán retrieval.

## Trạng thái

- Inputs `prepared-01` đã kiểm đủ1.000 asset/1.009 checksum từ source `6fad238...`.
- Module build/audit commit `a19a67b`, trước đó nhóm tests C5/E5/C3 đạt118.
- Runner đã commit tại `24f140a`; nhóm runner/build-audit tests đạt
  **36 passed in 13.78s** theo output Chi gửi. Lượt đầu có24 passed/12 lỗi setup
  do thiếu import fixture `package`; đã sửa và chạy lại đúng nhóm. Không cộng118
  tests trước vào36 vì có tests trùng; fixture không thay inference/CI/review.
- Plan/preflight và giao việc lượt đầu đã có. `build-01` partial sau1.000 CLIP
  asset encodes, trước E5/smoke, do kiểm idempotency RAM. Bản sửa persisted
  idempotency đạt38 tests trong13.14s. Luồng dùng lại vectors đã qua nhóm tests
  recovery/build-audit: **46 passed in16.88s**, đã commit tại `b1c349b`.
  Xem [bằng chứng partial/recovery](../evidence/issue218-partial-run-recovery.md).
- Chi đã chạy recovery từ `b1c349b9f66b35cb5002e7dcddb53d26694a5685`, plan SHA-256
  `1b4d320e19be8ffabf480ab48ae6a66f704b936e6d6428950454a38ddca27ed7`:
  **complete**, CLIP/E5 đều 1.000 points, 7 smoke observations, mọi preservation
  flag đạt. Gói ZIP 33.546.883 bytes, SHA-256
  `a5247b16cd26a2c2dc4cfad2a297c158dd8f7df4c9f78551fbb29747505055ca`.
  [Kết quả](../evidence/issue218-c5-index-results.md),
  [nhận gói/audit copies](issue218-index-handoff.md). CI/review/merge còn riêng.
- [Kế hoạch cấu hình/ngân sách](issue218-index-plan.md) và
  [bằng chứng inputs/tests](../evidence/issue218-input-preparation.md).

## Ba bước khác nhau

`plan` chỉ đọc bytes/metadata: kiểm inputs và module hashes đã pin, packages
so với `backend/requirements.txt`, ghi cache configs/tokenizers/weights SHA-256,
source SHA do operator cung cấp, máy/RAM/RSS/disk và protection set. Không import
encoder, nạp model, tạo QdrantClient, query storage hoặc gọi mạng/Git.

Protection set gồm manifest/benchmark/config/results/evidence hiện có và các
thư mục `data/processed/issue*` trừ `issue218`. Giữ OS locks trên các storage
Qdrant có sẵn khi lập hashes; tái sử dụng đúng helper `reference_locks` hiện có.
Không chạy lại C4 hoặc dùng authorization C4. Không mở reference Qdrant clients.
Có writer/SQLite sidecar, thiếu lock, hash/pin/cache/package lệch thì blocked.

`preflight` nhận external plan SHA-256, lập lại inventory và so với plan.
Đòi disk trống ít nhất2GiB, RAM available ít nhất2GiB và RSS dưới trần plan.
Resource observed có thể khác theo thời điểm, còn pins/packages/sources/cache/
reference hashes phải khớp. Kết quả `ready_for_explicit_assignment` vẫn chưa
là quyền chạy model hoặc bằng chứng inference readiness.

`run` cần flag riêng, plan hash và authorization hash từ ngoài gói. Có giao việc
thật của Chi mới tạo authorization. Không tự suy quyền từ việc commit/merge
code, plan sẵn sàng hoặc Issue tồn tại. Draft plan giữ nguyên, không sửa
`run_authorization: null` của config inputs hay plan để làm bằng chứng phê duyệt.

## CLI chuẩn bị

Các lệnh dưới đây là mẫu; thay SHA/hash bằng giá trị thật sau commit, giao từng
lệnh một và chờ output. Đây là mẫu tái lập, không phải yêu cầu chạy lại lượt đã
hoàn tất; output/authorization đã dùng được giữ nguyên. Cache root phải đúng hub local.

```bash
backend/.venv/Scripts/python.exe -B scripts/run_issue218_indexes.py plan --prepared-root data/processed/issue218/prepared-01 --expected-config-sha256 a636597433df9bd6350c8e7d3b98030c8f046cf761a0bdf5ff1a02364c44da73 --source-sha SOURCE_SHA40 --cache-root "C:/Users/lelin/.cache/huggingface/hub" --run-output data/processed/issue218/build-01 --output data/processed/issue218/plan-01.json
```

Plan output in external hash và resource inventory ngắn; nội dung đầy đủ nằm
trong file. Nếu file/output đã tồn tại, không ghi đè/resume; kiểm nguyên nhân
trước khi quyết định output mới. Plan phải được tạo bằng source runner đã commit.

```bash
backend/.venv/Scripts/python.exe -B scripts/run_issue218_indexes.py preflight --plan data/processed/issue218/plan-01.json --expected-plan-sha256 EXTERNAL_PLAN_SHA256
```

Authorization riêng, chỉ điền sau giao việc thật; fixture tests có authorization
giả được ghi rõ fixture, không được dùng để chạy model:

```json
{
  "schema_version": "issue218-run-authorization-v1",
  "plan_sha256": "EXTERNAL_PLAN_SHA256",
  "approved_by": "LLC536",
  "single_run": true,
  "assignment_reference": "Ghi đúng giao việc và thời điểm thực tế của Chi",
  "scope": "one C5 CLIP/E5 build and seven smoke searches"
}
```

Sau giao việc, kiểm external hash authorization rồi mới dùng mẫu run:

```bash
backend/.venv/Scripts/python.exe -B scripts/run_issue218_indexes.py run --plan data/processed/issue218/plan-01.json --expected-plan-sha256 EXTERNAL_PLAN_SHA256 --authorization data/processed/issue218/authorization-01.json --expected-authorization-sha256 EXTERNAL_AUTHORIZATION_SHA256 --execute-approved-run
```

## Ngân sách, kết quả và lỗi

Một process mới, HF offline/cache root cố định, CPU, torch threads4/interop4,
seed0. Từng profile nạp một encoder; build rồi smoke trên private cold copy,
đóng client và bỏ encoder trước profile sau. Wrapper đếm đối tượng ngay trước
khi gọi encoder, kể cả lỗi. Chỉ đủ1.000 CLIP images +1.000 E5 passages,
3 CLIP text +3 E5 text +1 CLIP image smoke; đúng7 search attempts. Không thêm
retry/fallback/warmup, download hoặc benchmark. Count/scroll audits không phải
model calls hoặc các lượt search thêm; dùng để đối chiếu ID/payload/filters.

RSS8GiB và wall60 phút được kiểm trước/sau load/encode/search và từng phase.
**Không ngắt giữa một lời gọi đang chạy**; nếu vượt sau lời gọi thì dừng trước
lời gọi kế tiếp, ghi partial. Đây là giới hạn ở checkpoints, không cam kết hard
deadline/OS memory limit. Không âm thầm tăng trần hoặc đổi batch khi lỗi.

Smoke dùng ba text cases trong kế hoạch và preview của candidate đầu tiên;
top10, exact cosine, không threshold. Kiểm đủ số hit theo filtered count, IDs
duy nhất trong snapshot và đúng filter. Empty-filter sentinel phải vắng trong
metadata; kết quả empty hợp lệ được ghi `valid_empty`, lỗi được ghi `error`.
Không nhận same-ID/semantic quality/latency/SLA từ smoke này.

Qdrant local có cosine normalization làm đổi matrix RAM sau query. Runner
dự đoán chính xác float64 transition trên đủ points, audit trước/sau query,
không làm tròn fingerprint hoặc nới tolerance để che drift. Artifact build gốc
được đóng và giữ hash nguyên trạng, chỉ query bản sao mới tạo.

Output mới được tạo trước model load, lưu plan, `authorization-used.json`,
preflight, budget journal, attempts, receipts/manifest/persistence/idempotency
cho từng profile, smoke journal và run summary. Lỗi profile đầu không chạy tiếp
profile sau. Output đã có khiến lần dùng lại cùng plan bị chặn; không tự retry.
Hash sources/cache/inputs/protection set được kiểm cuối ngay cả khi lỗi trong run.
Nếu chưa tới bước nạp model thì báo đúng zero/partial attempts.

## Gói bàn giao

Chỉ khi hai profile,7 smoke observations và preservation audits đều đạt mới
đóng `handoff.zip`. Gói gồm inputs, hai indexes/manifests/receipts, plan và
authorization đã dùng, journal và run summary; checksum từng entry được kiểm
trong ZIP trước khi đổi tên từ `.partial`. Loại reference indexes/weights,
private copies và storage idempotency; bỏ `.lock` để phía nhận mở copies mới.
`handoff.sha256` lưu checksum ZIP bên ngoài, tránh checksum tự tham chiếu.

Phía nhận kiểm hash ZIP theo giá trị công bố, giải nén và kiểm `CHECKSUMS.sha256`
từ gốc gói. Dùng private copies và đóng clients; index schemas mới là
`issue218-index-manifest-v1`, không truyền vào loader/factory frozen200.
Gọi `snapshot_index.load_index(root, expected_manifest_sha256=external_hash)`
rồi audit đúng profile/inputs. Đây là interface nội bộ C5; tích hợp API/RRF1000
nếu có là đầu việc tiếp theo, không bỏ guard C3 để sử dụng index mới.

Bàn giao cùng snapshot/hashes cho Huyền đối chiếu #201 và Khuê chuẩn bị #205;
Chi tự đăng Issue/PR và checklist theo bằng chứng. Gói đã được Chi công bố tại
[comment #218](https://github.com/Q-Anh2610/SE2026-T03/issues/218#issuecomment-7845764658),
kiểm tải độc lập và ghép lại đúng bytes/hash ZIP gốc. Không đổi DB/default hoặc
nhận CI/approval/merge từ kết quả fixture.

## Recovery từ lượt CLIP partial đã pin

Chỉ áp dụng cho lượt partial chính xác có code `idempotency_changed`, encode đủ
CLIP asset count, E5/query/smoke đều0 và các preservation flags đạt. Plan nhận
external SHA của summary, kiểm raw agreement, journals và đủ asset IDs; hash
toàn bộ origin files/storage ở trạng thái đóng. Nguồn origin phải là thư mục
con trong `data/processed/issue218/`; output mới không được bao quanh/nằm trong
origin hoặc inputs. Không sửa receipts/lịch sử của lượt đã dừng.

Mẫu tạo plan recovery riêng (lượt thực tế đã chạy, không chạy lại/ghi đè output):

```bash
backend/.venv/Scripts/python.exe -B scripts/run_issue218_indexes.py plan --prepared-root data/processed/issue218/prepared-01 --expected-config-sha256 a636597433df9bd6350c8e7d3b98030c8f046cf761a0bdf5ff1a02364c44da73 --source-sha RECOVERY_SOURCE_SHA40 --cache-root "C:/Users/lelin/.cache/huggingface/hub" --reuse-clip-run data/processed/issue218/build-01 --expected-origin-summary-sha256 c4cf5434c9d7a7b47087c405680442a63c934e678d1dc6b7428a00b2042f57d8 --run-output data/processed/issue218/recovery-01 --output data/processed/issue218/recovery-plan-01.json
```

Plan recovery để `clip_asset_images=0`, giữ E5/query budgets chưa dùng và trừ
ceil(elapsed wall) của lượt cũ khỏi trần3.600 giây. Ngân sách tổng không tăng;
initial authorization đã tiêu thụ không được dùng làm recovery authorization.
Authorization mới bind recovery plan hash, scope chính xác:
`one C5 recovery using existing CLIP vectors, E5 build and seven smoke searches`.
Chi đã giao tiếp tục hoàn tất C5; mọi lượt thực thi vẫn được ghi đúng scope/
source/budget cụ thể trước khi đưa lệnh cho Chi tự chạy.

Adoption không có tham số encoder: copy cold CLIP storage, audit đủ IDs/payload/
dimension/finite/L2, đọc vectors persisted và replay idempotency v2 trên storage
riêng. Mỗi lần upsert đóng/mở lại rồi so exact với submitted vectors. Không yêu
cầu fingerprints RAM add(float32)/update(float64) giống nhau, không nới tolerance.
Target CLIP storage byte-identical với origin sau audit và trước smoke copy.
CLIP model chỉ nạp sau adoption để chạy3 text+1 image smoke; không encode lại assets.

Manifest mới giữ `provenance.vector_origin` của source/plan/summary/storage cũ,
bên cạnh source recovery mới. Receipt phân biệt0 encodes/upserts mới,1.000 reused
vectors và1.000 encode attempts gốc. `origin-evidence/` lưu raw receipts/journals/
agreement cũ để bên nhận đối chiếu. Summary có `used`, `aggregate_used`,
`model_load_attempts`, `origin_preserved`. Hash origin được kiểm trước/sau run;
gói chỉ xuất sau hai profiles và toàn bộ smoke/audits đạt.
