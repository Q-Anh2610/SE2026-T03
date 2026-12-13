# C2 - so sánh CLIP và SigLIP 2 trên cùng benchmark (#196)

## Kết luận trong phạm vi đã đo

**SigLIP 2 được chọn trên validation theo protocol đã chốt**, với nDCG@10
trung bình có trọng số bằng nhau của text/ảnh là **0,715226**, CLIP **0,547660**.
Không dùng test để chọn lại model hoặc thay protocol. Trên test, SigLIP 2 có
Recall@5/10 và binary nDCG@10 cao hơn CLIP ở cả text lẫn image similarity,
đồng thời warm service latency cao hơn trên máy này. Đây là đề xuất về
chất lượng trong benchmark 200 asset, không phải quyết định tự đổi model web.
HTTP/UI vẫn dùng CLIP; frozen CLIP+E5/RRF W6 không bị thay thế hoặc chỉnh sửa.

## Source, dữ liệu và protocol

- Issue: [#196](https://github.com/Q-Anh2610/SE2026-T03/issues/196).
- Source đo thực tế: `567aa6ec2d6290a2fa7d67153660bd2d54a4d0f1`, nhánh `test/196-clip-siglip2-comparison`.
  User đã cung cấp SHA đầy đủ và working tree sạch trước lượt chạy. Runner
  không gọi Git; audit đối chiếu **35 executable/config source files** theo hashes.
  Các commit tài liệu sau không được gán ngược thành source của phép đo.
- Protocol: [`issue196-model-comparison-v1.json`](../../evaluation/configs/issue196-model-comparison-v1.json),
  SHA-256 `e6cd0750d93492aad63c210998769c0aaaf799cacfb7872ff42c4526eb8d3c54`.
- Candidate: cùng 200 asset/preview/nhãn/split; snapshot `home-interior-clear-200-v3`.
  Text 70 tiếng Anh, split 28/42; image 20 similarity, split 8/12. Không có same-ID.
- CLIP revision `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`, 512D;
  SigLIP 2 revision `75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2`, 768D.
  Native preprocessing/processor/tokenizer của mỗi checkpoint; xem [Model Card](../model-card.md).
- Windows 11 `10.0.26300`, Python 3.13.7, CPU Intel64 Family 6 Model 140 Stepping 2,
  8 logical CPUs; RAM tổng 7,74 GiB, available khoảng 2,07 GiB trước validation.
  CPU FP32, torch threads 4/interop 4, seed 0; một process riêng mỗi model,
  tuần tự CLIP rồi SigLIP 2. Torch 2.8.0, Transformers 4.57.1, Qdrant client
  1.15.1, NumPy 2.5.4, Pillow 13.0.0. Không tải model trong worker.
- Dùng `TextSearchService` và `ImageSearchService` của sản phẩm; exact cosine,
  filters rỗng, candidate limit 200, sort/dedup theo implementation hiện hành.

## Kết quả chất lượng và warm service latency

| Split | Model | Query | N / N Recall | Recall@5 | Recall@10 | nDCG@10 | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|---|
| validation | CLIP | text | 28 / 21 | 0.329473 | 0.492996 | 0.469824 | 78.608 | 88.262 |
| validation | CLIP | image | 8 / 8 | 0.311771 | 0.410476 | 0.625497 | 425.042 | 601.669 |
| validation | SigLIP 2 | text | 28 / 21 | 0.447056 | 0.633878 | 0.599605 | 351.877 | 371.387 |
| validation | SigLIP 2 | image | 8 / 8 | 0.459042 | 0.632311 | 0.830846 | 880.657 | 1038.981 |
| test | CLIP | text | 42 / 38 | 0.394618 | 0.581198 | 0.672967 | 76.137 | 84.808 |
| test | CLIP | image | 12 / 12 | 0.484568 | 0.593526 | 0.664639 | 416.144 | 509.562 |
| test | SigLIP 2 | text | 42 / 38 | 0.417369 | 0.622232 | 0.736038 | 348.805 | 364.048 |
| test | SigLIP 2 | image | 12 / 12 | 0.585751 | 0.675074 | 0.829010 | 869.482 | 921.169 |

N là số query chất lượng, N Recall loại no-positive: text validation 21/28,
text test 38/42; ảnh 8/8 và 12/12. Qrels grade >= 1 được coi là positive;
binary nDCG tính 0 cho no-positive và giữ trong mẫu số. Không dùng graded gain.
Quality lấy repetition đo đầu của mỗi query, không nhân sample size chất lượng
lên ba lần. Mỗi model có 84/24 warm samples text/ảnh validation, 126/36 test.

p50/p95 là nearest-rank trên ba lượt warm service call mỗi query; trước đó
có một first call và 5 warm-up calls mỗi loại query. Timer gồm encode,
kiểm versions/payload, local Qdrant count/query, sort/dedup; ảnh đã đọc bytes
vào RAM, decode vẫn trong timer. Loại model load, copy/open/audit index,
metrics và serialize. Không phải latency HTTP/UI/DB hoặc SLA.
Trên test, p95 SigLIP 2/CLIP khoảng **4,29 lần text**, **1,81 lần ảnh**.

## Tài nguyên và chi phí khởi tạo

| Split | Model | Peak working set GiB | CPU process s | Model load ms | First text call ms |
|---|---|---|---|---|---|
| validation | CLIP | 1.003 | 99.297 | 2418.910 | 230.455 |
| validation | SigLIP 2 | 1.144 | 256.984 | 424.669 | 4708.506 |
| test | CLIP | 0.985 | 130.766 | 2128.625 | 236.389 |
| test | SigLIP 2 | 1.131 | 347.938 | 418.801 | 4591.375 |

CLIP có **151.277.313 parameters**, cache weights `pytorch_model.bin`
**605.247.071 bytes**. SigLIP 2 có **375.187.970 parameters**, weights
`model.safetensors` **1.500.800.904 bytes**. Hash weights giữa validation/test
khớp nhau; raw workers ghi hashes của mọi cache file được dùng.

Peak là OS process working set/RSS gồm interpreter/imports/model/index,
không phải memory riêng model, tổng committed memory hoặc VRAM. Cache và loader
khác nhau; SigLIP 2 nạp tokenizer lazy trong first text call, CLIP nạp tokenizer
trong constructor. Vì vậy không dùng riêng cột model-load để kết luận model
nào khởi động nhanh hơn. Không có thí nghiệm cold-cache/máy độc lập hoặc kiểm
định độ ổn định latency qua nhiều phiên; nền RAM hạn chế được ghi rõ.

## Trình tự, accounting và bảo toàn

- Validation thực tế: 13/12/2026 **21:42:46-21:44:57 Asia/Saigon**;
  `data/processed/issue196/validation-20261213t1443/report.json`, SHA-256 `b26455b4128327fa01d5912366fcedd5ea358b3813618d1bec9fa5eddb022508`.
- Decision được tạo sau validation, trước test, chọn SigLIP 2;
  `data/processed/issue196/decision-20261213t1446.json`, SHA-256 `d74ddfcbdc7ed6a5a4e630ed737b8a431ad902a4e2da9b9ed668c08edc782dfe`. Helper kiểm worker hashes và tính lại
  metrics từ raw/qrels trước khi lưu quyết định. Không sửa source/cấu hình theo test.
- Test thực tế: **21:45:48-21:48:32 Asia/Saigon**;
  `data/processed/issue196/test-20261213t1448/report.json`, SHA-256 `5b87c0da0983bcb4afb67f7bf8d7f18d9194f9a24b34c6b6ac1d4513c2348d1b`.
- **588 calls** = 240 validation + 348 test = 8 first calls + 40 warm-up +
  540 measured warm calls. Không lỗi/skip/query retry, top10 ổn định theo policy;
  không có lượt model rerun để lấy lại kết quả. Đây là service calls, không phải
  588 pytest tests, HTTP requests hoặc E2E cases.
- Hai nguồn index chỉ được copy rồi query trên copies. Audit pre/post xác minh
  200 points/ID/payload/version; bytes source stores trước/sau vẫn khớp. Không
  rebuild/upsert/delete reference stores, không đổi frozen config hoặc raw lịch sử.
- Audit offline bằng công thức độc lập xác minh mọi per-query/macro quality,
  nearest-rank p50/p95, sample accounting, decision, runtime/cache/source hashes;
  đồng thời đối chiếu lại **235 input files** và bytes hai stores local.
  [JSON audit](../evidence/issue196-c2-audit.json). Helper audit trong gói evidence
  chỉ dùng Python standard library, không gọi Git/model/DB. Audit này do Codex
  thực hiện, không thay review của một thành viên khác.

Inputs ban đầu thiếu 20 ảnh và ba tokenizer files. Đã khôi phục đúng
**7.507.909 bytes ảnh + 34.410.839 bytes tokenizer**, theo hashes/revision đã pin,
không tải lại weights. Một ảnh gặp ConnectionError trong lần tải đầu, được tải
lại thành công trước benchmark; giữ cả hai receipts. Preflight sau khôi phục
READY, model chưa nạp tại bước đó. Không đổi query/qrels/split hoặc thay ảnh khác.

## Tái lập và nhận evidence

Checkout đúng source đo trên, nhận/cài dependencies đã pin và cache/input đúng
hashes; chạy từ repo root trong Git Bash. Các lệnh bên dưới minh họa output mới,
không ghi đè folders của lượt đã công bố. Chỉ chạy model khi được giao lượt tái lập.

```bash
backend/.venv/Scripts/python.exe -B scripts/run_issue196_model_comparison.py preflight
```

```bash
backend/.venv/Scripts/python.exe -B scripts/run_issue196_model_comparison.py run --split validation --source-sha 567aa6ec2d6290a2fa7d67153660bd2d54a4d0f1 --protocol-sha e6cd0750d93492aad63c210998769c0aaaf799cacfb7872ff42c4526eb8d3c54 --output data/processed/issue196/validation-repro-1 --acknowledge-model-run
```

```bash
backend/.venv/Scripts/python.exe -B scripts/run_issue196_model_comparison.py select --report data/processed/issue196/validation-repro-1/report.json --output data/processed/issue196/decision-repro-1.json
```

```bash
backend/.venv/Scripts/python.exe -B scripts/run_issue196_model_comparison.py run --split test --source-sha 567aa6ec2d6290a2fa7d67153660bd2d54a4d0f1 --protocol-sha e6cd0750d93492aad63c210998769c0aaaf799cacfb7872ff42c4526eb8d3c54 --output data/processed/issue196/test-repro-1 --validation-decision data/processed/issue196/decision-repro-1.json --acknowledge-model-run
```

Raw outputs/logs/copies ở vùng ignored `data/processed/issue196/`, không commit
weights, index copies hoặc bulk ảnh. Gói `issue196-c2-evidence-567aa6e.zip` gồm
reports/raw samples, decision, receipts, input manifests/query/qrels, đúng source
đã đo, helper audit và SHA-256 từng payload. Không kèm weights, previews, query
image bytes hoặc Qdrant storage; xem nguồn nhận trong manifests/runbook nếu
muốn chạy inference lại. Link attachment GitHub được chủ Issue bổ sung khi đăng.

## Giới hạn và trạng thái nghiệm thu

Candidate nhỏ, một miền; text chỉ tiếng Anh, ảnh chỉ similarity. Test này từng
được dùng ở W6/W7, không gọi là test mới chưa từng quan sát. Không suy kết quả
sang tiếng Việt/OOD/same-ID/multi-view/scale hoặc cam kết SLA. Không có ngưỡng
cải thiện tối thiểu/ngân sách latency đã được nghiệm thu; model mới là ứng viên
chất lượng có đánh đổi vận hành, cần owner review trước tích hợp HTTP.

Raw chỉ lưu top10 và hash full ranking 200: đủ tái tính metrics @5/@10 nhưng
không dựng lại 190 ranks dưới từ archive. Model-load/first-call dùng cache có
sẵn, không so với kết quả lịch sử khác protocol hoặc tuyên bố cold-cache.

Local adapter tests trước đó **77/77**, runner/metrics/worker fixture tests
**56/56**; không cộng thành một suite hoặc thay bằng số service calls. Các lượt
này không chứng minh CI xanh. Code C2 đã commit `7bdfe22`, `567aa6e`; kết quả/
tài liệu bổ sung đang local tại mốc báo cáo. Còn PR vào develop, required checks,
review độc lập và tích hợp theo quy trình; chưa tự đóng #196 hoặc phát hành.
