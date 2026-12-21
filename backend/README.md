# Backend — Vũ Nguyễn Quỳnh Anh, Trịnh Thị Thu Huyền, Lê Thị Linh Chi

FastAPI dùng Python 3.13, Uvicorn, pydantic-settings và pytest; assets DB,
text/image CLIP hoặc mock, feedback PostgreSQL hoặc RAM và jobs/reindex quản trị.
Xem [contract API hiện hành](../docs/contracts/api-v1.md) và
[hướng dẫn tái lập W7](../docs/guides/api-reproducibility-w7.md) để chọn đúng
mode, OpenAPI, persistence và giới hạn proxy Docker.

W7 / #148: [stack Docker đầy đủ và runbook máy sạch](../docs/guides/docker-clean-setup-w7.md).
Compose chạy migration bằng container riêng trước backend; `/healthz` vẫn chỉ là liveness.

## Chạy local trên Windows PowerShell

Từ gốc repository, tạo file cấu hình nếu chưa có, không ghi đè `.env` đang dùng:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Nếu đã có `.venv`, bỏ qua bước tạo lại. Không cần activate môi trường.
Linux/macOS: tạo bằng `python3.13 -m venv .venv`, dùng `.venv/bin/python`.

- `GET http://127.0.0.1:8000/healthz`: HTTP 200, `{"status":"ok"}`.
- `http://127.0.0.1:8000/docs`: Swagger UI.
- Nhấn Ctrl+C để dừng Uvicorn.

## API asset PostgreSQL (Issues #47, #48)

`GET /api/v1/assets` và `GET /api/v1/assets/{asset_id}` mặc định đọc PostgreSQL,
trả `mock=false`. Dùng cấu hình
POSTGRES_* trong `.env`, chạy Alembic trước; xem [database](../docs/guides/database.md).
Từ backend/:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.db.seed
```

Thử `http://127.0.0.1:8000/api/v1/assets?page=1&limit=2` hoặc Swagger `/docs`.
Seed là dữ liệu thử trong DB; `mock=false` chỉ nói API đọc DB, không xác nhận
asset thật hoặc đã searchable. List lọc AND trước phân trang, sắp xếp asset_id
tăng dần; chưa ẩn asset theo ingestion_status. Không fallback khi DB lỗi.

Để thử fixture cũ một cách tường minh, đặt `APP_ASSET_LIST_SOURCE=fixture` cùng
`APP_MOCK_API_ENABLED=true` ở development/test. Biến này chọn nguồn cho cả list
và detail để hai API dùng cùng bộ dữ liệu. Production luôn dùng DB.
Tests Frontend–FastAPI cũ chọn fixture riêng; chưa thay thế kiểm chứng UI với DB.
Detail dùng cùng DB session và mapping với list; ID không có trả 404
`ASSET_NOT_FOUND`, không tìm thêm trong MockStore. Name null được hiển thị bằng asset_id
để giữ contract frontend; DB không bị sửa. Preview chỉ trả HTTP(S) URL không
chứa user/password; đường dẫn file local trả null cho đến khi có cách phục vụ ảnh.
source_url không hợp lệ hoặc chứa credentials cũng trả null; không sửa dữ liệu
gốc trong DB. Xem [bàn giao asset API](../docs/guides/asset-api.md).

## Mock và service: chọn chế độ hiện có

Contract text search thật và search event persistence của Issue #63 đã có tại
[bàn giao W3](../docs/contracts/text-search-w3.md). Chế độ `service` của #65
đã nối CLIP/Qdrant #60 và persistence; chế độ mock phát triển vẫn riêng.
JSON Schema W3 xuất bằng `python -m app.export_text_search_contract`.

Swagger `/docs` và runtime `/openapi.json` phản ánh routes/modes của tiến trình.
Xem [bảng profiles và endpoints](../docs/contracts/api-v1.md). Mặc định text chỉ
khớp fixture, image trả fixture và feedback lưu RAM. Khi chọn text/image service,
API dùng CLIP/Qdrant và lưu search event PostgreSQL; feedback thật cần chọn riêng
`APP_FEEDBACK_SOURCE=database`. List/detail mặc định đọc DB như trên.

Mock chỉ bật khi `APP_MOCK_API_ENABLED=true` và `APP_ENV` khác `production`.
Mặc định CORS cho Vite localhost:5173; cấu hình `APP_CORS_ORIGINS` bằng mảng JSON.
Giữ `APP_DEBUG=false` để lỗi 500 dùng JSON chuẩn thay traceback debug.

Export lại spec sau khi sửa schemas/routes, từ backend/:

```powershell
.\.venv\Scripts\python.exe -m app.export_openapi
```

`/healthz` là liveness probe, không kết nối DB, Qdrant hoặc nạp model;
response thành công không có nghĩa các thành phần này đã sẵn sàng.

## Cấu hình

Service text CLIP+E5/RRF C3 có factory tường minh, giữ pins W6 và trả kiểu nội bộ
cho A3: [interface/lifecycle và ví dụ #198](../docs/guides/issue198-text-rrf-service.md).
Phần này chưa nối vào HTTP/settings hoặc đổi default/image search.

API text search #65: [bootstrap, cấu hình và kiểm chứng](../docs/guides/text-search-api.md).
`APP_TEXT_SEARCH_SOURCE=service` chọn router dùng PostgreSQL và search service;
startup nạp adapter #60 từ index manifest và model cache. Cấu hình/cache/index
chưa sẵn sàng trả 503, không fallback mock. Mặc định `mock` giữ luồng phát triển cũ.
Với text/image `service`, bootstrap chạy một lượt inference bằng đầu vào cố định
trước khi công bố adapter: text `warmup`, ảnh RGB 224×224. Lượt này không tìm kiếm,
không tạo event/feedback và không ghi index. Vì vậy startup có thể lâu hơn;
đợi lifecycle/health của backend hoàn tất trước khi gửi tìm kiếm. Nếu warmup lỗi,
client Qdrant được đóng và luồng search tương ứng trả 503 như lỗi bootstrap khác.
Khi có search service dựng thành công, lifecycle cũng khởi tạo DB engine/driver
trước request đầu (chưa mở kết nối, không query/seed/migrate). Chế độ mock và
bootstrap search thất bại giữ engine lười như trước; lỗi cấu hình/driver vẫn giữ
liveness và đường xử lý lỗi DB hiện có khi có request.
Không cần đổi model/index, rebuild dữ liệu hoặc tăng timeout UI cho thay đổi này.
Exporter OpenAPI hiện xuất cả `docs/openapi.json` (mock mặc định) và
`docs/openapi-text-search.json` (service). Không đổi dependencies/migrations.

`app/core/config.py` dùng pydantic-settings, đọc `.env` ở gốc repository theo
đường dẫn tuyệt đối suy ra từ file Python, không phụ thuộc working directory.
Biến môi trường của tiến trình ưu tiên hơn file; không có file thì dùng defaults.
Các biến dành cho dịch vụ khác trong `.env` chung được bỏ qua.

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `APP_NAME` | `3D Asset Semantic Search API` | Tiêu đề FastAPI/OpenAPI |
| `APP_ENV` | `development` | `development`, `test` hoặc `production` |
| `APP_DEBUG` | `false` | Debug FastAPI, không bật ở production |
| `APP_ASSET_LIST_SOURCE` | `database` | Nguồn list/detail; `fixture` chỉ dùng khi bật mock ở development/test |
| `APP_TEXT_SEARCH_SOURCE` | `mock` | `service` chọn API #65; readiness lỗi trả 503. `mock` chỉ có route ngoài production khi bật mock |
| `APP_TEXT_INDEX_MANIFEST` | Không có | IndexManifest đúng model/revision/snapshot |
| `APP_TEXT_INDEX_ROOT` | Không có | Root chứa source/ready khớp SHA-256 trong manifest |
| `APP_TEXT_QDRANT_URL` | `http://127.0.0.1:6333` | Origin Qdrant server; API key cấu hình riêng nếu cần |
| `APP_TEXT_QDRANT_LOCAL_PATH` | Không có | Storage local đã có; chọn thay server, dùng một process |
| `BACKEND_PORT` | `8000` | Cổng host của Compose, không thay cổng Uvicorn local |

Khi chọn text search `service`, list/detail luôn dùng PostgreSQL dù cấu hình
asset fixture, để dùng cùng nguồn metadata và asset IDs với search.

`.env.example` là cấu hình mẫu; `.env` không được commit hay đưa vào image.
Ứng dụng từ chối giá trị `APP_ENV`/`APP_DEBUG` sai định dạng.

## Kiểm thử

Chẩn đoán request đầu W7 (#147): [timing tại biên API/DB và phần phối hợp Khuê](../docs/guides/api-cold-start-diagnostics-w7.md).
Diagnostics đã ghép với warm-up/lifecycle từ PR #160 (`20f16f0`); không đổi timeout.
Kiểm chứng API/DB local không thay cold E2E trên commit tích hợp; xem
[bàn giao tích hợp](../docs/evidence/issue147-integrated-review.md).
Diagnostics retrieval #147: [lock, encoder, Qdrant và cách ghép log API](../docs/guides/retrieval-phase-timing-147.md).

Request/error logging W6 (#137): [contract header/CORS và tra log](../docs/contracts/request-logging-w6.md),
[tests và bằng chứng](../docs/evidence/issue137-request-logging.md).
Server trả `X-Request-ID` UUID v4 trên mỗi request; không đổi response body.
Khi dùng structured app logs, khởi chạy Uvicorn với `--no-access-log` để tránh
access log riêng chứa raw URL. Header truy vết khác search event/job/reindex ID.

Rà lỗi API/DB W6 (#136): [lỗi parser đã sửa, ma trận rà soát và bằng chứng PostgreSQL](../docs/evidence/issue136-api-db-error-review.md).

Runner/jobs/reindex W6 (#138): [chẩn đoán theo job ID và hướng xử lý queued/running](../docs/guides/job-failure-diagnostics-w6.md),
[bằng chứng hồi quy và smoke](../docs/evidence/issue138-job-failures.md).
Outcome không hợp lệ không được báo succeeded; lỗi operation và lỗi lưu trạng thái
được ghi riêng. Không tự resume, retry, unlock hoặc activate index.
Tests bổ sung kiểm tra lỗi ngay tại COMMIT, rollback và request tiếp theo phục hồi;
không thay schema, retrieval config hoặc dependencies.

Kiểm chứng tích hợp W5 (#118): [ma trận, tests và smoke API/browser thật](../docs/guides/w5-api-integration.md).
Verifier dùng app/DB test riêng để kiểm search/image/feedback/explanation cùng
jobs/reindex, giữ baseline index đang phục vụ và kiểm output mới qua app riêng.

Reindex W5 (#117): [contract](../docs/contracts/reindex-w5.md),
[migration/cấu hình/smoke](../docs/guides/reindex-api.md).
POST `/api/v1/admin/reindex` dùng profile CLIP candidate 200 cố định, request UUID
chống trùng và jobs/status; mặc định tắt. Cần migration `0004`, khóa admin và
cache preview. Chỉ dựng index riêng, không tự chuyển active index.

Explanation text/image W5 (#116): [contract và bàn giao cho frontend](../docs/contracts/search-explanation-w5.md).
Response search thật thêm `results[].score_type=cosine`, giữ explanation dạng
chuỗi, nguồn retrieval và versions thực tế; không đổi search mock hoặc bật RRF.

Jobs/status W5 (#115): [contract và JSON](../docs/contracts/jobs-status-w5.md),
[migration, runner CLI và smoke](../docs/guides/jobs-status-api.md).
Hai GET `/api/v1/admin/jobs` và `/api/v1/admin/jobs/{job_id}` đọc PostgreSQL;
cần migration `0003` và `APP_ADMIN_API_KEY` (header `X-Admin-Key`).
Chưa cấu hình khóa thì API quản trị trả 503. Tạo reindex qua POST #117 nêu trên;
không có endpoint retry/cancel/resume hoặc tạo ingestion job tùy ý.

Quy trình kiểm chứng migration, lỗi và Frontend–PostgreSQL của Issue #49:
[hướng dẫn và lệnh chạy lại](../docs/guides/asset-api-verification.md).

Từ `backend/` sau khi cài requirements-dev:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Tests kiểm tra health status/body/content type, HTTP method không hỗ trợ,
OpenAPI và settings: dotenv UTF-8, thứ tự ưu tiên, default và validation.
Unit tests không cần DB/model; integration tests dùng PostgreSQL thật qua
`TEST_DATABASE_URL`. Xem [hướng dẫn database](../docs/guides/database.md).

## Docker

Yêu cầu Docker Desktop đang chạy với Linux Engine. Chạy các lệnh sau từ gốc
repository. Tạo `.env` từ mẫu chỉ khi chưa có; không ghi đè cấu hình local đang
dùng:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Nếu `.env` đã tồn tại, giữ nguyên các giá trị hiện có và bổ sung thủ công những
biến Compose còn thiếu từ `.env.example`. Đặt `POSTGRES_PASSWORD` thành mật khẩu
local giả; không dùng hoặc chia sẻ credentials thật. Sau đó xác minh cấu hình và
khởi chạy backend cùng PostgreSQL:

```powershell
docker compose -f docker-compose.yml config --quiet
docker compose -f docker-compose.yml up --build -d --wait backend
docker compose -f docker-compose.yml ps
Invoke-RestMethod http://127.0.0.1:8000/healthz
```

`/healthz` trả `{"status":"ok"}` là liveness check; nó không xác nhận migration,
search hoặc Qdrant hoạt động. Nếu `docker compose up` báo cổng 8000 đã được sử
dụng, kiểm tra tiến trình/container đang giữ cổng trước khi dừng nó, hoặc đặt
`BACKEND_PORT` thành cổng host còn trống trong `.env`. Khi đổi cổng, dùng cổng
đó trong URL health check, ví dụ `http://127.0.0.1:<BACKEND_PORT>/healthz`.

Compose có PostgreSQL 17, Qdrant, migration, backend và frontend. Backend chờ
PostgreSQL/Qdrant healthy và migration container hoàn tất thành công.
Container chạy user non-root, có healthcheck và chỉ publish lên localhost.
Compose tự chạy migration qua service `migrate`; seed vẫn là bước riêng theo
[hướng dẫn database](../docs/guides/database.md). Dựng cả UI và kiểm chứng sạch:
xem [runbook W7](../docs/guides/docker-clean-setup-w7.md).

```powershell
docker compose -f docker-compose.yml logs backend
docker compose -f docker-compose.yml stop
```

Lệnh `stop` dừng các services đang chạy của project, giữ nguyên volume/database. Không dùng
`down -v` hoặc lệnh prune khi chỉ cần dừng stack.

Để build/run Dockerfile riêng, cũng chạy từ gốc repository:

```powershell
docker build -t se-backend ./backend
docker run --rm --env-file .env -p 127.0.0.1:8000:8000 se-backend
```

## Dependencies

- `requirements.in`: dependencies runtime trực tiếp.
- `requirements.txt`: runtime và dependencies gián tiếp được pin.
- `requirements-dev.in`: runtime cùng pytest/httpx2 cho TestClient của Starlette.
- `requirements-dev.txt`: toàn bộ dependencies phát triển đã pin.

Docker chỉ cài requirements runtime. Dùng requirements theo yêu cầu issue;
chưa thêm một manifest `pyproject.toml` khai báo dependencies trùng lặp.
Thay dependencies cần phối hợp owner, sửa `.in` rồi generate lại `.txt`.
uv là công cụ tùy chọn cho bước generate, không bắt buộc để chạy ứng dụng:

```powershell
uv pip compile backend/requirements.in --python-version 3.13 --universal --no-header -o backend/requirements.txt
uv pip compile backend/requirements-dev.in --python-version 3.13 --universal --no-header -o backend/requirements-dev.txt
```

Hai lệnh generate chạy từ gốc repository. Evaluation có thể dùng cùng môi trường
khi được triển khai; không cài thêm dependencies ML chỉ để chạy health check.

## Ranh giới thư mục

| Thư mục | Trách nhiệm | Chủ trì |
|---|---|---|
| `app/api/` | Router, validation đầu vào, gọi nghiệp vụ | Vũ Nguyễn Quỳnh Anh |
| `app/schemas/` | Request/response DTO và contract | Vũ Nguyễn Quỳnh Anh |
| `app/core/` | Cấu hình dùng chung | Vũ Nguyễn Quỳnh Anh |
| `app/models/` | ORM Asset, SearchEvent, Feedback | Vũ Nguyễn Quỳnh Anh |
| `app/db/` | Kết nối PostgreSQL và persistence | Vũ Nguyễn Quỳnh Anh |
| `app/services/` | Nghiệp vụ và điều phối | Vũ Nguyễn Quỳnh Anh |
| `app/ingestion/` | Source adapter, download, normalize, retry, dedup | Trịnh Thị Thu Huyền |
| `app/embedding/` | Encoder và preprocessing dùng chung | Lê Thị Linh Chi |
| `app/search/` | Vector store, retrieval, filters, fusion | Lê Thị Linh Chi |
| `alembic/` | Migrations có phiên bản; cấu hình tại alembic.ini | Vũ Nguyễn Quỳnh Anh |
| `tests/unit/`, `tests/integration/` | Tests module và tích hợp | Chủ module + Đoàn Thị Minh Khuê |

Ingestion và search tái sử dụng encoder trong `app/embedding/`. Router giữ mỏng;
không thêm pipeline thứ hai vào API. Schema PostgreSQL, migration đầu và seed
được mô tả tại [hướng dẫn database](../docs/guides/database.md). Chưa triển khai
authentication hoặc tìm kiếm semantic thật; API mock của Issue #9 chưa ghi
PostgreSQL. Giữ code có sẵn của các thành viên.

## Baseline tìm kiếm W2 — Issue #39

Đã có CLIP batch encoder, batch runner cho ảnh local, Qdrant store và
keyword baseline. Xem [hướng dẫn baseline W2](../docs/guides/search-baseline-w2.md)
để biết đầu vào, versioning, cách chạy Qdrant và bằng chứng kiểm chứng.

Các module chưa nối vào HTTP Search API hoặc cập nhật trạng thái PostgreSQL.
Đã kiểm chứng 200 asset thật từ ingestion: embedding/index 200 thành công,
0 lỗi; chạy lại vẫn 200 point và giữ nguyên tập point ID.
Script và cấu hình tái lập: `scripts/verify_issue39_real_assets.py`;
xem phần kiểm chứng dữ liệu thật trong hướng dẫn baseline W2.
