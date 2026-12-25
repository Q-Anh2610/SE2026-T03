# Xử lý query tiếng Việt ở tầng retrieval — #240

Trạng thái: triển khai local; operator chạy **122 tests đạt trong 53,23 giây**.
Dependencies bổ sung đã cài, 8 file translator cache khớp hashes. Preflight
đã kiểm 12 query và pins; còn chặn RAM (trống 1,08 GiB, yêu cầu tối thiểu 2 GiB).
Chưa chạy model/quality/latency, chưa có PR và chưa tuyên bố cải thiện.
[Bằng chứng kiểm tra local](../evidence/issue240-local-checks.json).
Chi phụ trách module embedding/retrieval và validation của lựa chọn này.
Quỳnh Anh tích hợp API/provenance; Duy tích hợp UI/ngôn ngữ; Khuê đánh giá
độc lập sau bàn giao. Không bật OOD hoặc thay công việc của các owner.

## Lựa chọn và protocol trước khi chạy

Ưu tiên dịch query để tái sử dụng CLIP C5. C2 #196 chỉ là so sánh model
trên candidate200, chưa chứng minh SigLIP 2 tốt cho tiếng Việt/candidate1000.
Cache mặc định đã có CLIP/E5, chưa có translator. Người thực hiện đã cho phép
tải translator khoảng 292 MB và cài dependencies bổ sung trong phiên #240.
Giữ baseline làm mặc định cho đến khi có bằng chứng; chưa tuyên bố cải thiện.

[Protocol](../configs/issue240-validation-v1.json) ghi trước model run:
6 nhóm validation K3 (6 Việt + 6 Anh), không dùng test đã công bố; một lượt
validation thành công, không tune/retry query; greedy, input 128 tokens không
truncate, output tối đa 96 tokens. Một model worker CPU 2 threads/interop 2,
một supervisor nhẹ, seed 0; tối đa 600 giây, peak worker RSS 3 GiB, RAM trống
tối thiểu 2 GiB, disk trống tối thiểu 1 GiB. Không encode asset/rebuild.
Supervisor Windows dừng worker khi vượt ngân sách thời gian/RSS.

Đầu vào do [Khuê bàn giao](https://github.com/Q-Anh2610/SE2026-T03/issues/240#issuecomment-8054946315),
ZIP SHA-256 `5cf86b6d5ffbe64316563db98700bd279a17713cbee819135d66f10e1189db24`.
Trong ZIP chỉ có `queries.csv`, `qrels.csv`, `receipt.json`: 12 query,
12.000 dòng qrels trên 1.000 asset. Hash mỗi file và liên kết qrels cuối K3
được khóa trong protocol. Đặt ba file nguyên byte tại
`data/processed/issue240/inputs-k3-validation/` (ignored), không sửa artifacts cũ.
Receipt là bằng chứng liên kết do Khuê cung cấp, không là phép tái-adjudicate
nhãn độc lập của Chi. Không cần tải bộ test K3.

## Pins và preprocessing

- Dịch: `Helsinki-NLP/opus-mt-vi-en@c8d2853e77f5fae31124d993e0b35176b1c8914e`,
  [model card Apache-2.0](https://huggingface.co/Helsinki-NLP/opus-mt-vi-en/blob/c8d2853e77f5fae31124d993e0b35176b1c8914e/README.md).
  Native Marian tokenizer + SentencePiece, Moses punctuation normalization,
  CPU FP32/eval/inference mode, sampling tắt, beam 1. Model/tokenizer/config
  SHA-256 được kiểm trong `app.embedding.vi_translator.FILES`; không remote code,
  loader offline, `weights_only=True`, không tự tải khi inference.
- Query `vi`: trim → kiểm 1–500 code points → NFC + gộp whitespace → dịch cả
  câu, kể cả câu trộn ngôn ngữ → NFC + gộp whitespace đầu ra → CLIP hiện có.
  Không bỏ dấu, không dictionary thay từ, không lookup câu Anh của K3.
- Query `en`: chỉ trim giống baseline. Thiếu ngôn ngữ: passthrough có provenance;
  không tự đoán. Ngôn ngữ khác/`auto` bị từ chối. Chất lượng câu không dấu,
  mixed language và tên riêng chưa được xác nhận từ bộ validation nhỏ này.
- Cache LRU RAM tối đa 128 kết quả thành công, riêng process/instance, key theo
  policy/config/model pins và query đã chuẩn hóa; không cache lỗi, không lưu
  query ra disk/log trong sản phẩm. Evidence validation lưu query/ranking riêng.
- Deadline dịch 10 giây gồm chờ lock, kiểm giữa các bước decode và sau generate.
  Đây là deadline hợp tác; kernel CPU đang chạy không bị preempt. Không bảo đảm
  toàn request HTTP hoàn tất trong 10 giây. Output rỗng/hỏng/quá dài, token vượt
  giới hạn, thiếu cache/dependency hoặc timeout là lỗi có kiểu, không fallback.

CLIP/index giữ nguyên [pins C5](issue218-index-handoff.md):
`openai/clip-vit-base-patch32@3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`,
512D/Cosine, `clip-slow-processor-rgb-l2-v1`,
`issue218-home-interior-1000-v1-clip-v1`, manifest SHA-256
`8f14d72383ca0d390664be93d5d2ef19c31cb74749ec9b6b63636c96e30120cd`.
Store, filters, dedup/ties, cửa sổ top200 và guards dùng nguyên baseline.
Không gọi translator để tạo vector; không trộn vector spaces.

## Interface bàn giao API

```python
from app.embedding.vi_translator import MarianVITranslator
from app.search.vi_query import QueryProcessingConfig, QueryProcessor, VITextSearchService

# Startup một lần, sau bootstrap/audit C5 hiện có; model cache phải sẵn có.
processor = QueryProcessor(QueryProcessingConfig(enabled=True), MarianVITranslator())
retrieval = VITextSearchService(c5_adapter.service, processor)

# Trong cùng shared lock text/image của adapter hiện có:
result = retrieval.search_text(original_query, filters, query_language="vi", candidate_limit=200)
candidates = result.candidates  # hits + versions; API chia trang/mapping DB như hiện có
provenance = result.query       # original_query/input_language/retrieval_query/retrieval_language/...
```

`enabled=False` không cần translator và trả candidates/versions baseline.
Khi bật, config version là baseline config + processor version (hash đầy đủ
policy/options/model/tokenizer/dependencies). Model/index/snapshot versions
vẫn là CLIP C5. Cần truyền cả `result.query` cùng candidates; wrapper không
tự biến đổi response/event DB hoặc tự kích hoạt qua biến môi trường API.

Quỳnh Anh cần review/chốt mapping provenance vào contract API/event hiện có,
giữ query echo và `query_language` theo đầu vào, phân trang từ candidates,
mapping lỗi `SearchUnavailableError` sang unavailable có kiểu, serialize qua
shared lock và xử lý lifecycle startup một lần. Không gọi lại baseline sau lỗi
dịch; không gán input Việt thành input Anh để áp policy C4. Nếu cần shared
schema, owner thực hiện và review riêng. Không lấy HTTP baseline chưa tích hợp
làm bằng chứng đường dịch đã phục vụ sản phẩm.

Duy gửi ngôn ngữ đầu vào theo contract API đã chốt, giữ query gốc khi hiển thị
và retry; không dịch ở UI. Bật/tắt/rollback ở tầng retrieval là cấu hình tường
minh phía caller; API flag/env và UI vẫn thuộc owner. Threshold C5 tiếp tục tắt.

## Lệnh để người thực hiện chạy

Từ repo root trong Git Bash, môi trường backend đã có requirements cơ sở.
Mỗi lệnh chạy riêng rồi kiểm output. Không có lệnh Git trong runner.

```bash
backend/.venv/Scripts/python.exe -m pip install -c backend/requirements.txt -r backend/requirements-vi.txt
```

```bash
backend/.venv/Scripts/python.exe -B -m pytest -c backend/pytest.ini backend/tests/unit/test_vi_query.py backend/tests/unit/test_issue240_validation.py backend/tests/unit/test_text_search_service.py backend/tests/unit/test_c5_search_runtime.py -q
```

```bash
backend/.venv/Scripts/python.exe -B scripts/validate_issue240.py download --acknowledge-download
```

```bash
backend/.venv/Scripts/python.exe -B scripts/validate_issue240.py preflight
```

Chỉ khi preflight READY, khóa SHA-256 protocol được in ra, ghi source SHA nếu
đã commit; operator mới chạy validation với `--protocol-sha` chính xác và output
mới dưới `data/processed/issue240/`. Lệnh run cụ thể được điền sau preflight;
không chạy placeholder. Script tự tạo private copy từ `recovery-01/clip/qdrant`,
không mở reference bằng Qdrant. Không dùng reference copy đang được process khác mở.

Runner gọi baseline 12 lần, wrapper 12 lần đầu + 12 lần cache; CLIP có một
fixed text probe riêng. 6 lần dịch thật, không dùng câu Anh ghép sẵn làm output.
Raw samples có full ranking/provenance/versions/timer và được flush từng query.
Input/source hashes, protocol copy, audits, metrics và supervisor receipt lưu
riêng. Không ghi đè output cũ, kể cả lượt lỗi; muốn chạy lại sau lỗi hạ tầng phải
ghi lý do và kiểm ngân sách, không sửa params theo kết quả.

Recall@5/10, binary nDCG@10 tái sử dụng metric của evaluation. Điều kiện đề xuất
opt-in review: Recall@10 và nDCG@10 Việt đều tăng so cùng lượt baseline, ranking
Anh và lần cache ổn định (score tolerance 1e-6), không lỗi/fallback, giữ reference
và ngân sách. Nếu không đạt, giữ baseline, report đúng kết quả. Không tự đổi
mặc định ngay cả khi điều kiện đạt.

Latency đo **service**, không HTTP/DB/UI: ghi riêng nạp CLIP, nạp translator,
lần VI đầu, 5 lần VI tiếp chưa cache và 6 cache-hit. p50/p95 nearest-rank với
mẫu nhỏ; p95 thường là max. Cache file/OS có thể đã ấm sau checksum; không gọi
đây là cold-cache benchmark/SLA. Chỉ 6 ý định validation lịch sử; không phải
bằng chứng tổng quát hay test độc lập. Khuê nhận config/hash/runner/provenance
đã khóa để đo theo phạm vi thống nhất sau bàn giao; #206 hiện chưa mở lại.

## Tiếp tục sau preflight thiếu RAM

Protocol hiện có SHA-256 `a2562c6f1d72e5f62e181363f5caa3f7cec3ff11db9ea7fb0318dce720c9e3ad`.
Hai output operator cung cấp đều còn 1.164.754.944 bytes RAM trống. Chưa có
lượt model run, nên không có kết quả chất lượng/latency để so hoặc chọn lại.
Giữ nguyên ngân sách; chỉ lặp preflight khi có thay đổi tài nguyên thực tế.
Chỉ chạy lệnh dưới đây sau preflight `ready=true`, output đích chưa tồn tại:

```bash
backend/.venv/Scripts/python.exe -B scripts/validate_issue240.py run --protocol-sha a2562c6f1d72e5f62e181363f5caa3f7cec3ff11db9ea7fb0318dce720c9e3ad --output data/processed/issue240/validation-01 --acknowledge-model-run
```

Nếu đã commit source, thêm `--source-sha` với SHA đầy đủ do operator cung cấp.
Nếu chưa commit, report ghi source local và hashes từng file thực thi; không
gán SHA nền thành SHA của code mới. Giữ cả supervisor receipt và report;
report không kèm supervisor thành công chưa được coi là lượt đo hoàn tất.
