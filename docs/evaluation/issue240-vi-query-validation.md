# Validation dịch query Việt→Anh cho C5 — #240

Chi hoàn thành module retrieval opt-in và lượt validation đã khóa. Trên 6 query
Việt, Recall@10 tăng **13,54% → 38,89%**, binary nDCG@10 **10,17% → 38,84%**.
Ranking đầy đủ 200 ứng viên của 6 query Anh và lượt cache ổn định trong tolerance
1e-6. Chọn phương án làm ứng viên opt-in để owner review; giữ mặc định hiện có.
Đây là validation lịch sử, không là phép đo test độc lập hoặc bằng chứng HTTP/UI.

## Source, protocol và inputs

- Base source `5749e50554a60098f9b28c36a110a94ce9f21feb`; runner v2/tests còn local
  khi đo. Không gán SHA base thành SHA executable mới. Report lưu SHA-256 của
  14 executable/config/test files; audit đối chiếu tất cả với source đang bàn giao.
- Protocol v2 SHA-256 `2006bed625530e48d66cb8e48fe26455ca3d19f6254df56d0b6a9db69a305a42`.
  V2 sửa chi phí coordinator và thời điểm gate RAM trước model run đầu tiên;
  v1, mọi query/qrels, model/options, metric, số calls và ngân sách số giữ nguyên.
- [Gói validation của Khuê](https://github.com/Q-Anh2610/SE2026-T03/issues/240#issuecomment-8054946315):
  12 query Anh–Việt, 6 nhóm, 12.000 qrels trên đúng 1.000 candidate IDs.
  ZIP SHA-256 `5cf86b6d5ffbe64316563db98700bd279a17713cbee819135d66f10e1189db24`.
  Gói không chứa test. Receipt liên kết qrels cuối đã adjudicate của K3; Chi
  không tái gán nhãn hoặc dùng câu Anh benchmark làm output translator.
- Dịch `Helsinki-NLP/opus-mt-vi-en@c8d2853e77f5fae31124d993e0b35176b1c8914e`,
  Apache-2.0; native Marian/SentencePiece/Moses, CPU FP32, greedy/beam1, input
  128 tokens không truncate, tối đa 96 output tokens, deadline 10 giây, cache128.
  8 files được kiểm hashes. Tổng bytes 8 files là 291.739.818, không là tổng disk
  cache Windows hoặc working set. Pins chi tiết ở [JSON evidence](../evidence/issue240-validation-v2.json).
- CLIP/index/snapshot giữ đúng [C5 handoff](../guides/issue218-index-handoff.md),
  CLIP 512D/Cosine, candidate1000, top200, exact/filters/dedup baseline, threshold tắt.

## Chất lượng

Macro theo query, relevance ≥1, nDCG nhị phân, cùng metric implementation của
evaluation và công thức audit offline độc lập. Không loại query dịch kém.

| Ngôn ngữ | Luồng | Query | Recall@5 | Recall@10 | nDCG@10 |
|---|---|---:|---:|---:|---:|
| Anh | CLIP baseline | 6 | 62.30% | 71.33% | 82.66% |
| Anh | Module bật | 6 | 62.30% | 71.33% | 82.66% |
| Việt | CLIP baseline | 6 | 5.21% | 13.54% | 10.17% |
| Việt | Module bật | 6 | 26.74% | 38.89% | 38.84% |

| Query Việt | Positive | Recall@10 baseline | Recall@10 dịch | nDCG@10 dịch |
|---|---:|---:|---:|---:|
| `k3-microwave-vi` | 16 | 6.25% | 25.00% | 48.86% |
| `k3-ottoman-vi` | 7 | 0.00% | 0.00% | 0.00% |
| `k3-radiator-vi` | 2 | 0.00% | 50.00% | 20.44% |
| `k3-stacked-books-vi` | 6 | 0.00% | 50.00% | 52.75% |
| `k3-vase-vi` | 12 | 0.00% | 8.33% | 11.00% |
| `k3-washer-vi` | 4 | 75.00% | 100.00% | 100.00% |

Ngôn ngữ được giữ riêng trong provenance: input `vi`, retrieval `en` khi dịch;
`en` passthrough. Bộ dịch còn sai nghĩa: câu `đôn bọc vải...` sinh “The canvass
is empty of arms or a back.”; radiator thành “heat-creating platform...”. Không
sửa tay các output này, thêm dictionary theo query hoặc chạy thử model khác
sau khi nhìn kết quả. Chất lượng dịch và recall còn cách xa baseline Anh.

## Vận hành và tài nguyên đã đo

- 36 service calls = baseline12 + enabled_first12 + enabled_cached12; 37 CLIP
  query encodes gồm một fixed probe; 6 translator generations; 0 failed query,
  0 asset encode, 0 index rebuild. Một lượt validation thành công, không retry query.
- CPU 2 Torch threads / interop2, seed0; một model worker và một supervisor.
  Wall supervisor **17,19 giây** (không bao trọn mọi preflight/I/O trước worker).
  Cache đã được checksum, không gọi model load này là cold-cache benchmark.
- CLIP load + fixed probe **1,384 giây**; translator load **1,209 giây**.
- Việt baseline p50/p95 **84,0/102,1 ms**; bật dịch lần đầu **224,8/313,0 ms**;
  cache-hit **63,5/172,8 ms**. Lần VI đầu **225,4 ms**, 5 lần VI còn lại chưa
  cache p50/p95 **224,8/313,0 ms**. Nearest-rank, n=6 hoặc n=5, p95 thường là max.
- Peak RSS worker **tự báo 1.028.931.584 bytes (~0,96 GiB)**, dưới cap 3 GiB;
  preflight nhận 2.190.589.952 bytes RAM trống, trên gate 2 GiB.
  Supervisor lại báo **4.333.568 bytes (~4 MiB)**, không phù hợp. Loại số này
  khỏi kết luận bộ nhớ; **chưa xác minh được cưỡng chế RSS realtime của supervisor**.
  Raw receipts giữ nguyên; không chạy lại model chỉ để sửa số liệu này.
- Native audit trước/sau private copy vẫn 1.000 assets/points; fingerprint RAM
  private copy đổi sau local cosine normalization. Không khẳng định private RAM
  bitwise bất biến. Worker và supervisor đều báo reference bytes giữ nguyên.

## Lệnh và kiểm chứng

Operator chạy từ repo root:

```bash
backend/.venv/Scripts/python.exe -B scripts/validate_issue240.py run --protocol-sha 2006bed625530e48d66cb8e48fe26455ca3d19f6254df56d0b6a9db69a305a42 --output data/processed/issue240/validation-light-01 --acknowledge-model-run
```

Đây là lệnh lịch sử đã chạy, output hiện tồn tại; không chạy lại vào cùng thư mục.
122 fixture tests đạt / 53,23 giây ở bản đầu; sau sửa runner, **15 tests runner
đạt / 0,72 giây**. Hai lượt có phần trùng, không cộng thành tổng suite mới.
Regression ảnh trong fixture C5 giữ bằng chứng cũ; không có model ảnh/HTTP/UI mới.

Audit offline dùng standard library: 36 samples/full rankings, 12.000 qrels,
12 query, metrics/mẫu số/percentiles/accounting, 14 source hashes và input pins
đều đạt. Audit không gọi Git/model. Các raw files ở
`data/processed/issue240/validation-light-01/` (ignored). Hash report:
`2f3360b61898172ae561cbdcbb90588b1c32a46742ee319adc6c81ff7428e76c`.
[JSON evidence](../evidence/issue240-validation-v2.json) ghi hashes của cả 6 raw artifacts.

## Bàn giao và giới hạn

Interface/config/rollback và từng owner nằm trong [runbook](../guides/issue240-vi-query-retrieval.md).
Quỳnh Anh review/tích hợp API và provenance; Duy nối ngôn ngữ đầu vào theo contract
đã chốt; Khuê nhận source/hash/config để đánh giá độc lập theo phạm vi thống nhất.
Module này chưa tự bật qua HTTP, thay shared schema hoặc lưu event mới. Không
dùng validation này để tích mục HTTP/UI/CI hoặc test độc lập đã đạt. Chưa có
quality trên ý định mới, dữ liệu ngoài miền, mixed/no-accent queries hoặc SLA.
OOD, rate limit/503 và CI thuộc phạm vi khác, không triển khai trong #240.
