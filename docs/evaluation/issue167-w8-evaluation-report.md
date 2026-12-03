# Báo cáo đánh giá tổng hợp W8 — Issue #167

Ngày tổng hợp: 03/12/2026. Đoàn Thị Minh Khuê, Codex hỗ trợ. Source tài liệu:
develop `f0b9962e9288bb6762d96522fbfba8d9cb183d29`; nhánh
`docs/167-evaluation-handoff`, local/unmerged tại lần kiểm chứng.

Bản công bố: [PR #176 vào develop](https://github.com/Q-Anh2610/SE2026-T03/pull/176),
commit triển khai `e2392e38fccab128bc63ffcacf47334a688975f6`. Mốc công bố
không thay source/môi trường của các lượt đo và kiểm chứng bên dưới.

Báo cáo tổng hợp các lượt đã có; #167 không chạy benchmark model mới, không
chọn lại cấu hình từ held-out test. [Hướng dẫn tái lập và demo](../guides/evaluation-reproducibility-w8.md)
ghi các bước offline chạy được, prerequisites cho model/service và HTTP/UI.
[Kiểm chứng #167](../evidence/issue167-w8-evaluation-checks.md) tách kết quả mới
khỏi bằng chứng lịch sử. Review của Chi về metric/model/index và Quỳnh Anh về
phạm vi còn chờ; báo cáo này chưa nghiệm thu candidate/main/release #169/#170.

## 1. Những kết luận được dữ liệu hỗ trợ

- Validation W5 hỗ trợ lựa chọn **text CLIP+E5/RRF k=20** cho evaluation W6.
  Held-out W6 đo riêng 42 text tiếng Anh và 12 image similarity trên 200
  candidates; không dùng test để tune model, k, passage, filters hoặc ngưỡng.
- HTTP/API/UI hiện phục vụ **CLIP baseline**. Kết quả chất lượng text RRF
  không là điểm chất lượng của đường HTTP/UI đó. Image evaluation giữ CLIP.
- W7 đo service trên CPU/local Qdrant: warm text p50/p95
  **1579.2682/1897.4766 ms**, image **254.4324/320.7342 ms**. Các số này
  không bao gồm HTTP/nginx, PostgreSQL event persistence hoặc UI.
- E2E #149 kiểm chứng hành vi UI/API/DB/index trên runtime đã ghi; không
  thay benchmark ranking hoặc xác lập SLA. Chưa có bằng chứng tương đương
  cho tiếng Việt, SigLIP 2, same-ID hoặc quy mô 1.000–3.000 assets.

## 2. Nguồn bằng chứng và provenance

| Luồng | Lượt được sử dụng | Source/môi trường và giới hạn |
|---|---|---|
| Validation W5, Chi | [Báo cáo #91](issue91-e5-rrf-validation-20261114.md), [raw ZIP/handoff](https://github.com/Q-Anh2610/SE2026-T03/issues/91#issuecomment-6872346483), [grid evidence](../evidence/issue91-e5-rrf-validation-20261114.json), [archive audit #105](../evidence/issue105-archive-metrics-review-20261116.json) | 14/11, Windows 11 build 26200, Python 3.13.7, CPU Intel64 Family 6 Model 140 Stepping 2; torch threads 4/4. Runtime/source hashes trong evidence, không gán source của #167 cho lượt này |
| Held-out W6, Khuê | Chỉ lượt complete [#128 rerun1/raw](../../evaluation/results/issue128-w6-20261119-rerun1/raw-results.json), [report](../../evaluation/results/issue128-w6-20261119-rerun1/report.json), [diễn giải #128](issue128-w6-test-benchmark.md) | 19/11 16:50:16–16:51:39 UTC; Windows 11 `10.0.26200-SP0`, AMD64, Python 3.13.15. Raw không ghi tên CPU cụ thể hoặc Git SHA/source hashes; source đang uncommitted lúc chạy theo báo cáo. Commit công bố không bù được khoảng trống đó |
| Performance W7, Khuê | Chỉ [#150 run2](../../evaluation/results/issue150-w7-20261201-run2/report.json), [provenance](../../evaluation/results/issue150-w7-20261201-run2/provenance.json), [báo cáo](issue150-w7-performance.md) | 01/12 09:52:22–10:00:05 UTC; base `281f50b56f556a1feb0e5340793878740644e493`, dirty=true, 33 source hashes. AMD Ryzen 7 5800HS 8C/16T, RAM 7.95 GB, Windows 11 `10.0.26300-SP0`, Python 3.13.15; CPU/offline, seed 0, torch threads 4/4 |
| UI/API/persistence W7, Khuê | [Bằng chứng #149 UI âm](../evidence/issue149-negative-feedback-ui.md), [runbook E2E](../guides/e2e-search-w7.md) | Runtime `2cd0e5aa88330c2b5d3c4f0ceb4460556f075d9e` qua #159; Node 24.18.1, Python 3.13.15, Playwright Chrome/Docker Linux, CLIP CPU offline. Harness local/dirty có provenance riêng, không gán commit công bố ngược cho lượt chạy |
| HTTP demo W8, Chi | [Demo #161](../guides/issue161-search-demo.md), [evidence](../evidence/issue161-demo-20261201.json) | Runtime `281f50b`, dirty=false do người chạy báo; 3 request tuần tự text/image/empty, PostgreSQL audit. Không phải browser E2E hoặc benchmark chất lượng/latency |

Hai lượt #128/#150 ghi torch 2.8.0, transformers 4.57.1, qdrant-client 1.15.1,
numpy 2.5.4 và Pillow 13.0.0. Danh sách packages, command, input hashes và
storage bindings đầy đủ nằm trong raw/provenance từng lượt; môi trường người
nhận phải ghi riêng. Không so latency W5 với W7 như cùng một máy/protocol.

Lượt #128 đầu bị lỗi serialization sau retrieval text; chỉ rerun1 complete
được dùng cho quality. [#150 run1](../../evaluation/results/issue150-w7-20261201-run1/report.json)
partial do lệch tên trường versions được giữ nguyên; không cộng samples vào
run2. [Tổng kết của Chi #161](issue161-retrieval-summary.md) là nguồn đối chiếu
retrieval, không phải lượt benchmark thứ ba.

## 3. Dataset, model, index và cấu hình

| Thành phần | Binding dùng trong đánh giá |
|---|---|
| Candidate set | `home-interior-clear-200-v3`, 200 assets; [source manifest](../../data/manifests/objaverse_200.json), SHA-256 `9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd` |
| Text queries/labels | [queries](../../data/benchmark/queries.csv), [qrels](../../data/benchmark/qrels.csv), [manifest/split](../../data/benchmark/manifest.yaml); 70 tiếng Anh = 28 validation +42 test |
| Image queries/labels | [queries](../../data/benchmark/image_queries_v1.csv), [qrels](../../data/benchmark/image_qrels_v1.csv), [manifest](../../data/benchmark/image_benchmark_v1.yaml); similarity 20 queries, test 12; không có same-ID |
| Frozen config | [artifact #114](../../evaluation/configs/issue114-w6-retrieval.frozen.json), version `w6-clip-e5-rrf-k20-candidate200-v1`, raw SHA-256 `1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5` |
| CLIP | `openai/clip-vit-base-patch32@3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`, 512D; slow RGB processor/L2, index `issue89-clip-preflight-76d5d2c095b6` |
| E5 metadata | `intfloat/multilingual-e5-small@614241f622f53c4eeff9890bdc4f31cfecc418b3`, 384D; mask-mean FP32/L2, fast tokenizer/right truncation 512, `query: ` / `passage: `; index `issue91-e5-metadata-1588f4dc33fbe62609d8` |
| Text fusion | RRF k=20, weights 1/1, source windows/cutoff 200, filters `{}`; rank fusion giữa CLIP preview và E5 metadata, không cộng vectors/cosine khác không gian |
| Image | CLIP reference candidate200, config `image-exact-all-filtered-rgb-v1-k200`, filters `{}`; không có E5/RRF |

[Freeze runbook](../guides/issue114-w6-freeze.md) và
[handoff retrieval](../guides/issue161-w8-retrieval-handoff.md) giữ đầy đủ
processor/tokenizer, corpus, collection/named vector và fingerprint bindings.
Model/index có cùng tên không đủ để thay thế reference storage.

[Sample 5 #142](../guides/dataset-sample-142.md) chỉ phục vụ setup/smoke, không
là quality universe của benchmark. Snapshot W4 354 assets là dữ liệu của các
lượt khác, không thay candidate200 hoặc corpus E5 đã khóa. Previews, query
images, cache weights và Qdrant storage ngoài Git phải được nhận đúng hashes.

## 4. Metric, mẫu số và kết quả chất lượng

Gọi `R(q)` là tập assets có nhãn relevance **≥1**, `L_K(q)` là K asset đầu
duy nhất trong ranking. Nhãn 0/1/2 được nhị phân hóa; không dùng graded gain
`2^rel-1`. Các metric là macro average theo query, không phải micro theo cặp:

- Recall@K(q) = `|R(q) ∩ L_K(q)| / |R(q)|`; chỉ lấy query có positive.
- Hit@K(q) = 1 nếu giao khác rỗng, ngược lại 0; lấy mọi query thành công.
- Binary DCG@K = tổng `1/log2(rank+1)` tại các vị trí relevant; IDCG đặt
  `min(K, |R(q)|)` positives ở đầu. nDCG=DCG/IDCG; khi IDCG=0, runner ghi 0.

| Split/loại | Query thành công | Mẫu số Recall | Mẫu số nDCG | Mẫu số Hit |
|---|---:|---:|---:|---:|
| Validation text W5 | 28 | 21 | 28 (7 no-positive tính 0) | 28 |
| Held-out text W6 | 42 | 38 | 42 (4 no-positive tính 0) | 42 |
| Held-out image similarity W6 | 12 | 12 | 12 | Không báo cáo trong protocol ảnh |

Bốn text test no-positive: `q0031`, `q0053`, `q0057`, `q0066`.
“Không có positive” nói về bộ nhãn/candidate này; không chứng minh query vô
nghĩa hoặc không có asset phù hợp ở thư viện lớn hơn. Hit text là có ít nhất
một kết quả liên quan, không phải tìm đúng cùng ID. Không biến image similarity
thành bài same-ID bằng cách thêm Hit sau khi đọc kết quả.

### Validation dùng để lựa chọn cấu hình

| Mode W5 | Recall@5 (21) | Recall@10 (21) | Hit@10 (28) | Binary nDCG@10 (28) |
|---|---:|---:|---:|---:|
| CLIP-only | 0.32947 | 0.49300 | 0.75000 | 0.46982 |
| E5-only | 0.16651 | 0.35016 | 0.67857 | 0.36223 |
| RRF k=10 | 0.35006 | 0.56414 | 0.75000 | 0.52589 |
| **RRF k=20, chọn cho W6** | **0.35848** | **0.55620** | **0.75000** | **0.53126** |
| RRF k=60 | 0.31933 | 0.53809 | 0.75000 | 0.52149 |

[ADR 0001](../adr/0001-w6-retrieval-config.md) ghi quyết định và latency
tradeoff. Primary binary nDCG được chốt sau khi nhìn grid W5; không có
equivalence epsilon, ngưỡng cải thiện tối thiểu hoặc latency budget khóa trước.
k20 so k10 tăng nDCG@10 0.00537 nhưng giảm Recall@10 0.00794; không có kiểm
định để gọi chênh lệch này có ý nghĩa thống kê hoặc model tối ưu tổng quát.

### Held-out trên cấu hình đã khóa

| W6 test | Recall@5 | Recall@10 | Binary nDCG@10 | Hit@5 | Hit@10 |
|---|---:|---:|---:|---:|---:|
| Text CLIP+E5/RRF | 0.342925 | 0.579803 | 0.668253 | 0.785714 | 0.880952 |
| Image CLIP similarity | 0.484568 | 0.593526 | 0.664639 | — | — |

42/42 text và 12/12 image thành công, 0 lỗi; từng ranking gồm 200 asset IDs
duy nhất. [Raw](../../evaluation/results/issue128-w6-20261119-rerun1/raw-results.json)
giữ đủ precision và versions từng query. Không so test RRF 0.668253 với
validation CLIP 0.46982 để tính mức cải thiện: khác split và mẫu số. W6 không
có lượt test CLIP-only tương ứng để đưa ra mức cải thiện held-out.

CLI `evaluation metrics` tổng quát nhận `records` ở top level và **từ chối
query không có positive**. Raw W6 có `text.records`/`image.records` và policy
mẫu số riêng của runner #128; không truyền thẳng raw W6 cho CLI rồi tự bỏ
4 query để báo cùng nDCG/Hit. [Auditor archive](../../scripts/verify_issue167_evaluation_archives.py)
đối chiếu riêng policy W6 với raw/report/qrels, không thay metric sản phẩm.

## 5. Hiệu năng service và kiểm chứng HTTP/UI

| Phép đo | Text p50 / p95 (ms) | Image p50 / p95 (ms) | Cách đọc |
|---|---:|---:|---|
| W6 #128 | 1573.7500 / 2270.0622 | 216.8819 / 8163.2977 | Mỗi query một call, 0 warm-up; 42/12 mẫu. Image p95 nearest-rank với n=12 bằng max; không là phân phối warm ổn định |
| W7 #150 cold first service call | 1938.1063 / 2055.1407 | 494.4457 / 522.3577 | 3 fresh processes mỗi loại; không flush OS/disk cache. Với n=3, p95 là max |
| W7 #150 warm | 1579.2682 / 1897.4766 | 254.4324 / 320.7342 | 5 warm-ups mỗi loại, 3 passes; 126 text/36 image measured, concurrency=1 |

Nearest-rank lấy mẫu thứ `ceil(p*n)` sau sort. Throughput warm dùng số thành
công chia toàn wall window từng loại: text `126/205.0499517` = **0.614484/s**,
image `36/9.2967895` = **3.872305/s**; không lấy nghịch đảo p50. Tổng #150:
6 cold +10 warm-up +162 warm =178 calls, 0 lỗi, 8 worker PIDs.

Timer service gồm encoding, readiness/audit trong call, local Qdrant và
retrieval/fusion; image gồm đọc/decode file. Model load/runtime setup/
setup-to-first-result được ghi riêng trong [raw workers](../../evaluation/results/issue150-w7-20261201-run2/).
Không cộng các pha lồng nhau, không dùng first service call thay thời gian từ
khởi chạy process tới kết quả. [Protocol](../configs/issue150-performance-protocol-v1.json)
SHA-256 `6425907e03d67b5481df3f6477eef57b82ea15f48a5d7080e74395e3998e2e36`
ghi trước phép đo; không có SLA khóa sẵn.

E2E #149 tại runtime `2cd0e5a`: bốn ca UI feedback âm đạt **4/4**, full suite
đạt **20/20**; bốn ca là subset, không cộng thành 24. Full audit đối chiếu
26 UI events và 10 receipts (8 UI +2 API trực tiếp). [Bằng chứng gốc](../evidence/issue149-negative-feedback-ui.md)
giữ attachment/hash, lỗi trước đó, máy và source/harness riêng; số test của
Duy hoặc Chi không cộng vào lượt Khuê. Thời gian hoàn tất suite không là
latency request. HTTP demo #161 3/3 cũng không là quality benchmark hoặc SLA.

## 6. Tái lập, bảo toàn và việc cần review

Kiểm chứng mới #167 trên Python 3.13.15:

- 141 regression tests fixture đạt; demo metric tổng quát đạt Recall@2=0.75,
  Hit@2=1, nDCG@2=0.622038473168458 trên hai query **tự tạo để kiểm số học**.
- Frozen tracked pins đạt. `--local-inputs` exit 2 vì thiếu manifest CLIP #89
  trong worktree; chưa chạy model, live storage audit, HTTP hoặc E2E mới.
- [Archive audit](../evidence/issue167-w8-archive-audit.json) khớp metric W6
  với qrels và raw/report, khớp timing/accounting W7; 66 protected tracked
  files giữ nguyên raw bytes trong lần kiểm. Storage preservation là bằng
  chứng lịch sử của #150, không phải kiểm storage gốc mới.

Giữ nguyên frozen config, query/qrels/split, corpus, raw của cả lượt complete
và partial, provenance và lỗi lịch sử. [Byte policy](../guides/performance-w7.md)
phân biệt hash raw và so nội dung CRLF/LF: review #150 có 5/33 source hashes
khớp raw, 28 khớp nội dung sau chuẩn hóa **trong bộ nhớ**; không ghi ngược file
để làm pin xanh. [`.gitattributes`](../../.gitattributes) quyết định EOL theo
đường dẫn; hash mismatch phải xử lý bằng handoff đúng bytes.

Giới hạn còn lại: nhãn/miền dữ liệu nhỏ, không có confidence intervals hay
benchmark tiếng Việt, không có SigLIP 2 quality test cùng protocol, ảnh là
preview similarity thay vì hình học mesh. Mẫu cold/warm và host load có giới
hạn; chưa có SLA/capacity/storage budget hoặc nghiệm thu release. Cache/model/
input thiếu không được thay bằng download/rebuild hoặc snapshot khác cho tiện.

- [ ] Chi review metric, pins và mô tả model/index; chưa có xác nhận #167.
- [ ] Quỳnh Anh review phạm vi báo cáo và các kết luận phục vụ bản nộp.
- [ ] Khi công bố #167, liên kết lại SRS FR-11/mục 7–8 và kiến trúc mục 7
  theo [phản hồi PR #175](https://github.com/Q-Anh2610/SE2026-T03/pull/175#issuecomment-7369949970).
- [ ] Nếu cần rerun model, nhận đủ local inputs/cache/storages đúng hashes,
  dùng output mới và ghi môi trường/commit thực tế; không thay raw lịch sử.
- [ ] CI/review/merge và gates #169/#170 được xác minh riêng khi có PR/candidate.
