# C2 - so sánh CLIP và SigLIP 2 (#196)

## Phạm vi

So sánh `openai/clip-vit-base-patch32` và
`google/siglip2-base-patch16-224` trên snapshot
`home-interior-clear-200-v3`, cùng ảnh, nhãn, split và service retrieval.
Không đổi model HTTP, bật E5/RRF hoặc sửa cấu hình W6 đã đóng băng.

Phần adapter SigLIP 2 bổ sung `encode_text` để dùng với `TextSearchService`;
`encode_images` giữ nguyên processor và preprocessing version của index ảnh.
Tokenizer được nạp khi có text query đầu tiên, dùng lại trong cùng encoder.
Image-only callers không cần thêm tokenizer vào cache.

## Model và preprocessing

| Thuộc tính | CLIP | SigLIP 2 FixRes |
|---|---|---|
| Revision | `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268` | `75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2` |
| Vector ảnh/text | 512D | 768D |
| Text | trim, tokenizer CLIP, truncate theo checkpoint (77) | trim, lowercase, tokenizer fast của checkpoint, padding max length, truncate theo checkpoint (64) |
| Prompt thêm vào query | Không | Không |
| Vector output | FP32, L2 | FP32, L2 |
| Ranking | Cosine, exact, asset duy nhất | Cosine, exact, asset duy nhất |

SigLIP 2 dùng `text_preprocessing_version` riêng:
`siglip2-gemma-fast-lower-pad64-truncate-fp32-l2-v1`.
Không dùng sigmoid logits hoặc so trực tiếp cosine giữa hai không gian model.
Không thêm prompt phân loại `This is a photo of ...` vào truy vấn retrieval.

Nguồn preprocessing: [model card SigLIP 2](https://huggingface.co/google/siglip2-base-patch16-224)
và [Transformers 4.57.1, SigLIP2 notes](https://huggingface.co/docs/transformers/v4.57.1/model_doc/siglip2#notes).
Tài liệu nêu lowercase, padding max length và 64 tokens; revisions của
model/tokenizer được pin trong adapter. Đây là lựa chọn protocol trước khi đo,
không phải kết luận dựa trên test.

## Cache và kiểm thử adapter

`SigLIP2Encoder(local_files_only=True, cache_dir=...)` truyền cùng cache và
offline policy cho image processor, model và tokenizer. Không fallback online
khi thiếu file. `cache_dir=None` giữ cách tìm cache mặc định như trước.

Trên máy Chi, CLIP hiện có trong Hugging Face cache mặc định; SigLIP 2 có
weights/config/image processor trong `data/models/huggingface`. Lúc rà soát C2,
snapshot SigLIP 2 này chưa có tokenizer files. Cần xác minh/bổ sung đúng revision
trước lượt chạy text thật; không coi image preflight cũ là text readiness.
Không commit weights hoặc cache vào Git.

Từ repo root trong Git Bash, kiểm thử adapter bằng model/tokenizer giả:

```bash
PYTHONDONTWRITEBYTECODE=1 backend/.venv/Scripts/python.exe -B -m pytest -c backend/pytest.ini -p no:cacheprovider backend/tests/unit/test_siglip2_encoder.py backend/tests/unit/test_siglip2_text_encoder.py backend/tests/unit/test_clip_encoder.py backend/tests/unit/test_clip_text_encoder.py
```

Lệnh trên không nạp model thật hoặc kết nối Qdrant server/PostgreSQL. Tests kiểm
pin/offline/cache policy, nạp tokenizer một lần, lowercase/trim/padding,
truncation, chuẩn hóa vector, input/output không hợp lệ và giữ luồng ảnh.
Kết quả unit tests không thay thế benchmark chất lượng hoặc latency.

Kiểm chứng local ngày 13/12/2026: lệnh trên đạt **77 passed in 49.67s**,
exit code 0, có thêm hai ca dùng `TextSearchService` với Qdrant trong RAM:
trả kết quả/versions đúng và mapping thiếu tokenizer thành
`encoder_unavailable`. Không nạp weights, kết nối PostgreSQL/Qdrant server,
hoặc chạy benchmark thật. Đây chưa phải kết quả CI/review.

SHA-256 của frozen config W6 sau thay đổi vẫn là
`1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5`;
queries/qrels text và ảnh vẫn khớp hashes đã khóa. Không sửa các artifacts này.

## Dữ liệu và phần đánh giá tiếp theo

Manifests hiện có quy định 70 text tiếng Anh (28 validation / 42 test),
20 image similarity (8 validation / 12 test), không có same-ID queries.
Tổng cộng 36 validation / 54 test; không báo Hit@K same-ID cho tập ảnh này.
Giữ nguyên các queries/qrels/split đã khóa.

`docs/evidence/issue89-image-index-preflight-comparison.json` có
`benchmark=false`: chỉ chứng minh preflight index hai model trên 200 asset,
không phải bảng so sánh chất lượng C2. Evidence W6/W7 về CLIP/E5/RRF không
được đổi tên thành kết quả so CLIP/SigLIP 2.

Cần chốt protocol runner, phạm vi latency/tài nguyên, nguồn/index copies và
quyết định validation trước lượt test. Lưu outputs C2 riêng; không mở index
tham chiếu để query trực tiếp vì Qdrant local có thể chuẩn hóa vector khi đọc.
Chỉ dùng bản sao làm việc và kiểm fingerprints nguồn trước/sau.

Model Card và báo cáo so sánh phải phân biệt implementation/unit tests,
preflight, benchmark thật, CI và review; ghi thiếu dữ liệu nếu chưa đo.
