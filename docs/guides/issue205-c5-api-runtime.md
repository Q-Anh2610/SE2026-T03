# Runtime CLIP C5 cho API text/ảnh — #205

## Phạm vi và trạng thái

Adapter opt-in đọc native manifest `issue218-index-manifest-v1` của #218.
Hai route `/api/v1/search/text` và `/api/v1/search/image` dùng chung một
CLIP encoder, một Qdrant local client/store và một lock trong vòng đời app.
Không cần đổi schema, rebuild hoặc encode lại asset vectors.

Nhánh triển khai: `feat/205-c5-api-runtime`, bắt đầu từ develop `16dd56b`.
Code/tài liệu còn local; tests, commit/PR/CI/review/merge được ghi riêng trong
[bằng chứng triển khai](../evidence/issue205-c5-api-runtime.md).
Chưa có lượt model/HTTP thật do Chi chạy cho adapter này. Tests ASGI dùng fake
encoder/DB và Qdrant tạm, không thay xác nhận HTTP trên stack đo của Khuê.

Chế độ này dành cho CLIP text-to-preview và image-to-preview. RRF/E5 không nằm
trong adapter; factory candidate200/frozen W6 và mặc định hiện tại giữ nguyên.

## Nhận artifacts và xác minh DB

Dùng lại [gói C5 và checksum](https://github.com/Q-Anh2610/SE2026-T03/issues/218#issuecomment-7845764658)
và [hướng dẫn nhận/audit](issue218-index-handoff.md). Giữ thư mục nhận làm nguồn;
tạo một bản sao CLIP storage mới ở thư mục riêng, ngoài gói nhận. Không mở bản
nguồn bằng runtime. Nếu đã query một bản sao, ưu tiên copy mới từ cold storage
trước bootstrap để đối chiếu exact fingerprint persisted của manifest.

DB phải là PostgreSQL test của #201, đã đối chiếu cùng snapshot/IDs tại #224.
`DATABASE_URL` phải chọn đúng database/schema đó và có quyền ghi search events.
Role reader/transaction READ ONLY dùng để reconciliation không đủ cho HTTP
search durable. Giữ URL/password ở cấu hình private; không đăng hoặc commit.
Adapter không nạp/migrate/đánh dấu searchable hoặc tự thay target DB.

## Cấu hình bắt buộc

| Biến môi trường | Giá trị |
|---|---|
| `APP_C5_SEARCH_ENABLED` | `true` |
| `APP_TEXT_SEARCH_SOURCE` | `service` |
| `APP_IMAGE_SEARCH_SOURCE` | `service` |
| `APP_TEXT_SEARCH_MODE` | `clip` |
| `APP_TEXT_THRESHOLD_ENABLED` | `false` |
| `APP_MOCK_API_ENABLED` | `false` cho stack đo |
| `APP_ASSET_LIST_SOURCE` | `database` |
| `APP_C5_INDEX_MANIFEST` | đường dẫn tuyệt đối tới `clip/index-manifest.json` trong gói nhận |
| `APP_C5_INDEX_MANIFEST_SHA256` | `8f14d72383ca0d390664be93d5d2ef19c31cb74749ec9b6b63636c96e30120cd` |
| `APP_C5_QDRANT_LOCAL_PATH` | đường dẫn tuyệt đối tới **private copy** của `clip/qdrant/` |
| `DATABASE_URL` | URL private của PostgreSQL test/schema đã xác minh, có quyền ghi event |

Khi bật C5, manifest/storage lấy từ các trường `APP_C5_*`; các trường manifest/
Qdrant URL của runtime cũ không được dùng làm fallback. Không cần Qdrant HTTP
server, URL hay API key cho adapter local này. Tắt flag sẽ dùng đường bootstrap
cũ. Bật cùng source mock, mode RRF hoặc C4 threshold làm cấu hình bị từ chối.

## Ví dụ PowerShell trên máy nhận

Dùng một terminal riêng, từ repo root. Điền đường dẫn thực tế của máy nhận;
`$c5Storage` phải là thư mục mới ngoài `$c5Package`, đủ dung lượng và không có
process khác đang mở. Các ví dụ không chứa credentials và không chạy Git.

```powershell
$c5Package = (Read-Host 'Thu muc goc goi C5 da giai nen va kiem checksum').Trim('"')
$c5Storage = (Read-Host 'Thu muc private CLIP Qdrant moi, nam ngoai goi nhan').Trim('"')
$c5Package = (Resolve-Path -LiteralPath $c5Package).Path.TrimEnd('\', '/')
$c5Storage = [System.IO.Path]::GetFullPath($c5Storage).TrimEnd('\', '/')
if (($c5Storage + '\').StartsWith($c5Package + '\', [System.StringComparison]::OrdinalIgnoreCase)) { throw 'Private copy phai nam ngoai goi nhan.' }
if (Test-Path -LiteralPath $c5Storage) { throw 'Chon output moi; khong ghi de storage da co.' }
New-Item -ItemType Directory -Force -Path (Split-Path $c5Storage -Parent) | Out-Null
Copy-Item -LiteralPath (Join-Path $c5Package 'clip/qdrant') -Destination $c5Storage -Recurse
```

Đọc URL từ file private của stack test. Ví dụ file chỉ chứa một dòng
`DATABASE_URL=...`; không dùng file baseline hoặc reader chỉ đọc:

```powershell
$c5DbFile = (Read-Host 'File private DATABASE_URL cho stack test, co quyen ghi event').Trim('"')
$c5DbLine = (Get-Content -LiteralPath $c5DbFile -Raw).Trim()
if (-not $c5DbLine.StartsWith('DATABASE_URL=') -or $c5DbLine.Contains("`n") -or $c5DbLine.Contains("`r")) { throw 'Can file mot dong DATABASE_URL.' }
$env:DATABASE_URL = $c5DbLine.Substring(13)
Remove-Variable c5DbLine
$env:APP_ENV = 'test'
$env:APP_MOCK_API_ENABLED = 'false'
$env:APP_ASSET_LIST_SOURCE = 'database'
$env:APP_TEXT_SEARCH_SOURCE = 'service'
$env:APP_IMAGE_SEARCH_SOURCE = 'service'
$env:APP_TEXT_SEARCH_MODE = 'clip'
$env:APP_TEXT_THRESHOLD_ENABLED = 'false'
$env:APP_C5_SEARCH_ENABLED = 'true'
$env:APP_C5_INDEX_MANIFEST = Join-Path $c5Package 'clip/index-manifest.json'
$env:APP_C5_INDEX_MANIFEST_SHA256 = '8f14d72383ca0d390664be93d5d2ef19c31cb74749ec9b6b63636c96e30120cd'
$env:APP_C5_QDRANT_LOCAL_PATH = $c5Storage
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
```

Đường cache Hugging Face được operator cấu hình private trước khi chạy; cần
đúng CLIP revision bên dưới. Encoder dùng `local_files_only=True`, thiếu cache
sẽ không tải weights. Khởi động **một process**, không `--reload` hoặc nhiều workers:

```powershell
Push-Location backend
.venv/Scripts/python.exe -B -m uvicorn app.main:app --host 127.0.0.1 --port 18705
Pop-Location
```

Startup đọc/check inputs và toàn bộ IDs/payload/vectors của cold private copy
trước model load; fingerprint phải khớp manifest. Sau đó nạp CLIP **một lần**,
gọi một text probe `warmup` và một probe ảnh RGB 224×224, rồi mới nhận requests.
Hai probes chỉ encode query, không retrieval, event hoặc asset indexing. Đây là
hoạt động startup mới của runtime, không cộng vào receipts build C5 lịch sử.

Lỗi manifest/input/hash/profile/storage/cache/encoder giữ health hoạt động và
hai search routes trả 503; không fallback hoặc tự sửa index. Sửa cấu hình/cache
xong cần restart. Shared lock tuần tự hóa text/image và chờ request đang chạy
trước khi đóng client; hai route shutdown không đóng cùng client hai lần.

## Versions/kết quả dự kiến

- Model: `openai/clip-vit-base-patch32@3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`.
- Preprocessing: `clip-slow-processor-rgb-l2-v1`.
- Collection: `issue218_home_interior_1000_clip_v1`.
- Named vector: `clip_6f3a271647617274`, 512D/L2/Cosine.
- Index: `issue218-home-interior-1000-v1-clip-v1`.
- Snapshot: `home-interior-1000-v1-sha256:7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73`.
- Text config: `clip-text-exact-all-filtered-v1-k200`.
- Image config: `image-exact-all-filtered-rgb-v1-k200`.

Universe là 1.000 assets. Cửa sổ kết quả HTTP tối đa 200 candidates trước phân
trang, theo contract hiện có; không có nghĩa index chỉ chứa 200 assets. Tìm
exact trên toàn bộ points thỏa filters, không áp ngưỡng C4 cho candidate1000.

Khuê kiểm HTTP text JSON và image multipart theo contract hiện có, lưu raw
responses/source/configs trong output mới: `mock=false`, versions như trên,
IDs thuộc candidate snapshot, filters đúng và events commit thành công. HTTP
200 từ fake encoder/DB trong tests không là bằng chứng model/DB thật. Chỉ khóa
cấu hình đo sau kiểm trên đúng PostgreSQL/private copy/cache của stack #205;
adapter này không tự mở gate benchmark hoặc chạy quality/latency/E2E.

## Dịch truy vấn tiếng Việt opt-in trên C5 — #240

API `POST /api/v1/search/text` hỗ trợ nối adapter dịch Việt→Anh của #243 ở chế
độ opt-in (`APP_C5_VI_QUERY_ENABLED`, mặc định `false`). Khi tắt, runtime không
nạp translator và giữ nguyên baseline C5. Khi bật, threshold C4 vẫn phải tắt
(`APP_TEXT_THRESHOLD_ENABLED=false`) và chỉ dùng cùng `APP_C5_SEARCH_ENABLED=true`.

### Dependencies và cache translator đã pin

Cài dependencies bổ sung vào `.venv` backend sau `backend/requirements.txt`:

```powershell
backend/.venv/Scripts/python.exe -m pip install -c backend/requirements.txt -r backend/requirements-vi.txt
```

Chuẩn bị cache offline đúng revision `Helsinki-NLP/opus-mt-vi-en@c8d2853e77f5fae31124d993e0b35176b1c8914e`
(nếu máy chưa có cache):

```powershell
backend/.venv/Scripts/python.exe -B scripts/validate_issue240.py download --acknowledge-download
```

Vị trí cache Hugging Face mặc định (có thể trỏ trực tiếp bằng `APP_C5_VI_TRANSLATOR_PATH`
hoặc cấu hình `HF_HOME` / `HF_HUB_CACHE`):

`<HF_HUB_CACHE>/models--Helsinki-NLP--opus-mt-vi-en/snapshots/c8d2853e77f5fae31124d993e0b35176b1c8914e`

Mặc định trên Windows khi không đặt `HF_HOME`:
`%USERPROFILE%\.cache\huggingface\hub\models--Helsinki-NLP--opus-mt-vi-en\snapshots\c8d2853e77f5fae31124d993e0b35176b1c8914e`.

### Biến môi trường bổ sung để bật dịch

Thêm các biến sau vào phiên PowerShell C5 ở trên (giữ `HF_HUB_OFFLINE=1` và
`TRANSFORMERS_OFFLINE=1`):

```powershell
$env:APP_C5_VI_QUERY_ENABLED = 'true'
# Tùy chọn: không set hoặc comment dòng dưới để đọc cache Hugging Face mặc định (giá trị rỗng cũng được coi là None)
# $env:APP_C5_VI_TRANSLATOR_PATH = 'C:\path\to\models--Helsinki-NLP--opus-mt-vi-en\snapshots\c8d2853e77f5fae31124d993e0b35176b1c8914e'
$env:APP_C5_VI_QUERY_CACHE_SIZE = '128'
$env:APP_C5_VI_QUERY_TIMEOUT_SECONDS = '10.0'
```

Startup nạp Marian một lần và chạy một lượt warmup cố định (`"ghế"`, không lưu
vào cache LRU) để tránh cold-start cho câu tiếng Việt đầu tiên. Trong lúc phục
vụ, bước dịch chạy dưới `RLock` + deadline riêng của `QueryProcessor` (không
khóa chung CLIP/Qdrant nên không chặn `/search/image` hay truy vấn `en`).

Rollback về baseline C5: đặt `APP_C5_VI_QUERY_ENABLED=false` và khởi động lại
process; không cần migration hay rebuild index. Truy vấn `query_language="vi"`
vượt 128 token trả `400 INVALID_REQUEST` để UI báo rút ngắn câu; lỗi thiếu
cache/dependency/pin lúc startup hoặc lỗi/timeout dịch lúc chạy trả
`503 SEARCH_UNAVAILABLE`, không fallback về baseline và không ghi `search_events`.

### Mẫu request/response và `versions` dự kiến khi bật dịch

Request `POST /api/v1/search/text`:

```json
{
  "query": "ghế gỗ hiện đại",
  "query_language": "vi",
  "filters": {},
  "page": 1,
  "limit": 12
}
```

- `response.query` và `search_events.query_text` giữ **query gốc** (`"ghế gỗ hiện đại"`).
- `response.query_processing` và `search_events.retrieval_provenance.query_processing`
  ghi `original_query`, `input_language` (`"vi"` / `"en"` / `"und"`),
  `retrieval_query`, `retrieval_language`, `mode` (`"translated"` /
  `"english_passthrough"` / `"unspecified_passthrough"` / `"disabled"`),
  `processor_version`, `translator_model`, `translator_revision`,
  `translator_preprocessing` và `cache_hit`.
- `query_language: "en"` hoặc bỏ trống/`"und"` đi passthrough không gọi translator.
- `versions` dự kiến với cấu hình mặc định (`cache_size=128`, `timeout=10.0`):
  - `model_version`: `openai/clip-vit-base-patch32@3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`
  - `index_version`: `issue218-home-interior-1000-v1-clip-v1`
  - `dataset_snapshot`: `home-interior-1000-v1-sha256:7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73`
  - `config_version`: `clip-text-exact-all-filtered-v1-k200+issue240-vi-query-v1-8b32593b9a0cd145984bae7c370b526f5298133273f849b93243b18099b88c89`
