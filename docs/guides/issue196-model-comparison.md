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

## Runner/protocol C2

Protocol ở `evaluation/configs/issue196-model-comparison-v1.json`, SHA-256
`e6cd0750d93492aad63c210998769c0aaaf799cacfb7872ff42c4526eb8d3c54`.
Runner không gọi Git. Source SHA được người chạy cung cấp sau khi kiểm checkout;
runtime ghi riêng hashes của source thực sự đọc, không coi nhãn SHA là tự xác minh
checkout/approval. Xem [Model Card](../model-card.md) cho phạm vi và giới hạn.

Preflight từ repo root trong Git Bash, không nạp model hoặc mở Qdrant:

```bash
backend/.venv/Scripts/python.exe -B scripts/run_issue196_model_comparison.py preflight
```

Preflight kiểm raw hashes của protocol/frozen config, manifests, queries/qrels,
200 previews, query images, local index manifests và sự có mặt của cache files;
kiểm split/group/qrels coverage và dependency versions. Không gọi API sản phẩm,
PostgreSQL hoặc Docker. Exit 0 khi inputs/cache sẵn sàng, exit 2 khi blocked.
Trường `models_loaded=false` không chứng minh weights/index đã được nạp/audit.

Kiểm C2 runner, metrics/timing helpers và worker orchestration bằng fixtures:

```bash
PYTHONDONTWRITEBYTECODE=1 backend/.venv/Scripts/python.exe -B -m pytest -c backend/pytest.ini -p no:cacheprovider evaluation/tests/test_model_comparison.py evaluation/tests/test_performance.py evaluation/tests/test_keyword_baseline_metrics.py evaluation/tests/test_ranking_metrics.py backend/tests/unit/test_issue196_worker.py
```

Ca worker dùng encoder fixture, ảnh JPEG fixture và index test 200 vector;
không nạp weights/model thật, không dùng index tham chiếu của Chi. Các ca kiểm
parent/timeout/partial cũng dùng worker giả, không phải benchmark model.

### Thứ tự chạy thật sau khi chốt phạm vi

1. Chuẩn bị đủ ảnh/query hashes và cache đúng revision; chạy preflight đạt.
2. Dùng subcommand `run --split validation`. Cần source SHA đầy đủ 40 ký tự,
   `--protocol-sha` đúng hash trên, `--acknowledge-model-run` và output mới.
3. Dùng `select --report` trỏ report validation, `--output` là decision JSON mới.
   Helper kiểm worker hashes và tính lại quality từ raw samples/qrels trước
   khi áp dụng quy tắc chọn đã ghi trong protocol.
4. Dùng `run --split test` với cùng protocol/executable hashes, thêm
   `--validation-decision` trỏ decision đã lưu. Không dùng test để chọn lại model.

Các cờ acknowledge chỉ ghi nhận ý định CLI; không xác thực review/approval
GitHub. Lượt model thật chỉ bắt đầu sau khi chủ Issue chốt phạm vi/tài nguyên.
Lệnh có source SHA/output thực tế được ghi trong bàn giao của từng lượt.

Runner pin CPU FP32, 4 threads/4 interop threads, seed 0, không retry. Mỗi model
chạy ở một process riêng, tuần tự CLIP rồi SigLIP 2. Mỗi loại query có một
`first_call`, 5 warm-up calls và 3 repetitions/query với thứ tự shuffle có seed.
First call không phải cold-process/cold-cache độc lập; model đã nạp trước đó,
và loại query ảnh chạy sau phần text trong cùng model worker. First text của
SigLIP 2 bao gồm nạp tokenizer lazy; warm samples không bao gồm chi phí đó.

Validation có 240 service calls cho cả hai model (2 x (2 first + 10 warm-up +
36 x 3 đo)); test có 348 calls (2 x (2 first + 10 warm-up + 54 x 3 đo)).
Timeout mỗi model worker là 1.800 giây. Đây là giới hạn thực thi, không phải SLA.
Nếu có lỗi/thiếu samples/ranking top10 không ổn định, report không được ghi
complete hoặc dùng làm quyết định validation đầy đủ.

### Timer, quality và bảo toàn artifacts

Warm latency chỉ bao gồm product service call: encode query, kiểm versions/
payload, count/query Qdrant local, sort/dedup. Ảnh bytes được đọc trước timer;
decode trong service được tính. Model load, cache hashing, copy/open/audit
index, kiểm response ngoài service, metrics và serialize được ghi/tách riêng.
Tài nguyên là CPU process seconds và OS peak working set/RSS của worker,
bao gồm interpreter/imports/model/index; không phải VRAM hoặc memory riêng model.

Quality dùng repetition đầu mỗi query, Recall@5/10 và binary nDCG@10; các lượt
lặp dùng đo latency/kiểm ổn định, không nhân sample size chất lượng lên ba lần.
Recall loại no-positive khỏi mẫu số; nDCG tính 0 và giữ trong mẫu số. Không báo
Hit@K same-ID cho 20 image similarity queries. Không gộp text/ảnh thành một
sample denominator; điểm chọn validation là trung bình hai nDCG theo protocol.

Output mới phải nằm dưới `data/processed/issue196/`; file/output đã có bị từ chối.
Runner copy hai reference stores vào `index-copies/` trong output, chỉ mở copies,
audit IDs/payload/vector fingerprint trước query và audit lại sau query. Qdrant
local có thể thay số vector do normalize khi query; không yêu cầu fingerprint
copy sau query bằng trước, nhưng kiểm hash bytes source stores trước/sau.
Không rebuild/upsert/delete reference stores, không tạo hoặc dọn Docker resources.
Các copies/raw/logs được giữ lại, không tự dọn.

Artifacts gồm `preflight.json`, `protocol.json`, hai `*-worker.json`/logs,
`storage-source-hashes-before.json` và `report.json`; decision có hash report
validation và source hashes. Error/timeout giữ report partial và logs có sẵn.
Exit run: 0 complete, 1 partial, 2 blocked trước khi bắt đầu hoặc input lỗi.
Source SHA trong report là đầu vào do người chạy cung cấp; executable hashes
và protected-file checks là bằng chứng byte-level riêng.

### Readiness local khi chuẩn bị runner

Preflight ngày 13/12/2026 xác minh 200 candidate previews, queries/qrels/split,
local index manifests và dependencies; exit 2, `models_loaded=false` vì:

- Thiếu 20 query image files theo `image_queries_v1.csv`. Chỉ khôi phục đúng
  nguồn/checksum trong `image_query_sources_v1.csv`, không thay bằng ảnh index.
- Thiếu ba files `tokenizer.json`, `tokenizer_config.json`,
  `special_tokens_map.json` của SigLIP 2 tại revision đã pin. Metadata upstream
  ghi tổng 34.410.839 byte cho ba files; weights 1,5 GB đã có local, không cần
  tải lại weights để bổ sung tokenizer fast.

Đây chưa phải lỗi retrieval hoặc kết quả so sánh chất lượng. Cần khôi phục
inputs/cache, chốt lượt chạy rồi đo; không đánh dấu C2 hoàn tất từ fixture tests.

Kiểm chứng khối runner/protocol ngày 13/12/2026: lệnh fixture ở mục này đạt
**56 passed in 17.88s**, exit 0. Bao gồm kiểm raw validation/qrels, decision
và test gate, kết quả partial/timeout, cùng ca worker qua hai product services
với encoder fixture và index test 200 vector. Không nạp weights hoặc đo model
thật. Đây là kết quả local, chưa phải CI/review/approval.

## Kết quả lượt C2 đã được giao - 13/12/2026

Mốc thiếu inputs ở phần chuẩn bị phía trên là lịch sử. Sau khi chủ Issue đồng ý
khôi phục inputs và chạy đúng protocol, 20/20 ảnh và 3/3 tokenizer files đã qua
kiểm chứng; preflight READY. Không tải lại weights; giữ receipt lỗi tải một ảnh
và receipt khôi phục thành công, không sửa raw lịch sử.

Source đo: `567aa6ec2d6290a2fa7d67153660bd2d54a4d0f1`, user xác nhận working tree sạch trước khi chạy.
Validation hoàn tất tại `data/processed/issue196/validation-20261213t1443`; decision chọn SigLIP 2 lưu tại
`data/processed/issue196/decision-20261213t1446.json` trước test; test hoàn tất tại `data/processed/issue196/test-20261213t1448`.
Hai reports complete, `protected_files_unchanged=true`; 588 calls/0 lỗi,
35 source files và 235 inputs giữ đúng hashes, source stores giữ byte hashes.
Helper audit độc lập về số học trong gói evidence tính lại raw @5/@10,
nearest-rank latency, accounting và decision; không chạy lại model hoặc Git.

[Báo cáo và lệnh tái lập](../evaluation/issue196-clip-siglip2-comparison.md),
[audit JSON](../evidence/issue196-c2-audit.json) và [Model Card](../model-card.md)
ghi đủ validation/test, latency và tài nguyên. Đề xuất SigLIP 2 chỉ trong phạm
vi quality C2; HTTP vẫn CLIP, không thay frozen E5/RRF hoặc phát hành mới.
Còn CI/review/PR/tích hợp riêng; không dùng local benchmark thay approval.
