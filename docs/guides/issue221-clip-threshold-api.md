# A4 #221 — CLIP query threshold và bàn giao D3

## Phạm vi và cấu hình

Tái sử dụng quyết định [C4 #209](issue209-threshold-handoff.md), không chọn lại
ngưỡng hoặc chạy lại benchmark. `APP_TEXT_THRESHOLD_ENABLED=false` mặc định.
Khi bật, chỉ xét text CLIP tiếng Anh được caller khai báo, filters rỗng và
identity **đúng toàn bộ** cấu hình candidate200 C4.

Ngưỡng dùng cosine top-1 full precision: `<0.26` từ chối toàn query,
`>=0.26` giữ **toàn bộ ranking**, kể cả hit thấp hơn ngưỡng. Quyết định dùng top-1
trước phân trang, không dùng score đầu trang hoặc score đã round.
RRF, image search và mock không áp policy này, giữ DTO hiện có.

Policy backend đóng gói tại `backend/app/core/clip_threshold_policy.json`, là
subset của `evaluation/results/issue209-c4-v1/decision.json`, version
`issue209-c4-threshold-validation-v1`. Có test đối chiếu subset với nguồn C4.
Đóng gói subset giúp image Docker chỉ chứa backend vẫn đọc được policy.
Không nhận override threshold/identity từ HTTP, không sửa frozen artifacts.

## Request và khai báo ngôn ngữ

Endpoint CLIP service vẫn `POST /api/v1/search/text`:

```json
{"query":"wooden chair","query_language":"en","filters":{},"page":1,"limit":12}
```

- `query_language`: `en`, `vi`, `und`; mặc định `und` khi thiếu.
- Đây là **khai báo của caller**, không phải nhận diện ngôn ngữ tự động.
  Không suy English từ ASCII, ngôn ngữ giao diện hay model score. Caller phải
  chọn/biết ngôn ngữ; chưa biết thì dùng `und`. Không có dịch vụ dịch/LLM mới.
- Backend không thể chứng minh câu thực sự English nếu caller khai báo sai.
  Giới hạn này phải giữ khi trình bày tính năng.
- Query trim 1–500 ký tự; page integer>=1; limit1–50 mặc định12 và filters giữ
  contract cũ. `query_language` khác enum hoặc tham số lạ trả 400.
- RRF vẫn dùng request riêng A3, không thêm `query_language` cho route RRF.

## Response và cách hiển thị D3

CLIP service bổ sung trường **bắt buộc** `threshold_decision`, kể cả khi flag
tắt. Các trường search/versions cũ giữ nguyên. OpenAPI CLIP/image/feedback
profiles đã export lại; DTO image và RRF không có trường threshold.

| state | Ý nghĩa | results / pagination |
|---|---|---|
| `accepted` | Query đủ scope, top1>=0.26 | Giữ ranking/total trước phân trang; rank bắt đầu1 mỗi trang. |
| `rejected_by_threshold` | Query đủ scope, top1<0.26 | `results=[]`, total0, pages0, has_next=false trên mọi page. |
| `empty_before_threshold` | Đủ scope nhưng retrieval hợp lệ không có candidates | Rỗng/total0; không gọi đây là threshold rejection. |
| `not_applied` | Tắt flag hoặc ngoài phạm vi | Giữ ranking và pagination gốc, kể cả có thể rỗng. |

Ví dụ decision (các trường nullable luôn có key):

```json
{
  "state":"rejected_by_threshold",
  "reason":"below_threshold",
  "query_language":"en",
  "policy_version":"issue209-c4-threshold-validation-v1",
  "signal_version":"query-top1-full-precision-ge-v1",
  "threshold":0.26,
  "top1_score":0.2588403967659146
}
```

Reasons:

- `accepted`: `at_or_above_threshold`.
- `rejected_by_threshold`: `below_threshold`.
- `empty_before_threshold`: `no_candidates`, top1_score=null.
- `not_applied`: `disabled`, `language_not_declared`, `language_outside_scope`,
  `filters_outside_scope`, `identity_unverified`, `identity_outside_scope`.
  Bốn trường policy_version/signal_version/threshold/top1_score đều null:
  không gán policy hoặc signal active cho request chưa áp threshold.

Kiểm scope theo thứ tự: flag → language → effective filters → identity.
Filters có giá trị null được loại khỏi effective filters như contract hiện có.
Identity kiểm score_type, snapshot/source hash, model/revision, index/config,
collection/vector, manifest ref/hash, candidate window, audit policy và versions
thực tế của result. Adapter CLIP cũ không có identity đủ sẽ `identity_unverified`,
không suy scope từ bốn version strings.

**Bàn giao @nvndy27 (D3):** thêm type/parse cho decision và khai báo ngôn ngữ;
hiển thị từng state riêng, không tự suy rejection từ score/result rỗng.
Có thể dùng câu “Chưa có kết quả đạt ngưỡng theo cấu hình hiện tại” cho rejected;
không khẳng định “chắc chắn không có asset phù hợp”. `not_applied` vẫn hiển thị
ranking bình thường. UI hiện có chưa triển khai D3; flag mặc định vẫn tắt.

OpenAPI: [text CLIP](../openapi-text-search.json), [text/image](../openapi-image-search.json),
[feedback DB](../openapi-feedback.json). Raw examples accepted/rejected nằm trong
[smoke report](../evidence/issue221-http-smoke-20261218.json).

## Errors và search events

- Giữ error envelope: 400 validation, 503 dependency/index unavailable,
  500 lỗi nội bộ/DB. Không trả decision thành công cho lỗi.
- Service không ready/mismatch audit vẫn 503; khác với một service hoạt động
  hợp lệ nhưng ngoài **phạm vi threshold** → `not_applied`.
- Không fallback mock/nguồn khác, không sửa config/index cho khớp policy.
- Vẫn kiểm metadata PostgreSQL của mọi candidate trước khi trả thành công,
  kể cả khi ranking sau threshold bị từ chối. ID thiếu/filter lệch vẫn 503.
- Mỗi HTTP200 có event mới (accepted/rejected/empty/not_applied, đổi trang/retry),
  commit trước khi trả UUID; không có idempotency/replay search.
- `result_asset_ids` là IDs trang **được trả**, rỗng nếu rejected. Feedback không
  nhận asset không nằm trong event results. Không ghi top1 vượt trang thành
  asset được trả; signal chỉ lưu trong provenance.
- Tái sử dụng migration0005, không thêm schema mới:
  `retrieval_provenance.schema_version="clip-threshold-event-v1"`,
  `threshold_decision`, `retrieval_identity`, `candidate_count_before_threshold`,
  `page`, `limit`, `total`. Versions thực tế giữ ở các cột cũ.
  Candidate count trước threshold phục vụ audit; public total là cửa sổ sau
  quyết định. DB lỗi rollback và dependency đóng session theo luồng hiện có.

## Chạy local và kiểm chứng

Nhận pins/cache theo [A3 runbook](issue215-text-rrf-api.md), dùng
`scripts/prepare_rrf_api_inputs.py` để tạo thư mục mới nếu chưa có.
Không tải lại artifact đã đủ, không mở reference Qdrant trực tiếp.
CLIP source reuse implementation của Chi hỗ trợ preview manifest C4,
audit trước/sau và trả provenance theo từng request dưới adapter lock.
Manifest text cũ tiếp tục chạy; nếu không có verified identity thì không áp ngưỡng.

Cấu hình local ví dụ, thay paths bằng đường dẫn tuyệt đối:

```dotenv
APP_TEXT_SEARCH_SOURCE=service
APP_TEXT_SEARCH_MODE=clip
APP_TEXT_THRESHOLD_ENABLED=true
APP_TEXT_INDEX_MANIFEST=C:/path/to/runtime/pins/data/processed/issue89/clip-preflight-76d5d2c095b6/index-manifest.json
APP_TEXT_INDEX_ROOT=C:/path/to/runtime/pins/data/processed/issue89/inputs-1d75f15977be
APP_TEXT_QDRANT_LOCAL_PATH=C:/path/to/private-clip-qdrant
```

Storage phải là bản sao đầy đủ của pinned CLIP storage, khác thư mục
`manifest.parent/qdrant`. Runtime từ chối mở trực tiếp reference đó.
Đặt `HF_HOME` nếu dùng cache riêng, `HF_HUB_OFFLINE=1`,
`TRANSFORMERS_OFFLINE=1` trong process. Model chỉ nạp local đúng revision.
Migration DB chạy `python -m alembic upgrade head` trước backend;
Uvicorn từ backend/: `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.
Mỗi private storage dùng một process. Dừng adapter chờ request đang giữ lock.
Flag false vô hiệu hóa decision, giữ ranking; startup vẫn cần cấu hình/index/cache
hợp lệ để search chạy. Không tự bật flag trên stack dùng chung hoặc bản demo v1.

Kiểm fixtures + PostgreSQL (từ backend/, TEST_DATABASE_URL phải test_* riêng):

```powershell
python -m pytest tests/unit/test_clip_threshold.py tests/integration/test_clip_threshold_stack.py -q
```

Smoke riêng, từ repo root bằng Python backend, với TEST_DATABASE_URL riêng:

```powershell
backend/.venv/Scripts/python.exe scripts/verify_clip_threshold_api.py --pins-root data/processed/issue215-runtime/pins --work-root data/processed/issue221-smoke-new --output data/processed/issue221-smoke-new/report.json
```

Runner tạo private copy và schema test riêng, seed từ pinned200, chạy ít query
viết tay để kiểm HTTP/decision/persistence/rollback/503, đóng server/clients và
xóa schema do runner tạo. Không chạy benchmark C4/held-out, không chọn lại ngưỡng,
không dùng smoke suy quality hoặc SLA. Giá trị biên và eligible-empty kiểm bằng
fixtures; không phá live index để tạo rỗng. [Bằng chứng A4](../evidence/issue221-clip-threshold-api.md).

**Bàn giao @doanminhkhue25:** tests/runbook/raw report đủ để review API/DB và
contract. Không cần chạy lại benchmark hoặc xác nhận lại artifact chỉ để chốt A4.
Đầu vào C4 của @LLC536 được giữ nguyên. Chưa nhận CI/review/merge từ local tests;
D3 hoàn tất không phải điều kiện nghiệm thu phần A4 này.

## Giới hạn C4 cần giữ

CLIP0.26 chọn từ validation16 ID/16 OOD, chưa có independent test; vẫn chấp nhận
3/4 snapshot_missing và4/4 ambiguous. Không suy sang tiếng Việt, filters khác,
image, RRF hoặc snapshot1000. Không coi source category là ground truth.
