# Issue #150 — W7 hiệu năng trên cấu hình khóa

## Kết quả và trạng thái bàn giao

Lượt hoàn chỉnh **run2** ngày 01/12/2026 đạt **178/178 service calls**, không lỗi:
6 cold calls trong 6 tiến trình riêng, 10 warm-up và **162 measured warm calls**
(126 text, 36 image). Đo trên service sản phẩm CLIP/E5/RRF và image, CPU/Qdrant
local; không thay model/index/config/query/qrels hoặc bật runtime dùng chung.

**Kết quả đo được tạo trước commit công bố trên diff local.** HEAD/base khi đo:
`281f50b56f556a1feb0e5340793878740644e493`, nhánh
`test/150-w7-performance-benchmark`, `working_tree_dirty=true`. Không gán commit
tạo sau cho lượt đo này. Review/tích hợp/nghiệm thu Issue là bước riêng; xác nhận
phạm vi của Chi/Quỳnh Anh được ghi bên dưới, chưa thay thế formal Approve. Code, protocol và
raw JSON được bàn giao trên [nhánh nhiệm vụ](https://github.com/Q-Anh2610/SE2026-T03/tree/test/150-w7-performance-benchmark);
SHA công bố và PR review được ghi trong bàn giao Issue #150. Việc công bố không
biến kết quả local thành lượt chạy mới trên commit đó.

[Report máy đọc](../../evaluation/results/issue150-w7-20261201-run2/report.json),
[provenance và source hashes](../../evaluation/results/issue150-w7-20261201-run2/provenance.json),
[runbook](../guides/performance-w7.md),
[protocol v1](../configs/issue150-performance-protocol-v1.json).

## Cấu hình, dữ liệu và môi trường

- Frozen config: `w6-clip-e5-rrf-k20-candidate200-v1`, SHA-256
  `1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5`.
  Đầu vào và handoff giữ theo #114/#128; không chuyển sang rebuild #135 khi
  benchmark binding của rebuild chưa được review.
- Protocol SHA-256:
  `6425907e03d67b5481df3f6477eef57b82ea15f48a5d7080e74395e3998e2e36`.
  Đã ghi trước run1; sửa harness đọc schema ở run2 không đổi protocol.
- Dataset `home-interior-clear-200-v3`, **200 candidates**; source SHA-256
  `9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd`.
  Test split cố định: **42 text tiếng Anh**, **12 image similarity**, không có
  same-ID query. Qrels chỉ kiểm hash; không tính/tune quality metric.
- Text: CLIP text-to-preview + E5 text-to-metadata, RRF k=20, weights 1/1,
  cửa sổ/cutoff 200, filters `{}`. Service version thực trả về
  `experimental-fusion-v1-4f51ac0f1b059492`.
- CLIP `openai/clip-vit-base-patch32@3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`,
  index `issue89-clip-preflight-76d5d2c095b6`, 512D, slow processor/RGB/L2.
- E5 `intfloat/multilingual-e5-small@614241f622f53c4eeff9890bdc4f31cfecc418b3`,
  index `issue91-e5-metadata-1588f4dc33fbe62609d8`, 384D, fast tokenizer,
  right truncate512/mask-mean fp32/L2 và query/passage prefixes theo freeze.
- Image: CLIP image-to-preview, `image-exact-all-filtered-rgb-v1-k200`.
- Hardware thực ghi nhận: **AMD Ryzen 7 5800HS**, 8 cores/16 logical CPUs;
  RAM vật lý **7,951,708,160 bytes**. Windows 11 `10.0.26300-SP0`, Python 3.13.15,
  **CPU**, seed 0, torch intra/inter-op threads **4/4**; không dùng GPU.
- Packages: torch 2.8.0, transformers 4.57.1, qdrant-client 1.15.1, numpy 2.5.4,
  Pillow 13.0.0, pydantic 2.14.1, tokenizers 0.22.2. Offline/cache local,
  không cài dependency hoặc tải weights/dataset mới.
- Run2: **09:52:22.143292–10:00:05.058425 UTC** (16:52–17:00, Asia/Bangkok).
- Source đã chạy: runner SHA-256
  `d0729193b41aef910c0505b8a96f50cbcd0399c44982d0875f27194ccbfbf195`;
  module timing SHA-256
  `fc393ae6adc159dcbc7c691fa038a7aab47963598ce67c539b9103d0ab7db167`.
  Toàn bộ 33 source module hashes được lưu trong provenance.

## Lệnh đã chạy và phương pháp

Từ repo root, dùng venv hiện có:

```powershell
rtk proxy D:/mywork/SE2026-T03/backend/.venv/Scripts/python.exe -B scripts/verify_issue114_frozen_config.py --repo . --expected-sha256 1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5 --local-inputs
rtk proxy D:/mywork/SE2026-T03/backend/.venv/Scripts/python.exe -B -m pytest -c backend/pytest.ini evaluation/tests backend/tests/unit/test_issue114_frozen_config.py backend/tests/unit/test_rrf.py -q -p no:cacheprovider
rtk proxy D:/mywork/SE2026-T03/backend/.venv/Scripts/python.exe -B scripts/run_issue150_performance.py --output evaluation/results/issue150-w7-20261201-run2 --work-root data/runtime/issue150/work --acknowledge-frozen-benchmark
```

Verifier: exit 0, `frozen_config_verified`, `local_inputs_verified=true`.
`test_authorized=false` là giới hạn checker không xác minh GitHub; người thực
hiện chủ động chạy benchmark trong phạm vi Issue bằng cờ xác nhận. Tests:
**141 passed in 18.63s**. Runner: exit 0, `status=complete`.

Mỗi loại có 3 process cold, query đầu CSV cố định (`q0001`, `imgq0001`), không
inference trước call đầu. Warm dùng process mới riêng cho từng loại, 5 warm-up
và 3 passes toàn split, shuffle bằng `Random(0)`. Chỉ một worker tại mỗi thời
điểm; không retry, skip hoặc đổi query để cải thiện latency.

`perf_counter_ns()` đo service-call wall time; gồm encoding, kiểm tra index và
retrieval/fusion. Ảnh gồm đọc file/decode. Timer dừng trước kiểm versions và ghi
raw sample. Percentile nearest-rank, hạng `ceil(p*n)`; warm-up/errors không vào
phân phối thành công. Throughput warm dùng số call thành công / toàn wall window
từng loại (gồm validate/ghi raw và ca lỗi), không dùng nghịch đảo percentile.

## Warm latency và throughput tuần tự

| Loại | Query × passes | Thành công/lỗi | p50 (ms) | p95 (ms) | Min/max (ms) | Wall window (s) | Thành công/s |
|---|---:|---:|---:|---:|---:|---:|---:|
| Text CLIP + E5/RRF | 42 × 3 | **126/0** | **1579.2682** | **1897.4766** | 1431.5840 / 2260.1548 | 205.0499517 | **0.6144844** |
| Image CLIP | 12 × 3 | **36/0** | **254.4324** | **320.7342** | 210.3231 / 348.6831 | 9.2967895 | **3.8723045** |

Raw samples, thứ tự query/repetition và response versions:
[text](../../evaluation/results/issue150-w7-20261201-run2/warm-text-1.json),
[image](../../evaluation/results/issue150-w7-20261201-run2/warm-image-1.json).
10 warm-up đều thành công và chỉ nằm ở phase `warmup`.

## Cold tách biệt với warm

Các giá trị dưới đây tính bằng **ms**, 6/6 call đầu thành công, mỗi hàng một
Python/model process mới. Model load **nằm trong** runtime setup, không cộng lại.
Setup-to-first-result gồm import/setup/audits và call đầu cùng validate/ghi mẫu;
không gồm process launch, copy storage trước worker hoặc dọn storage sau worker.

| Loại/lượt | Model load | Runtime setup | First service call | Setup-to-first-result |
|---|---:|---:|---:|---:|
| Text 1 | 4347.9318 | 24839.4785 | 2055.1407 | 26896.8638 |
| Text 2 | 3422.8045 | 21179.2660 | 1938.1063 | 23119.6115 |
| Text 3 | 3391.4336 | 21155.7252 | 1918.1663 | 23076.0909 |
| Image 1 | 1552.2036 | 20504.5781 | 522.3577 | 21028.9181 |
| Image 2 | 1328.6732 | 20048.7493 | 475.5197 | 20526.1203 |
| Image 3 | 2505.6762 | 21702.7596 | 494.4457 | 22198.8164 |

First-call p50/p95: text **1938.1063 / 2055.1407 ms**, image
**494.4457 / 522.3577 ms**. Với n=3, p95 là max; không suy tail latency ổn định.
Cold ở đây là fresh process/model, **không xóa OS page/disk caches**.

## Audit và bảo toàn

- Mỗi worker chỉ mở **verified private copies** của Qdrant reference. Không
  mở originals bằng client, không rebuild/seed/upsert/delete, không tác động stack
  E2E/shared runtime. Helper #135 từ chối hot SQLite sidecars; hashes storage
  bỏ qua `.lock` theo cùng quy ước của helper.
- CLIP fingerprint trước query ở mọi worker:
  `5db69a3156a6b1a428d1f0c1f7d2d891c9ec99266d55ebc7d93a7926fb2093e9`;
  E5 ở các worker text:
  `91a0cb9729333d90b38677fa740832a424be57e9d029f896a2c42eb0fdc1be1f`.
- Kết quả mỗi call có đủ **200 asset IDs duy nhất**, đúng candidate universe;
  model/index/snapshot/config và RRF params khớp freeze. Raw lưu ranking hash,
  không tính quality metric hoặc so ranking để chọn lại cấu hình.
- [31 input-file hashes](../../evaluation/results/issue150-w7-20261201-run2/input-hashes.json)
  (kể cả query images thực dùng) và **33 source modules** trước/sau khớp.
  [Storage audit](../../evaluation/results/issue150-w7-20261201-run2/storage-audit.json)
  xác nhận cả hai original storages trước/sau khớp. Qrels/query/config không đổi.
- Kiểm độc lập sau run: **8 workers/PIDs**, 6 cold + 10 warm-up + 162 warm =
  **178 calls, 0 errors**, đúng shuffle/order/count từng pass; tính lại nearest-rank
  p50/p95 và throughput từ raw khớp report; đọc lại input/source/storage hashes
  vẫn khớp. Output: `independent_counts_percentiles_hashes_verified`, exit 0.
- Không có `.env`, credentials, weights, index copies hoặc bulk data trong
  report. Stderr/model logs chỉ nằm dưới vùng runtime ignored.

## Lịch sử lỗi harness và giới hạn kết luận

[Run1 partial](../../evaluation/results/issue150-w7-20261201-run1/report.json) được
giữ nguyên: cold text thành công; cold image thực thi service nhưng kiểm response
bị `KeyError` vì harness đọc `model_id/model_revision` thay vì trường
`SearchExecutionVersions.model_version`. Đã sửa theo schema sản phẩm, thêm test
dùng schema thật và chạy regression 141/141 trước run2. Không sửa sản phẩm,
freeze, protocol hoặc raw cũ. Run1 không được dùng làm lượt hoàn chỉnh hoặc gộp
mẫu vào run2. Hash inputs/source/storage của run1 cũng giữ nguyên trong lượt đó.

- Không đo HTTP/nginx, DB event persistence, UI hoặc Qdrant server; số đo service
  này **không chứng minh deadline UI 15 giây** hoặc cold-start #147 đã ổn định.
- Không có budget pass/fail latency đã khóa. Không phát hiện lỗi service trong
  run2; không từ đó khẳng định đạt SLA hay đủ tải concurrent cho demo.
- Background load, scheduler, thermal state và disk/page cache không kiểm soát.
  Có thao tác đọc log/progress nhỏ trong lượt, không có suite tests/model job khác
  do người thực hiện khởi chạy đồng thời. Máy khác không được so trực tiếp khi
  chưa đồng nhất phương pháp/điều kiện.
- Qdrant local trên 200 candidates, đầy đủ audits của sản phẩm; không suy throughput
  khi chuyển sang server, nhiều người dùng hoặc dataset lớn.
- Chưa có lượt benchmark model thật được Chi/Quỳnh Anh chạy lại độc lập. Khuê phụ
  trách harness/report; **Lê Thị Linh Chi** review model/index/freeze, **Vũ Nguyễn
  Quỳnh Anh** review giới hạn khi liên hệ với API/DB/demo. Issue chưa tự đóng.

## Phản hồi review trên PR #165

- [Chi — model/index và phương pháp đo](https://github.com/Q-Anh2610/SE2026-T03/pull/165#issuecomment-7309904339),
  tại `9ed2283ef0edefe5e4ff32ad291bc6d70a6ba2fe`: không có blocker trong bindings
  và phương pháp từ source/evidence đã công bố; kiểm độc lập số worker/calls,
  percentile/throughput và đối chiếu hashes. Chi chạy fixture suite riêng đạt
  **141 passed, 29.69s, Python 3.13.7**; đây không phải lượt đo model thật hoặc
  tests của Khuê. Trong 33 source modules, 5 khớp raw và 28 khớp nội dung khi đối
  chiếu CRLF/LF; xem [byte policy trong runbook](../guides/performance-w7.md#đối-chiếu-byte-khi-review-trên-checkout-khác).
  Reviewer kiểm được 12 snapshot files + 7 local bindings; thiếu 12 query images.
  Đối chiếu storage là từ evidence, không kiểm trực tiếp lại storage của Khuê.
- [Quỳnh Anh — provenance/API/DB/demo](https://github.com/Q-Anh2610/SE2026-T03/pull/165#issuecomment-7312441354),
  tại `f857d33f43d21e8c3779f8fc4665e08b3155b69d`: chấp nhận report/runbook làm đầu
  vào hiệu năng cho readiness #146 trong phạm vi **service CPU/Qdrant local**;
  không yêu cầu đổi API/DB/contract. Đây là source/docs review, chưa chạy lại
  benchmark hoặc kiểm độc lập toàn bộ raw/input/storage hashes. HTTP/UI/DB vẫn
  dùng bằng chứng #149 riêng; không suy ra toàn M6/W7 hoặc #146 đã nghiệm thu.
- Yêu cầu làm rõ LF/CRLF đã được bổ sung trong runbook; không sửa raw hashes,
  protocol, code đo hoặc kết quả của cả hai lượt. Mô tả PR/checklist Issue theo
  dõi CI trên HEAD mới nhất, formal Approve, tích hợp và nghiệm thu riêng; các
  comment xác nhận phạm vi nêu trên không phải Approve.

## Checklist triển khai/kiểm chứng và review

- [x] Có lệnh chạy, SHA/base và source hashes thực tế, config/data/index versions,
  hardware/OS/packages/seed/threads và raw samples.
- [x] Warm p50/p95/throughput và cold/setup/first-call tách biệt; đủ số lượt,
  lỗi/phương pháp/giới hạn được ghi rõ.
- [x] Không thay selection hoặc query/qrels; original storages và inputs bảo toàn.
- [x] Có report/raw nhỏ tại repo; giữ run1 lỗi, logs/weights/bulk ngoài Git.
- [x] 141 regression tests đạt; kiểm độc lập counts/arithmetic/hashes đạt.
- [x] Chuẩn bị bộ code/protocol/report/raw JSON để bàn giao trên nhánh nhiệm vụ;
  giữ đúng provenance trước commit. Trạng thái push/PR xem bàn giao Issue #150.
- [x] Chi xác nhận model/index và phương pháp đo trong phạm vi source/evidence;
  Quỳnh Anh xác nhận provenance/giới hạn và nhận báo cáo làm đầu vào #146.
- [x] Bổ sung byte policy LF/CRLF theo review, giữ nguyên bằng chứng run1/run2.
- [ ] CI trên HEAD mới nhất, formal Approve và nghiệm thu/tích hợp theo quy trình
  nhóm; xem trạng thái hiện tại trên [PR #165](https://github.com/Q-Anh2610/SE2026-T03/pull/165),
  không lấy local tests hoặc comment xác nhận phạm vi thay CI/approval.
