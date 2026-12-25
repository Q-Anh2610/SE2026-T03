# Model Card - retrieval CLIP / SigLIP 2

Theo dõi C2 tại [#196](https://github.com/Q-Anh2610/SE2026-T03/issues/196).
Người phụ trách embedding/retrieval: Lê Thị Linh Chi (@LLC536).

## Mục đích và trạng thái

Tìm preview của 3D asset từ text hoặc ảnh, trên bộ nội thất/đồ gia dụng 200 asset
`home-interior-clear-200-v3`. Kết quả là asset được xếp hạng theo cosine;
score không phải xác suất phù hợp hoặc phần trăm chính xác.

HTTP/UI hiện phục vụ CLIP. Cấu hình evaluation W6 đã đóng băng dùng CLIP+E5/RRF
cho text và CLIP cho ảnh; đó là thí nghiệm khác với phép so CLIP/SigLIP 2 C2.
Adapter SigLIP 2 và preflight ảnh đã có từ trước; C2 bổ sung encode text và
runner so sánh cùng điều kiện. Kết quả C2 chọn SigLIP 2 trên validation, với
đánh đổi latency cao hơn; HTTP/UI vẫn phục vụ CLIP, chưa tích hợp đổi model. Không huấn luyện/fine-tune hoặc tự kích hoạt SigLIP 2 trên HTTP.

## Checkpoints và preprocessing

| Thuộc tính | CLIP baseline | SigLIP 2 FixRes |
|---|---|---|
| Checkpoint | `openai/clip-vit-base-patch32` | `google/siglip2-base-patch16-224` |
| Revision | `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268` | `75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2` |
| Vector ảnh/text | 512D | 768D |
| Ảnh | RGB; slow CLIP image processor đúng revision; resize/crop/normalization theo processor | RGB; slow SiglipImageProcessor đúng revision; FixRes 224 x 224; normalization theo processor |
| Text | Trim; tokenizer CLIP; truncate theo checkpoint, tối đa 77 tokens | Trim/lowercase; fast tokenizer của checkpoint; padding max length và truncate, tối đa 64 tokens |
| Prompt bổ sung | Không | Không |
| Vector / similarity | FP32, L2 / cosine | FP32, L2 / cosine |

Preprocessing ảnh cụ thể được lưu trong
[`issue89-clip-image-index-manifest.json`](evidence/issue89-clip-image-index-manifest.json)
và [`issue89-siglip2-image-index-manifest.json`](evidence/issue89-siglip2-image-index-manifest.json).
Text SigLIP 2 có version riêng
`siglip2-gemma-fast-lower-pad64-truncate-fp32-l2-v1`;
version ảnh giữ nguyên để đối chiếu index tương ứng.
Không trộn hoặc cộng vector/scores giữa các model.

## Dữ liệu đánh giá

- Candidate: cùng 200 ID, ảnh và metadata; một preview cho mỗi asset.
- Text: `home-interior-text-v2`, 70 queries tiếng Anh; 28 validation / 42 test.
- Ảnh: `home-interior-image-v1`, 20 queries similarity độc lập với ảnh index;
  8 validation / 12 test; không có same-ID queries.
- Query groups không đi qua hai split. Queries/qrels/split và checksums được
  giữ nguyên theo manifests đã khóa; dữ liệu ảnh local không thuộc Git.
- Qrels có grade 0/1/2; C2 dùng binary relevance >= 1, binary nDCG. Recall
  loại query không có positive khỏi mẫu số; nDCG tính 0 cho query đó và giữ
  trong mẫu số. Báo riêng số query thực đo và số query có positive.

Nguồn: [text manifest](../data/benchmark/manifest.yaml),
[image manifest](../data/benchmark/image_benchmark_v1.yaml),
[dataset card](dataset-card.md). Tập test đã được dùng ở W6/W7; C2 không gọi
đây là tập test mới chưa từng được quan sát. Không dùng test để tune hoặc
đổi lại protocol/quyết định từ validation.

## Protocol C2 và kết quả

[`issue196-model-comparison-v1.json`](../evaluation/configs/issue196-model-comparison-v1.json)
pin model, inputs, dependencies, cách đo và quy tắc chọn trước khi chạy:

- Dùng `TextSearchService`/`ImageSearchService` và exact cosine của sản phẩm,
  filters rỗng, cùng 200 candidates; top K là các asset duy nhất.
- Chạy CPU FP32, 4 torch threads/4 interop threads, một worker tại một thời
  điểm và một process riêng mỗi model; không retry query.
- Tách first call, 5 warm-up calls mỗi loại query và 3 lượt đo mỗi query.
  p50/p95 dùng nearest rank trên warm service calls; không gộp model load,
  copy/open/audit index, metrics hoặc serialize vào timer này. Ảnh được đọc
  vào RAM trước timer, nhưng decode và encode nằm trong timer.
- Ghi CPU process time, peak process working set/RSS, model-load time,
  parameter count, weights/cache hashes và môi trường thực tế. Peak memory
  gồm Python/imports/model/index, không phải riêng model hoặc VRAM.
- Chọn trên validation bằng trung bình có trọng số bằng nhau của text/image
  nDCG@10, sau đó Recall@10; nếu vẫn bằng nhau, ưu tiên CLIP để giữ baseline
  vận hành hiện có. Đây là quy tắc mô tả, không phải kiểm định
  ý nghĩa thống kê hoặc ngưỡng cải thiện đã được nghiệm thu.
- Test cần quyết định validation có hash; runner kiểm lại raw metrics,
  qrels, worker hashes và executable source hashes trước khi cho chạy.

**C2 đã đo validation/test trên source `567aa6ec2d6290a2fa7d67153660bd2d54a4d0f1`**, CPU FP32,
4 threads/4 interop, cùng 200 asset. Quyết định validation đã lưu trước test:
nDCG@10 trung bình text/ảnh CLIP **0,547660**, SigLIP 2 **0,715226**;
chọn SigLIP 2 theo quy tắc chất lượng đã chốt, không tự đổi HTTP.

Kết quả test (nDCG binary; latency warm service trên máy Chi):

| Split | Model | Query | N / N Recall | Recall@5 | Recall@10 | nDCG@10 | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|---|
| test | CLIP | text | 42 / 38 | 0.394618 | 0.581198 | 0.672967 | 76.137 | 84.808 |
| test | CLIP | image | 12 / 12 | 0.484568 | 0.593526 | 0.664639 | 416.144 | 509.562 |
| test | SigLIP 2 | text | 42 / 38 | 0.417369 | 0.622232 | 0.736038 | 348.805 | 364.048 |
| test | SigLIP 2 | image | 12 / 12 | 0.585751 | 0.675074 | 0.829010 | 869.482 | 921.169 |

N Recall text 38/42 do bốn queries không có positive; ảnh 12/12. nDCG giữ
mọi query trong mẫu số. Mỗi query có 3 warm latency samples, quality chỉ lấy
repetition đầu. Không báo Hit@K same-ID cho image similarity.

Toàn workflow có **588 service calls, 0 lỗi**, gồm 240 validation/348 test;
8 first calls, 40 warm-up, 540 measured warm. Bytes source index/frozen inputs
giữ nguyên. Audit lại raw quality/latency/decision và 235 local input files đạt;
đây chưa phải CI hoặc review độc lập.

Peak process working set/RSS: CLIP **1,003/0,985 GiB** validation/test;
SigLIP 2 **1,144/1,131 GiB**. Số parameters CLIP **151.277.313**, SigLIP 2
**375.187.970**; weights trên đĩa **605.247.071/1.500.800.904 bytes** tương ứng.
Model-load và first-call được tách trong raw; first text SigLIP 2 bao gồm
tokenizer lazy. Không dùng riêng model-load hoặc working set để suy tổng
memory/VRAM hay lợi thế khởi động.

Máy đo: Windows 11 10.0.26300, Python 3.13.7, Intel64 Family 6 Model 140,
8 logical CPUs, RAM tổng 7,74 GiB/available khoảng 2,07 GiB trước validation.
Các con số latency có giới hạn từ cache/nền tải và một phiên đo, không là SLA.
Xem [báo cáo C2](evaluation/issue196-clip-siglip2-comparison.md) cho toàn bộ
validation, tài nguyên, source/revisions/hashes, lệnh tái lập và giới hạn.

Xem [runbook C2](guides/issue196-model-comparison.md). Các raw outputs C2 ở
`data/processed/issue196/`, tách khỏi frozen artifacts và reports lịch sử.

## Giới hạn và cách sử dụng

Candidate nhỏ và chỉ thuộc một miền; benchmark C2/W6 text là tiếng Anh. Không suy
ra chất lượng tiếng Việt, toàn bộ Objaverse, viewer 3D/multi-view hoặc dữ
liệu ngoài miền. Không có phép đo same-ID, OOD threshold hoặc SLA HTTP.
Không suy các thuộc tính định dạng/license/face_count từ embedding ảnh.
Nhãn do người gán vẫn có giới hạn; kết luận phải nêu sample sizes và số lỗi.
Previews, metadata và nguồn giữ attribution/license của từng asset.

Khi thiếu input hoặc có lỗi, giữ report blocked/partial; không bỏ query lỗi
để công bố kết quả full split, chỉnh qrels hoặc thay ảnh cho khớp score.
Việc đổi model web hoặc cấu hình evaluation frozen cần quyết định riêng.

## Nguồn mô hình

- [CLIP checkpoint/model card](https://huggingface.co/openai/clip-vit-base-patch32)
  và [OpenAI CLIP](https://github.com/openai/CLIP).
- [SigLIP 2 checkpoint/model card](https://huggingface.co/google/siglip2-base-patch16-224).
- [Transformers 4.57.1 SigLIP2 notes](https://huggingface.co/docs/transformers/v4.57.1/model_doc/siglip2#notes)
  về lowercase, padding max length và 64 tokens.

## Query Việt→Anh opt-in — #240

`Helsinki-NLP/opus-mt-vi-en@c8d2853e77f5fae31124d993e0b35176b1c8914e`,
[model card Apache-2.0](https://huggingface.co/Helsinki-NLP/opus-mt-vi-en/blob/c8d2853e77f5fae31124d993e0b35176b1c8914e/README.md).
Native Marian + SentencePiece 0.2.1 / Sacremoses 0.1.1, CPU FP32/greedy/beam1,
input 128 tokens không truncate, output tối đa 96 tokens, NFC/whitespace;
8 model/tokenizer/config files được khóa SHA-256. Dịch cả câu chỉ khi caller
khai báo `vi`; giữ CLIP/index C5, không đổi vector spaces hoặc encode asset.

Trên 6 query Việt validation lịch sử: Recall@10 13,54%→38,89%, binary nDCG@10
10,17%→38,84%; 6 query Anh giữ full ranking. Dịch còn sai nghĩa, không chọn
model bằng test K3 và chưa đo held-out mới. Giữ mặc định, bàn giao opt-in để
owner review. [Report, pins, bản dịch và giới hạn bộ nhớ](evaluation/issue240-vi-query-validation.md)
· [ADR](adr/0002-vi-query-translation.md).
