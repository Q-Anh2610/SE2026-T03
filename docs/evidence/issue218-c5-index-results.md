# C5 #218 — kết quả index snapshot home-interior-1000-v1

## Kết luận trong phạm vi index

Ngày 18/12/2026, Chi tự chạy recovery từ source
`b1c349b9f66b35cb5002e7dcddb53d26694a5685`: **hai index CLIP/E5 đều đủ 1.000
asset/points, audit/persistence/idempotency đạt, 7 smoke observations hợp lệ**.
Code và báo cáo còn local/unmerged; CI/reviewer/merge C5 theo dõi riêng.

CLIP tái sử dụng vectors từ source `24f140ae23a7da72f96f78557229c1b330884a7c`
sau lượt partial ở kiểm idempotency RAM. Giữ nguyên `build-01`; recovery không
encode lại1.000 ảnh. Lịch sử lỗi, bản sửa và tests tại
[bằng chứng recovery](issue218-partial-run-recovery.md).

Kết quả này không xác nhận PostgreSQL #201, reconciliation #224, quality/
latency/E2E #205 hoặc việc bật index mới cho DB/API/UI. Ngưỡng C4 0.26 không
được áp dụng cho candidate1000; factory C3 frozen200 giữ nguyên.

## Source, pins và gói nhận

- Inputs chuẩn bị từ `6fad23868df67ab2988c42c67ea5142bf8578260`.
- Snapshot/source SHA-256: `7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73`.
- Candidate IDs SHA-256: `8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64`.
- Corpus SHA-256: `0ce74bd0b75d7b83c8e2206e95d2566dc2eb3bc8b6b29d8bf4a0c7e96c7502da`.
- Corpus manifest SHA-256: `91ec7eda4671311a6d136597728ae44f8edd664c98dda13acd593c2e44a13bd9`.
- Point mapping SHA-256: `d3db6f4cf658e16a627ff4e290c8bd1754b90c801a4d47cf4d31e49f98294734`.
- Prepared config SHA-256: `a636597433df9bd6350c8e7d3b98030c8f046cf761a0bdf5ff1a02364c44da73`.
- Recovery plan SHA-256: `1b4d320e19be8ffabf480ab48ae6a66f704b936e6d6428950454a38ddca27ed7`.
- Recovery authorization SHA-256: `7b1c783d772d684756d00ed53b5150e055abbca3c48b4405dfda2c59268a4a7c`.

Gói ngoài Git: `issue218-home-interior-1000-v1-indexes.zip`, **33.546.883 bytes**,
SHA-256 `a5247b16cd26a2c2dc4cfad2a297c158dd8f7df4c9f78551fbb29747505055ca`.
Chi đã công bố hai phần gzip và checksum tại
[comment #218](https://github.com/Q-Anh2610/SE2026-T03/issues/218#issuecomment-7845764658).
Đã tải độc lập không đăng nhập qua URL `?download=1`, kiểm hashes từng phần,
checksum text và ghép lại giống hệt bytes ZIP gốc. URL không query từng trả
HTTP 404; hướng dẫn nhận gói dùng đúng các URL download đã kiểm.
Để phù hợp giới hạn attachment GitHub, đã tạo hai phần gzip 16.989.125 và
16.380.231 bytes; kiểm roundtrip ghép lại giống hệt ZIP đã chốt hash. Không
thay đổi output runtime, không mở client hoặc nạp model khi tạo phần vận chuyển.
Nhận/kiểm/mở copies theo [hướng dẫn bàn giao](../guides/issue218-index-handoff.md).

## Index manifests và compatibility

| Profile | CLIP preview | E5 metadata |
|---|---|---|
| Model | `openai/clip-vit-base-patch32` | `intfloat/multilingual-e5-small` |
| Revision | `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268` | `614241f622f53c4eeff9890bdc4f31cfecc418b3` |
| Dimension | 512 | 384 |
| Collection | `issue218_home_interior_1000_clip_v1` | `issue218_home_interior_1000_e5_v1` |
| Named vector | `clip_6f3a271647617274` | `e5_5eff72d6a9d2bbb5` |
| Index version | `issue218-home-interior-1000-v1-clip-v1` | `issue218-home-interior-1000-v1-e5-v1` |
| Counts | 1.000 IDs/1.000 points | 1.000 IDs/1.000 points |
| Normalization/distance | L2/Cosine | L2/Cosine |

CLIP slow processor RGB, text max77; E5 fast/right/max512, masked mean FP32,
`query: `/`passage: ` và recipe đã tiếp nhận `e5-metadata-passage-v1-draft`.
Corpus chưa có prefix; encoder thêm passage prefix một lần. Config/pins đầy đủ
trong `*/inputs/config-draft.json`, cache hashes trong `plan.json`.

Manifest schema chung C5 `issue218-index-manifest-v1`:

- `clip/index-manifest.json` SHA-256
  `8f14d72383ca0d390664be93d5d2ef19c31cb74749ec9b6b63636c96e30120cd`.
- `e5/index-manifest.json` SHA-256
  `1d61cdb9f0333b6ea895ed57ed6e80ff20f8cb96d3d774e2957ace0e44fcaca5`.

Mỗi profile đã kiểm toàn bộ IDs, UUID mapping, metadata payload, model/index/
snapshot versions, named vector, dimension, finite và L2 tolerance1e-5. E5 có
`_corpus` bind corpus/manifest/recipe. Không thiếu/thừa/trùng IDs. CLIP cold
storage copy giữ nguyên bytes gốc; E5 persisted data khớp exact submitted vectors.
Idempotency cả hai profile replay cùng vectors hai lần trên storage test riêng,
đóng/mở lại mỗi lần, persisted IDs/payload/vectors khớp exact; encoder calls0.

## Model calls và smoke thật

| Phần | CLIP asset images | E5 passages | CLIP text | E5 text | CLIP image query | Searches |
|---|---:|---:|---:|---:|---:|---:|
| Lượt partial gốc | 1.000 | 0 | 0 | 0 | 0 | 0 |
| Recovery | 0 | 1.000 | 3 | 3 | 1 | 7 |
| Tổng | 1.000 | 1.000 | 3 | 3 | 1 | 7 |

Tổng2.007 đối tượng encode, không retry/warmup/download/re-encode để kiểm audit.
Recovery nạp CLIP một lần cho queries và E5 một lần cho passages/queries;
CLIP đã nạp một lần ở process gốc. Không tuyên bố chỉ nạp CLIP một lần cho cả
hai process. CPU, batch8/16, torch threads4/interop4, seed0, HF offline.

| Profile | Case | Filters | Kết quả |
|---|---|---|---|
| CLIP text | wooden chair | `{}` | success,10 hits |
| CLIP text | table lamp | category furniture-home | success,10 hits |
| CLIP text | wooden chair | category sentinel vắng | valid_empty,0 hits |
| CLIP image | preview candidate đầu tiên | `{}` | success,10 hits |
| E5 text | wooden chair | `{}` | success,10 hits |
| E5 text | table lamp | category furniture-home | success,10 hits |
| E5 text | wooden chair | category sentinel vắng | valid_empty,0 hits |

Source universe1.000, exact cosine, top10, không threshold; filter hits đúng
metadata, IDs duy nhất trong từng request, không vượt snapshot. Query chỉ chạy
trên private cold copies mới. Đã kiểm predicted cosine float64 transition,
không round fingerprint để che drift. Raw observations nhỏ:
[issue218-smoke-20261218.json](issue218-smoke-20261218.json).
Smoke là kiểm vận hành/contract; không dùng làm benchmark chất lượng hoặc SLA.

## Thời gian, bảo toàn và xác minh archive

- Lượt gốc112,562831s; recovery130,221421s; tổng242,784252s trước đóng gói.
  Không gồm thời gian sửa code/chờ thao tác; không phải latency benchmark.
- Recovery peak RSS1.131.577.344 bytes (~1.079,16MiB). Gốc977.076.224 bytes.
- Sources/cache/inputs/agreement/reference artifacts/origin partial giữ hash
  trước–sau. Baseline200/354, W6 và evidence C2/C3/C4 không đổi trong các lượt.
- Đã đóng clients trước đóng gói; gói loại private smoke copies, idempotency
  storage phụ, `.lock`, weights và secrets. Origin receipts/journals được giữ.
- Kiểm độc lập archive sau run: **2.046 entries,2.045 checksum entries khớp**,
  đủ hai manifest/IDs/mapping, persistence/idempotency receipts và7 observations
  (5 success/2 valid_empty/0 error). Bước kiểm này không nạp model hoặc mở client.

[JSON bằng chứng](issue218-indexes-20261218.json) giữ số liệu/hashes/configs và
phân biệt fixture tests, inference thật, integrity check và tích hợp còn chờ.
Tests gần nhất:46 passed in16.88s; không cộng các lượt có test trùng.

## Trạng thái bàn giao và tích hợp

Index stage đã đạt về kỹ thuật; artifact/URL đã công bố và kiểm tải. Còn commit
báo cáo, mở PR vào develop, CI trên head PR, reviewer khác tác giả và merge theo quy trình. Huyền
nhận gói cho #224, Quỳnh Anh nhận contract cho #201, Khuê nhận index cho #205;
những xác nhận tiếp nhận thực tế sẽ được dẫn riêng sau khi đăng gói.

#199 đã đóng/PR #213 đã merge; #201 và #224 vẫn là phần việc độc lập. K3 #205
cần DB và reconciliation trước quality/latency/E2E. C5 không cần chờ benchmark
hoàn tất để chốt phần index đã bàn giao đúng phạm vi. Không tự sửa DB/protected
fields, default API/UI, model/fusion hoặc threshold trong C5.
