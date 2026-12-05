# Kiến trúc hệ thống — bản đối chiếu W8

Ngày 03/12/2026, Issue [#172](https://github.com/Q-Anh2610/SE2026-T03/issues/172),
source develop `f0b9962e9288bb6762d96522fbfba8d9cb183d29`.
Tài liệu mô tả code đã tích hợp và liên kết bằng chứng; không xác nhận candidate
W8/main hoặc thay đổi stack. [SRS](../srs.md) định nghĩa yêu cầu/use cases,
[API v1](../contracts/api-v1.md) là đầu mối contract HTTP.

## 1. Thành phần và ranh giới

```mermaid
flowchart LR
    U["Người dùng / người vận hành"] --> UI["React + TypeScript"]
    UI -->|"HTTP JSON / multipart"| P["nginx / Vite dev proxy"]
    P --> API["FastAPI routers + validation"]
    API --> B["Services / persistence"]
    B --> DB[("PostgreSQL")]
    B --> R["CLIP retrieval adapters"]
    R --> E["Pinned encoder / model cache"]
    R --> Q[("Qdrant vectors + payload")]
    I["CLI ingestion / indexing"] --> F["Manifests / previews / reports"]
    I -->|"Metadata writer nếu bật persist"| DB
    I -->|"Index runner riêng"| E
    I -->|"Index output riêng"| Q
    API --> J["Reindex worker trong process"]
    J -->|"Job lifecycle"| DB
    J -->|"Child runner + verified output"| F
    V["Evaluation CLI / runners"] -->|"Cùng search implementation"| R
    V --> X["E5 metadata + RRF evaluation"]
    X --> Q
```

Sơ đồ là ranh giới logic, không khẳng định mọi process dùng cùng collection hoặc
storage. Runtime, evaluation và rebuild cần bindings/copies riêng; không mở hay
ghi reference index tùy ý. Không có broker/Redis/Celery hoặc vector trong PostgreSQL.

| Thành phần | Trách nhiệm và source |
|---|---|
| Frontend | [App](../../frontend/src/app/App.tsx) chọn text/image/admin; features xử lý loading/empty/error, filters/detail/feedback. Chỉ gọi HTTP, không kết nối DB/Qdrant |
| HTTP/router | [create_app](../../backend/app/main.py) chọn routers theo settings; [schemas](../../backend/app/schemas/) validate request/response; [errors](../../backend/app/core/errors.py) giữ envelope lỗi |
| Nghiệp vụ/persistence | [assets](../../backend/app/services/assets.py), [search orchestration](../../backend/app/services/text_search.py), [events](../../backend/app/services/search_events.py), [feedback](../../backend/app/services/feedback.py); session theo request |
| Retrieval | [Text bootstrap](../../backend/app/services/text_search_runtime.py), [image bootstrap](../../backend/app/services/image_search_runtime.py), [vector search](../../backend/app/search/vector_search.py), [filters](../../backend/app/search/filters.py) |
| Ingestion | [Module ingestion](../../backend/app/ingestion/) chuẩn hóa/download/checksum/upsert; batch writer không tự đồng bộ Qdrant |
| Jobs/reindex | [Job runner](../../backend/app/services/job_runner.py) ghi lịch sử CLI; [reindex contract](../contracts/reindex-w5.md) mô tả worker và giới hạn |
| Evaluation | [evaluation](../../evaluation/README.md), frozen config, quality/performance runners; không tự thay service HTTP hoặc dùng qrels để tune held-out |

## 2. Deployment và các mode

[Compose](../../docker-compose.yml) có PostgreSQL 17, Qdrant v1.15.1, migration
container, backend Uvicorn và frontend build/nginx. `migrate` chạy Alembic trước
backend; PostgreSQL và Qdrant cần healthy. Volumes DB/Qdrant giữ qua restart.
Backend không tự migrate khi import/startup. [Runbook Docker](../guides/docker-clean-setup-w7.md)
ghi lệnh dựng và kiểm chứng, không seed model/index thật chỉ từ `compose up`.

Host ports mặc định bind loopback: frontend 8080, backend 8000, PostgreSQL 5432,
Qdrant 6333, có thể đổi trong `.env`. [nginx](../../frontend/nginx.conf) proxy
`/api/`, `/healthz`, `/openapi.json` tới backend; `/ui-healthz` là UI liveness,
route còn lại SPA fallback. `client_max_body_size 12m` giới hạn toàn request
nginx, khác giới hạn **5 MiB file ảnh** của API. Proxy errors có thể không theo
envelope FastAPI. Client HTTP timeout 15 giây khác nginx read timeout 60 giây,
không phải cam kết latency.

| Cấu hình | Hành vi |
|---|---|
| Mặc định development/Compose | Assets đọc DB; text/image search mock, feedback RAM. Không có semantic index được tạo tự động |
| `APP_TEXT_SEARCH_SOURCE=service` | CLIP text retrieval + event PostgreSQL; cần manifest/root/cache và Qdrant đúng binding |
| `APP_IMAGE_SEARCH_SOURCE=service` | CLIP image retrieval + event PostgreSQL; có manifest/root riêng |
| `APP_FEEDBACK_SOURCE=database` | Kiểm event/result snapshot và commit PostgreSQL, không nhận event RAM như event thật |
| Mock bị tắt hoặc production | Chỉ router service được chọn mới có search/feedback thật; chọn mock không tự chuyển sang service, route mock có thể vắng/404 |
| Admin/reindex | Key admin cần cấu hình riêng; reindex mặc định tắt, cần cache/output profile được phép. Key không là tài khoản/role/SSO |

OpenAPI runtime phản ánh mode của process. Bốn file export trong Git là presets
đối chiếu: [default](../openapi.json), [text](../openapi-text-search.json),
[image](../openapi-image-search.json), [feedback DB](../openapi-feedback.json).
Export không chạy lifespan, model, DB hoặc seed. UI feedback kiểm runtime spec
để tránh gửi event thật sang route mock; không lấy file Git thay runtime spec.

## 3. Search request và transaction

```mermaid
sequenceDiagram
    actor User as Người tìm kiếm
    participant UI as React UI
    participant API as FastAPI
    participant R as CLIP adapter / Qdrant
    participant DB as PostgreSQL
    User->>UI: Gửi text hoặc ảnh và filters/page/limit
    UI->>API: POST search qua HTTP
    API->>API: Validate; ảnh decode và hash
    API->>R: Query embedding + filters; candidate_limit=200
    R-->>API: Hits duy nhất đã xếp hạng + versions thực
    API->>DB: Đọc metadata cùng IDs
    API->>API: Kiểm mapping/filters, chia trang, validate response
    API->>DB: INSERT search_events; COMMIT
    alt Commit thành công
        DB-->>API: Event UUID
        API-->>UI: 200; event/query UUID, results, versions, pagination
        UI-->>User: Kết quả / empty
    else Commit lỗi
        API->>DB: ROLLBACK
        API-->>UI: 500 INTERNAL_ERROR
    end
```

Validation/retrieval lỗi dừng trước persistence; diagram tập trung nhánh retrieval
thành công. Adapter unavailable hoặc candidate/metadata không khớp trả 503,
không bỏ candidate âm thầm hay fallback fixture. DB lỗi trả 500.

CLIP CPU được nạp offline theo pinned revision lúc bootstrap, adapter giữ trong
app lifespan và có lock cho calls/close. Text warm-up cố định và image warm-up
RGB 224×224 diễn ra tại bootstrap; không tạo search event/ghi index. Text/image
có adapter riêng, không khẳng định một model instance chung cho mọi process.
Bootstrap thiếu/sai inputs để service unavailable; cần sửa cấu hình/input và
restart để bootstrap lại. `/healthz` vẫn chỉ là liveness.

Baseline query toàn points khớp filters, kiểm payload, dedup max score/asset,
sort score giảm rồi asset_id tăng, sau đó cắt 200. API map PostgreSQL và phân
trang, rank từ 1 mỗi trang. `total` không là count toàn thư viện. Không threshold
score; cosine âm vẫn hợp lệ. E5/RRF không nằm trong đường HTTP này.

Session API được đóng theo request với isolation REPEATABLE READ; engine dùng
theo app lifecycle. Search dựng/serialize response trước ghi event; event commit
phải thành công trước HTTP 200. Empty/page vượt phạm vi cũng có event mới.
DB engine construction lúc startup không tự chứng minh kết nối DB thành công.
PostgreSQL và Qdrant không có distributed transaction chung.

## 4. Dữ liệu nghiệp vụ và feedback

| Bảng | Vai trò / liên kết |
|---|---|
| [assets](../../backend/app/models/asset.py) | PK asset_id; unique source/source_id; metadata nullable, formats/tags, status/model/index versions. Preview checksum và checksum model không tự thay nghĩa |
| [search_events](../../backend/app/models/search_event.py) | PK UUID; query_type text/image, query_text hoặc hash query_image_ref, filters, IDs của trang results, model/index/config/dataset versions, created_at |
| [feedbacks](../../backend/app/models/feedback.py) | UUID, FK event và asset (RESTRICT delete), relevance Boolean, timestamp. Truy vết query/versions qua event; không là benchmark labels |
| [jobs](../../backend/app/models/job.py) | UUID, kind/runner/status/timestamps, progress/result/error; request_id unique và partial unique active resource cho reindex |

Feedback transaction khóa đọc event và asset, kiểm membership trong
`result_asset_ids`, tạo row/validate response rồi commit. FK không tự chứng minh
asset thuộc kết quả; kiểm membership là nghiệp vụ riêng. Event thiếu snapshot
hoặc asset không thuộc event trả 400, ID không có trả 404. SQLAlchemy error
rollback, không trả receipt thành công. Retry/đổi đánh giá tạo feedback mới;
không unique event/asset hoặc idempotency key cho feedback.

Public DTO chỉ trả metadata/URL HTTP(S) hợp lệ, không path local/credentials.
Name thiếu dùng ID làm nhãn, không ghi đè tên gốc. Preview browser có thể lấy
từ URL nguồn; sample local không tự có URL công khai. Không có blob store ảnh
upload hoặc GLB viewer trong đường detail.

## 5. Ingestion, jobs và reindex

Ingestion CLI: manifest → SourceAdapter normalize/validate → download/decode/
checksum/retry preview → persistence tùy chọn → batch report. Transaction riêng
từng asset; lỗi ghi một record rollback nhưng batch tiếp tục. Cache preview hit
vẫn qua persistence khi bật. Full-record update cho asset chưa index, không là
PATCH; giữ guard từ chối update tự động khi đã có index_version. Không tự đồng
bộ payload Qdrant hoặc gán searchable chỉ vì preview downloaded.

[Job runner](../guides/jobs-status-api.md) bọc ingestion/indexing để lưu lifecycle
queued → running → succeeded/failed trong PostgreSQL. GET jobs là lịch sử, không
queue broker hoặc API tạo ingestion. Kind khác với ingestion_status của asset.
Progress null nghĩa chưa đo. Jobs list sort created_at DESC rồi job_id DESC.

POST reindex nhận request UUID, giữ advisory transaction lock/unique constraints,
commit queued trước 202 rồi schedule worker thread trong API process. Cùng UUID
trả job cũ/200 kể cả failed, UUID mới khi cùng resource bận trả 409. Worker gọi
child runner với profile CLIP candidate200, output UUID riêng; kiểm manifest,
count/storage reopen và direct service search trước terminal succeeded.
Child exit 0 riêng lẻ chưa đủ. UI poll job đang queued/running mỗi 3 giây, dừng
khi terminal hoặc lỗi đọc; retry đọc không tự POST chạy lại operation.

Reindex không activate index, không image/E5/RRF và không đồng bộ metadata DB.
Chưa có durable queue/cancel/resume hoặc tự phục hồi job kẹt sau crash/DB lỗi.
App shutdown bình thường chờ worker rồi đóng adapters/engine. Docker mặc định
không đóng gói đủ scripts/data/model/cache cho reindex thật; cần setup riêng,
không bật cờ để mặc nhiên coi image hiện có đáp ứng. [Reindex runbook](../guides/reindex-api.md)
và [job diagnostics](../guides/job-failure-diagnostics-w6.md) ghi giới hạn này.

## 6. Runtime và evaluation là các bindings khác nhau

| Luồng | Model / không gian | Policy |
|---|---|---|
| HTTP text | CLIP `openai/clip-vit-base-patch32` revision `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`; 512D, L2/Cosine, slow RGB processor; text truncate 77 tokens | `clip-text-exact-all-filtered-v1-k200`; source clip_text_to_preview |
| HTTP image | Cùng CLIP space; image processor đúng manifest | `image-exact-all-filtered-rgb-v1-k200`; source clip_image_to_preview |
| Evaluation text W6 | CLIP preview + E5 `intfloat/multilingual-e5-small` revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`; E5 384D/mask-mean FP32/L2, query/passage prefixes, truncate512 | RRF k=20, weights1/1, window/cutoff200; fusion theo rank, không cộng vectors/cosine khác không gian |
| Evaluation image | CLIP reference candidate200 | Similarity, không phải same-ID; không có E5/RRF trong luồng ảnh |

[Bàn giao #161](../guides/issue161-w8-retrieval-handoff.md) chứa bảng manifest,
collection/named vector, fingerprints và preprocessing đầy đủ. Reference W6,
rebuild W7, runtime #149 và demo Chi có provenance riêng, không dùng chung chỉ
vì cùng version string. Model/preprocessing đổi cần index/binding tương thích.
Frozen config [W6](../../evaluation/configs/issue114-w6-retrieval.frozen.json),
SHA-256 `1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5`,
không tự cấu hình API. Artifacts/caches ngoài Git phải được nhận và kiểm hash
trước rerun; không tự tải model hoặc viết đè index dùng chung.

## 7. Observability, bằng chứng và giới hạn nghiệm thu

Server cấp `X-Request-ID` UUID v4 mỗi HTTP request, không dùng ID client gửi;
khác search_event_id, job_id và request_id reindex. Logs có request outcome,
API/DB phases và retrieval phases; spans cha/con có thể lồng nhau, không cộng
tất cả timing thành latency. Không log query/ảnh/key/SQL/exception text nhạy cảm.
[Logging contract](../contracts/request-logging-w6.md) và
[retrieval timing](../guides/retrieval-phase-timing-147.md) định nghĩa biên đo.

- [#161](../guides/issue161-search-demo.md): CLIP offline HTTP text/image/empty,
  PostgreSQL audit; không là browser E2E hoặc benchmark quality.
- [#149](../guides/e2e-search-w7.md): UI/API/DB/index thật trên source đã ghi;
  [coverage UI âm](../evidence/issue149-negative-feedback-ui.md) tách suite/raw.
- [#128](../evaluation/issue128-w6-test-benchmark.md): held-out quality đúng frozen
  config; [#150](../evaluation/issue150-w7-performance.md): CPU/local service
  cold/warm, không gồm HTTP/nginx/DB/UI hoặc cam kết SLA/concurrent capacity.
- [#146](../evidence/issue146-integration-readiness.md): Docker/API mock smoke
  và giới hạn local inputs; containers healthy không xác nhận model sẵn sàng.
- [Tổng hợp evaluation W8 #167](../evaluation/issue167-w8-evaluation-report.md)
  và [runbook tái lập/demo](../guides/evaluation-reproducibility-w8.md) đã bàn
  giao qua PR #176, merge `d8947c0`. Các phép đo giữ source/provenance gốc;
  kiểm offline #167 không là model rerun. #169/#170/#174 vẫn là gate
  candidate/main/release riêng, không gán source/metric cũ cho SHA mới.

[Báo cáo #172](../evidence/issue172-srs-architecture-review.md) ghi phần kiểm tra
tài liệu/OpenAPI và review còn chờ; không thêm checker/abstraction hoặc sửa
runtime để làm mô tả đúng. Nếu implementation đổi trước release, đối chiếu diff
và cập nhật phần bị ảnh hưởng theo đúng candidate mới.
