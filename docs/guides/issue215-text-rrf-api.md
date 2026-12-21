# A3 — API text search CLIP+E5/RRF (#215)

## Phạm vi và contract bàn giao

`POST /api/v1/search/text` dùng contract RRF **chỉ khi** operator đặt
`APP_TEXT_SEARCH_SOURCE=service` và `APP_TEXT_SEARCH_MODE=rrf`.
Mode mặc định vẫn `clip`; mock và image search giữ nguyên contract.
Không bật RRF trên UI, deploy hoặc đổi tag v1.0.0 trong A3.

Request tái sử dụng `LiveTextSearchRequest`:

```json
{"query":"wooden chair","filters":{"license":"by"},"page":1,"limit":12}
```

- `query`: trim, 1–500 ký tự; `page`: integer >=1; `limit`: integer 1–50,
  mặc định 12. Không nhận override k/weights/cutoff hoặc tham số lạ.
- Filters AND: `category`, `license`, `format`, `face_count_min/max`; áp dụng
  cùng hai nguồn trước fusion và đối chiếu metadata PostgreSQL sau retrieval.
- Service C3 trả tối đa 200 asset duy nhất, RRF k=20, weights 1/1.
  API phân trang **sau fusion**, giữ thứ tự score giảm dần, hòa theo asset ID.
- `pagination.total` là số candidate trong cửa sổ sau filters/fusion (<=200),
  không phải số asset toàn dataset. `rank` bắt đầu lại từ 1 trong mỗi trang,
  tương thích contract CLIP trước đây.
- Kết quả không có candidate: HTTP 200, `results=[]`, `total=0`, `pages=0`,
  `has_next=false`. Trang ngoài phạm vi: `results=[]`, giữ total/pages thực tế.
- `query_id == search_event_id`; `mock=false`.
- Mỗi result có `asset`, `asset_id` (bằng `asset.asset_id`), `rank`,
  `score_type="rrf"`, `score`, `contributions`, `retrieval_sources`, `explanation`.
  Mỗi contribution có `source`, rank của asset **trong nguồn đó**, và
  `contribution=1/(20+rank)`. Nguồn không có asset không xuất hiện trong list,
  tương đương đóng góp 0. Score là tổng contributions; **không phải cosine,
  độ tin cậy, xác suất hoặc phần trăm tương đồng**. Không áp threshold CLIP 0.26.
- `versions.sources` là provenance đầy đủ và có thẩm quyền của cả CLIP/E5:
  model/revision, index/config, snapshot, collection/vector, manifest hash/ref,
  và corpus/recipe đối với E5. Ref manifest là tên logic, không phải URL tải.
- Các trường legacy `versions.model_version/index_version` giữ đúng model/index
  CLIP của lần chạy, phục vụ tương thích; không đại diện cho toàn bộ fusion.
  `config_version` là version C3 frozen thực tế, `dataset_snapshot` dùng chung;
  `parameters` giữ frozen hash, policy, k/windows/weights và fusion versions.

Schema: [OpenAPI RRF](../openapi-text-rrf.json).
DTO nằm tại `backend/app/schemas/rrf_search.py`.
Response ví dụ và kết quả chạy thật được dẫn trong hồ sơ kiểm chứng A3.

[Hồ sơ A3](../evidence/issue215-text-rrf-api.md) và
[raw HTTP/DB smoke](../evidence/issue215-http-smoke-20261217.json) ghi response
thật, versions, 20 latency samples và 26 events; tách khỏi ví dụ Swagger.

## Errors, sự kiện và transaction

Giữ envelope `{"error":{"code":"...","message":"...","details":[]}}`:

| HTTP | Code | Hành vi |
|---|---|---|
| 400 | `INVALID_REQUEST` | Query/filter/page/limit không hợp lệ; không mở DB session hoặc tạo event. |
| 503 | `SEARCH_UNAVAILABLE` | Chưa bootstrap, thiếu cache/pins/index, nguồn lỗi hoặc metadata DB không khớp candidate/filter. Không partial/fallback CLIP/mock; không event thành công. |
| 500 | `INTERNAL_ERROR` | Output adapter sai contract hoặc lỗi DB/commit; rollback, không báo thành công. |

Kết quả rỗng hợp lệ khác với 503. UI cho retry 503; lỗi 400 cần sửa input.
Retry 500 có thể tạo event mới nếu request trước đã commit nhưng response bị
đứt trên mạng: API không cung cấp idempotency/replay cho search.

Mỗi request HTTP 200 tạo event mới, kể cả đổi trang, retry hoặc trang rỗng.
UUID chỉ được trả sau commit. Event lưu query/filters đã chuẩn hóa, IDs **trang
đang trả**, các version thực tế, page/limit/total và contributions của trang.
Phân trang chạy lại retrieval; không hứa snapshot transaction liên-request.
Metadata tất cả candidate phải tồn tại và khớp filters; không âm thầm bỏ ID.
Response được validate/serialize trước commit. Dependency request đóng session;
rollback khi DB lỗi; shutdown đóng clients sau request đang giữ adapter lock.

## Migration

`0005_search_event_provenance.py` thêm `search_events.retrieval_provenance`
JSONB nullable. Event cũ/CLIP/image giữ `NULL`; không backfill giả provenance.
RRF lưu object `schema_version=text-rrf-event-v1`, `score_type`, `versions`
(đủ hai nguồn), `page`, `limit`, `total`, `results` (ID/score/contributions).
Các cột legacy giữ nguyên ý nghĩa nêu trên.

Từ `backend/`, với DB đích do operator cấu hình:

```powershell
python -m alembic upgrade head
python -m alembic check
```

Migration additive, không đổi data/index. `alembic downgrade 0004` bỏ cột mới
và provenance RRF trong cột đó; chỉ dùng trên DB test hoặc khi đã lưu bằng chứng
cần giữ. Cập nhật schema trước khi chạy backend mới.

## Chuẩn bị input và model trên laptop

Theo [bàn giao C3](issue198-text-rrf-service.md) và
[comment artifacts](https://github.com/Q-Anh2610/SE2026-T03/issues/215#issuecomment-7796071605),
nhận hai ZIP pinned. Không chạy script nằm trong archive.
Từ repo root, dùng output **mới** nằm dưới `data/processed/` (được ignore):

```powershell
python scripts/prepare_rrf_api_inputs.py --inputs-zip <inputs.zip> --storage-zip <storage.zip> --output-root data/processed/issue215-runtime
```

Script kiểm hai ZIP SHA, từng file và frozen bindings trước khi ghi. Nó tạo
`pins/` với 22 raw files và hai thư mục `clip-runtime-qdrant`,
`e5-runtime-qdrant` sao chép riêng. Không mở reference index hoặc ghi đè file có sẵn.
Một số pins lịch sử dùng CRLF, một số dùng LF: script chọn bytes **đúng hash**
từ checkout/Git blob/newline representation, giữ nguyên checkout/frozen artifact.
Không sửa hash/config để vượt kiểm tra.

Cache bắt buộc, chỉ nạp offline khi startup:

| Model | Revision |
|---|---|
| `openai/clip-vit-base-patch32` | `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268` |
| `intfloat/multilingual-e5-small` | `614241f622f53c4eeff9890bdc4f31cfecc418b3` |

Nếu thiếu cache, chuẩn bị riêng qua Hugging Face đúng revision, gồm tokenizer/
processor/config và safetensors. Runtime không tự download hoặc đổi model.

Ví dụ bổ sung cache E5 khi có mạng (chạy bằng Python môi trường backend;
không bật `HF_HUB_OFFLINE` trong shell tải này):

```powershell
python -c "from huggingface_hub import snapshot_download; snapshot_download('intfloat/multilingual-e5-small', revision='614241f622f53c4eeff9890bdc4f31cfecc418b3', allow_patterns=['config.json','model.safetensors','tokenizer.json','tokenizer_config.json','special_tokens_map.json','sentencepiece.bpe.model'])"
```

Nếu dùng `HF_HOME` riêng, dùng cùng giá trị khi tải và chạy API. Sau khi tải,
khởi động API/runner với offline flags để kiểm cache đầy đủ.

Đặt `.env` riêng (đường dẫn tuyệt đối, không commit):

```dotenv
APP_TEXT_SEARCH_SOURCE=service
APP_TEXT_SEARCH_MODE=rrf
APP_TEXT_RRF_REPO_ROOT=C:/path/to/issue215-runtime/pins
APP_TEXT_RRF_FROZEN_CONFIG=C:/path/to/issue215-runtime/pins/evaluation/configs/issue114-w6-retrieval.frozen.json
APP_TEXT_RRF_CLIP_STORAGE=C:/path/to/issue215-runtime/clip-runtime-qdrant
APP_TEXT_RRF_E5_STORAGE=C:/path/to/issue215-runtime/e5-runtime-qdrant
HF_HUB_OFFLINE=1
TRANSFORMERS_OFFLINE=1
```

Các biến HF là biến process: đặt trong shell/container, không đọc qua Settings
`APP_`. DB và image search tiếp tục cấu hình như trước. `APP_...STORAGE` phải trỏ
hai bản sao khác nhau, ngoài các thư mục Qdrant reference đã pin. Một process
cho mỗi cặp storage local; không dùng `--reload`/nhiều workers trên cùng bản sao.

Chạy từ `backend/` sau migration/cache:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`/docs` hiển thị DTO RRF khi chọn đúng mode. Bootstrap nạp mỗi encoder một lần,
warmup hai nguồn, kiểm pins/collection và đóng mọi client nếu lỗi. Thiếu dependency
giữ `/healthz` sống và search trả 503; sau khi sửa cache/config cần restart.

## Kiểm chứng và bàn giao D2

CI nhanh dùng fixtures có nhãn rõ. PostgreSQL tests cần `TEST_DATABASE_URL`
trỏ database **test_*** riêng; không dùng DB demo/shared.

```powershell
python -m pytest tests/unit/test_rrf_api.py tests/integration/test_search_events.py tests/integration/test_text_search_stack.py -q
```

Từ repo root, smoke với weights/index thật:

```powershell
backend/.venv/Scripts/python.exe scripts/verify_rrf_api.py --pins-root data/processed/issue215-runtime/pins --clip-storage data/processed/issue215-runtime/clip-runtime-qdrant --e5-storage data/processed/issue215-runtime/e5-runtime-qdrant --output data/processed/issue215-runtime/http-smoke.json --samples 20
```

Runner chỉ loopback HTTP, model offline, private storage, schema PostgreSQL tạm;
seed 200 rows từ pinned source, migrate/check, thử phân trang/filters/rỗng,
400, DB rollback 500/phục hồi và dependency 503, đối chiếu event sau commit.
Sau cùng đóng server/clients và xóa **schema test do runner tạo**, giữ DB/volumes.
Latency gồm HTTP, validation, audit/retrieval hai nguồn, metadata và event commit;
startup/warmup tách riêng. CPU PyTorch 2 threads, mẫu tuần tự 4 query viết tay,
không dùng held-out để chọn lại config và không coi p95 mẫu nhỏ là SLA.

- **Duy (@nvndy27), D2:** tiếp nhận DTO/OpenAPI/example; dùng `score_type` để
  hiển thị RRF đúng nghĩa, đọc `sources` cho provenance, giữ page-relative rank,
  xử lý 400/503/500 và empty riêng. Không tự áp CLIP threshold cho RRF. Chưa đổi
  default UI trong A3; D2 triển khai tiếp trên nhánh của Frontend.
- **Khuê (@doanminhkhue25):** tiếp nhận tests/migration và report HTTP/DB thật;
  có thể kiểm tích hợp theo runner này. Không cần chạy lại benchmark chất lượng
  hoặc xin xác nhận artifact đã bàn giao đủ chỉ để chốt A3.
- **Chi (@LLC536):** service/frozen pins được dùng nguyên trạng, không sửa module
  retrieval, thuật toán, reference index hoặc cần thêm phiên bản bàn giao.

Review khác tác giả/CI/merge thực hiện theo quy trình repo; D2 hoàn tất không phải
điều kiện nghiệm thu phần A3 đã bàn giao.
