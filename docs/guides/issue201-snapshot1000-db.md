# A5 #201 — DB/API cho snapshot 1.000 asset

## Đầu vào và phạm vi bàn giao

Snapshot `home-interior-1000-v1` của Huyền (#199, PR #213), đúng 1.000 asset,
giữ 354 baseline và bổ sung 646. [Hướng dẫn nhận gói](interior-snapshot-1000-199.md)
và [dataset card](../dataset-card.md) giữ phạm vi sử dụng/attribution nguồn.

| Artifact | SHA-256 |
|---|---|
| ZIP | `909ca80fadfb6082ec09515f26fc267ee0cbc263fc72d940e77ff32b075d02ad` |
| assets.json | `7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73` |
| candidate-ids.txt | `8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64` |

A5 hiện bàn giao PostgreSQL test đã nạp, API list/detail/filter/pagination,
khả năng chạy lại, bảo vệ dữ liệu và hướng dẫn đọc/tái lập. Không tự build index,
đổi DB/index phục vụ, chuyển default, áp C4 sang candidate1000 hoặc đo benchmark.
[Bằng chứng DB/API](../evidence/issue201-snapshot1000-db.md).

## Công cụ và semantics dữ liệu

`scripts/prepare_issue201_db.py` chỉ nhận `TEST_DATABASE_URL` trỏ PostgreSQL
loopback, driver `postgresql+psycopg`, database `test_*`, không query options.
Không fallback `.env` nghiệp vụ. Script:

1. Kiểm ZIP, toàn bộ 1.041 checksum entries, manifest/version/IDs và SourceAdapter;
   bảo đảm chuẩn hóa không làm đổi metadata. Kiểm preview mapping và decode đủ 1.000.
2. Chỉ giải nén các dữ liệu cần dùng, không chạy script trong ZIP; output mới,
   không ghi đè. Giữ byte-identical assets.json, IDs và metadata nguồn.
3. Tạo schema UUID riêng, migrate/check head hiện hành và chuẩn bị offline cache.
4. Chạy **CLI ingestion hiện có + DatabaseWriter hai lần**, có `--offline`.
   Nếu cache thiếu/hỏng, ghi lỗi và không tải lại hoặc ghi asset đó.
5. Read-back qua transaction read-only khác; kiểm đủ IDs/source pairs, metadata,
   protected fields, created_at và chạy lại giống nhau trừ updated_at.
6. Chạy Uvicorn loopback và HTTP thật: 20 pages×50, 1.000 detail, filters AND,
   page vượt phạm vi, 400 validation và 404 missing ID.
7. Tạo role chỉ đọc riêng, kiểm đọc đủ 1.000 và thử UPDATE bị chặn, sau đó rollback.
   Ghi report công khai và file kết nối private. **Giữ schema sau khi script thoát**.

Hai lượt có `skipped=1000` ở **preview** vì tái sử dụng ảnh đã kiểm từ gói;
`database_saved=1000` mỗi lượt. Skipped không có nghĩa bỏ qua ghi metadata DB.
Không truy cập mạng hoặc nạp model/Qdrant.

Theo DatabaseWriter đã có, asset mới nhận `ingestion_status=downloaded` sau
preview hợp lệ; metadata gói vẫn giữ `PENDING`. Đây là chuyển trạng thái có bằng
chứng, không phải thay nội dung nguồn hay gán searchable. Mọi metadata khác giữ
nguyên, gồm null, description/tags rỗng và category nguồn. Model_path/checksum
model/model_version/index_version đều null. Checksum preview nằm trong mapping,
không ghi vào checksum model.

Writer không tự ghi đè asset đã có index_version; giữ model fields/status và
created_at khi cập nhật, phát hiện xung đột ID/source pair. Tests PostgreSQL riêng
kiểm indexed-asset guard, protected fields, lỗi constraint/rollback và batch tiếp tục.
Không tạo probe giả trong schema 1.000 bàn giao.

## Tái lập trên máy khác

Dùng Python môi trường backend, dependencies đã pin. Nhận ZIP #199 đã có;
không cần Chi build xong index hoặc tải model. Cần PostgreSQL test riêng và
quyền tạo schema/role trong PostgreSQL test. Không dùng tài khoản sản phẩm.

Ví dụ **máy mới**, từ repo root, PowerShell; file cấu hình/credential giữ ngoài Git:

```powershell
New-Item -ItemType Directory -Force data/processed/issue201-private | Out-Null
$issue201Password = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
@('POSTGRES_USER=semantic', "POSTGRES_PASSWORD=$issue201Password", 'POSTGRES_DB=test_issue201') |
  Set-Content data/processed/issue201-private/postgres.env -Encoding ascii
docker run -d --name se-issue201-postgres --env-file data/processed/issue201-private/postgres.env -p 127.0.0.1:18702:5432 -v se_issue201_postgres:/var/lib/postgresql/data postgres:17
$env:TEST_DATABASE_URL = "postgresql+psycopg://semantic:$issue201Password@127.0.0.1:18702/test_issue201"
```

Nếu container/volume đã khởi tạo, chỉ start bằng cấu hình/password cũ; không
tạo lại hoặc đổi password để chữa lỗi, không dùng `down -v`. Đợi PostgreSQL ready.
Trên laptop đã chạy lượt A5 này: container là `se-issue201-postgres`, cổng 18702;
khởi động lại bằng `docker start se-issue201-postgres` khi cần đọc/bàn giao.

```powershell
backend/.venv/Scripts/python.exe scripts/prepare_issue201_db.py --zip data/processed/issue199-receipt-20261217/issue199-home-interior-1000-v1.zip --work-root data/processed/issue201-db-new
```

Thay ZIP bằng nơi đã nhận trên máy đó. Work-root phải là thư mục **chưa có**
dưới `data/processed/`. Không dùng thư mục của lượt trước; script không ghi đè.
Cổng API tạm mặc định 18705, đổi `--api-port` nếu bận. API tạm được dừng khi kiểm xong.
Đầu ra:

- `handoff.json`: snapshot/hash, source, schema/revision, counts/mismatch,
  kết quả hai lượt ingestion/API và phần index đang chờ. Không chứa password.
- `package/`: manifest gốc, IDs, mapping, preview đã kiểm, receipt/cache; notice/
  attribution được giữ. Bản ZIP gốc không bị sửa.
- `ingest-1.json`, `ingest-2.json`: kết quả từng asset/attempt/database status.
- `db-assets.json`: export 18 metadata fields đọc lại từ DB, không timestamps;
  phục vụ đối chiếu riêng với manifest/index, ngoài Git.
- `reader.env`: DATABASE_URL của role chỉ đọc; `writer.env`: URL owner schema.
  **Có mật khẩu, không đăng PR/issue, không commit hoặc in vào log công khai.**

Nếu chuẩn bị lỗi, report ghi failed; schema mới có thể còn để điều tra. Chỉ dọn
schema/role UUID thuộc lượt của mình sau khi lưu bằng chứng, không xóa DB/volume
hoặc schema khác. Lượt thành công được giữ để Huyền/Khuê đọc.

## Đọc DB và thử API sau khi chuẩn bị

Trên máy đã chuẩn bị, dùng đường dẫn của lượt thực tế. Để đọc DB bằng SQLAlchemy,
đọc URL từ file private, không đưa password vào tham số terminal hoặc comment:

```powershell
backend/.venv/Scripts/python.exe -c "from pathlib import Path; from sqlalchemy import create_engine,text; url=Path('data/processed/issue201-db-20261218/reader.env').read_text().strip().split('=',1)[1]; e=create_engine(url,hide_parameters=True); c=e.connect(); print(c.execute(text('SELECT current_database(),current_schema(),count(*) FROM assets')).one()); c.close(); e.dispose()"
```

[SQL đối chiếu chỉ đọc](../../scripts/sql/issue201-readonly-reconciliation.sql)
kiểm counts/duplicates/status/versions rồi xuất metadata theo asset_id. Chọn
đúng database/schema trong handoff.json; đừng dùng kết nối baseline200.

Để mở Swagger đọc asset, từ repo root:

```powershell
$env:DATABASE_URL = (Get-Content -Raw data/processed/issue201-db-20261218/reader.env).Trim().Substring(13)
$env:APP_MOCK_API_ENABLED = 'false'
$env:APP_ASSET_LIST_SOURCE = 'database'
$env:APP_TEXT_SEARCH_SOURCE = 'mock'
$env:APP_IMAGE_SEARCH_SOURCE = 'mock'
Push-Location backend
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 18705
Pop-Location
```

Mở `http://127.0.0.1:18705/docs`, thử GET assets/detail. Thư mục private/schema
chỉ dùng trên máy đã tạo; URL localhost không phải kênh DB cho laptop khác.
Khuê có thể tái lập theo lệnh trên trên PostgreSQL test riêng của mình. Nếu chia
sẻ endpoint/credential có chủ đích thì dùng kênh riêng và cấu hình mạng riêng,
không đổi mặc định loopback. Ghi nhận schema mới trong receipt mỗi máy.

Reader không dùng cho search-event/feedback/reindex cần ghi DB. `writer.env`
chỉ dùng cho test/tích hợp có chủ đích sau khi đủ index/reconciliation. Không
coi assets API đọc 1.000 là semantic search đã phục vụ 1.000. Preview trong DB giữ
source URLs; lượt này kiểm file preview local và metadata, không kiểm tải URL ảnh
online hoặc demo UI offline 1.000.

## Bàn giao #205 và phần chờ Chi

**@doanminhkhue25:** phần DB/API đã có report, đủ 1.000 ID, tests và cách dựng/đọc
test DB như trên. Đánh giá quality/latency/E2E chưa chạy trong A5.

**@LLC536, C5 #218 còn cần:** manifests index đã kiểm, candidate IDs/point–asset
mapping, collection, model/index/config versions, hashes và hướng dẫn nhận/mở
private copies trên đúng snapshot/hash trong bảng đầu. Không dùng index200 thay thế.

**@TrinhHuyen05:** SQL/report/export DB đã sẵn sàng. Khi nhận C5, đối chiếu
manifest–DB–Qdrant và ghi IDs thiếu/thừa/trùng, shared metadata lệch, versions
theo vai trò từng hệ. Lưu ý trạng thái DB downloaded và model/index versions null
ở bước A5 là có chủ đích, chưa gán từ index khi chưa có biên bản/tích hợp.

Chỉ sau DB/index và biên bản đối chiếu mới chuyển nguồn phục vụ/đo #205.
Không đòi xác nhận lại artifact #199 không đổi; chỉ xử lý mâu thuẫn cụ thể.
PR/CI/review/merge theo quy trình riêng; chưa đóng #201 từ local DB/API này.
