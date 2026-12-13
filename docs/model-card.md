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
runner so sánh cùng điều kiện. Chưa có kết quả benchmark C2 để đề xuất đổi
model web. Không huấn luyện/fine-tune hoặc tự kích hoạt SigLIP 2 trên HTTP.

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

**Trạng thái C2: chưa đo model thật.** Chưa công bố Recall@5/10, nDCG@10,
p50/p95 hoặc tài nguyên đo được của C2. Unit/fixture tests và preflight
không thay thế kết quả chất lượng. Bảng so sánh và lệnh tái lập lượt đo thật
sẽ được bổ sung từ report/raw outputs có source/config/input hashes.

Xem [runbook C2](guides/issue196-model-comparison.md). Các raw outputs C2 ở
`data/processed/issue196/`, tách khỏi frozen artifacts và reports lịch sử.

## Giới hạn và cách sử dụng

Candidate nhỏ và chỉ thuộc một miền; benchmark text là tiếng Anh. Không suy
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
