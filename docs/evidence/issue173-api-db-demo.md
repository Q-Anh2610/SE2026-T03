# Chuẩn bị demo API/DB W8 — Issue #173

## Kết quả kỹ thuật ngày 08/12/2026

Codex chuẩn bị môi trường và thực hiện walkthrough HTTP tự động hỗ trợ phần
API/DB của Vũ Nguyễn Quỳnh Anh. Phần kết quả kỹ thuật ban đầu bên dưới do
Codex chạy. Quỳnh Anh sau đó báo đã trực tiếp thực hiện các bước Swagger/SQL;
xem mục bổ sung thao tác bên dưới. Người xem/người nhận chưa được ghi nhận,
không coi bản ghi thao tác là xác nhận nghiệm thu của reviewer.

- Source `b0e17b0b5ab25b135fd44497057da05d3f5d29e9`, checkout sạch khi chuẩn bị
  và chạy; nhánh `docs/173-api-db-demo`. Tài liệu được viết sau lượt kiểm.
- Thời điểm report: `2026-12-08T06:31:13.404226+00:00` (13:31 Asia/Bangkok).
- Windows, Python backend venv, torch 2.8.0+cpu, transformers 4.57.1; cache CLIP
  revision `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268` được dùng lại offline.
- Project Compose riêng `issue173-demo-20261208`: PostgreSQL 17 tại loopback
  18532, Qdrant 1.15.1 tại 18533. FastAPI/Uvicorn chạy trên host tại 18535,
  không chạy frontend/nginx trong lượt này. Không kiểm Docker build mới.
- DB riêng `test_issue149_173_demo_20261208`; migration `0001 → 0004` và
  Alembic check đều đạt. Không sửa `.env` ở gốc hoặc DB/project môn cũ.
- Tái sử dụng source/200 preview local từ lượt reindex #138; đối chiếu đủ
  metadata, SHA-256 và decode 200 ảnh, encode mới 200/200, failed=skipped=0.
  Collection/index demo mới, không mở Qdrant local storage/reference cũ.

## Đầu vào và provenance

Source JSON giữ nguyên SHA-256
`9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd` của
`home-interior-clear-200-v3`. Không dùng snapshot 354 hoặc sample 5.

Ready cũ có trường `checksum`, SHA-256
`48e3a2019883e5980dfc7b9bf8f40e14c09dc5b98a8e969fedbd2ef804e2ae33`.
Lượt này tạo **bản sao ready mới** với trường `preview_sha256` để dùng cùng
contract ảnh hiện hành; hash mới
`85aefb10a26ccb81b514a10bef227a717664e15db975a73922a4074f8ce38b87`.
Metadata, IDs và bytes preview không đổi. Kiểm trước/sau 202 file nguồn
(source, ready và 200 preview) khớp raw bytes. Không ghi ngược manifest cũ,
không nhận hash ready mới là hash ready/binding đã dùng tại #169.

Versions thực tế và collection riêng được lưu trong
[evidence JSON](issue173-api-db-demo.json). Ảnh query là một preview đã index,
chỉ dùng demo chức năng, không chứng minh chất lượng retrieval.

## Coverage và kết quả

| Phần kiểm | Kết quả |
|---|---|
| Health, runtime OpenAPI, danh sách PostgreSQL | 3 HTTP 200; OpenAPI quảng bá live schemas, assets mock=false/total=200 |
| Text: trang 1/2, filters AND, empty | 4 HTTP 200; trang không trùng IDs, filters đúng, empty vẫn có event |
| Chi tiết | HTTP 200, metadata trùng asset trong kết quả text |
| Image: thường, filters AND, empty | 3 HTTP 200; query là SHA-256 bytes ảnh, versions đúng manifest |
| Feedback true/false trên cả text và image | 4 HTTP 201; mock=false, storage=postgresql, receipts hợp lệ |
| Limit=0, ảnh hỏng, feedback asset ngoài trang | 3 HTTP 400; lần lượt INVALID_REQUEST, INVALID_IMAGE, EVENT_ASSET_MISMATCH |
| Detail ID không tồn tại | HTTP 404 |
| Kết nối PostgreSQL mới, NullPool, READ ONLY | 7 events/4 feedback khớp query/type/filters/result IDs/versions/relevance; lỗi không tăng số events/feedback |
| Qdrant | 200 points, ID set bằng source, config và payload versions khớp index demo |
| Bảo toàn input | 202 file nguồn trước/sau không đổi |

Tổng **19 HTTP checks đạt**, script verification exit 0. Không phải 19 pytest
hoặc UI E2E; không cộng với các lượt 20/20 của Huyền/Khuê tại #169.
DB ngay sau lượt này có 200 assets, 7 search_events, 4 feedbacks. Thao tác demo
thủ công sau đó sẽ tạo thêm events/feedback theo append semantics.

Lệnh thực sự chạy tại repo root (runner local nằm ngoài Git):

```powershell
rtk proxy backend/.venv/Scripts/python.exe -X utf8 -B data/processed/issue173/demo-20261208/run_demo.py prepare
rtk proxy backend/.venv/Scripts/python.exe -X utf8 -B data/processed/issue173/demo-20261208/run_demo.py start
rtk proxy backend/.venv/Scripts/python.exe -X utf8 -B data/processed/issue173/demo-20261208/run_demo.py verify
```

Ba lệnh đều exit 0. `prepare` chỉ dùng một lần trên DB/output mới và từ chối
ghi đè lượt đã có. Runner chỉ điều phối modules hiện có, không sửa runtime,
schema, dependency hoặc thuật toán. Raw observations, snapshots, logs và cấu
hình local giữ ở `data/processed/issue173/demo-20261208/` (đã ignore); không
commit credentials, weights, previews, index hoặc raw output.

## Kịch bản Quỳnh Anh trực tiếp trình bày

Môi trường đã được để chạy sau verification. Mở
<http://127.0.0.1:18535/docs>. Khi máy/Docker đã dừng hoặc reboot, cần khởi
động lại đúng project và Uvicorn; URL này chỉ phục vụ local trên máy chuẩn bị.

1. Giới thiệu FastAPI → retrieval CLIP/Qdrant → metadata PostgreSQL → commit
   search event → response; feedback là bản ghi PostgreSQL riêng.
2. Gọi `GET /healthz` và `GET /api/v1/assets?limit=3`, chỉ ra HTTP 200,
   `mock=false` của assets. Health không thay kiểm search dependency.
3. `POST /api/v1/search/text`: body bên dưới; chỉ ra event/query IDs, versions,
   pagination, score cosine và metadata. Copy event ID và asset ID của trang.
4. Gọi detail bằng asset ID vừa nhận; thử page=2 và một category/license lấy
   đúng từ kết quả. Dùng category `__issue173_empty__` để minh họa empty.
5. `POST /api/v1/search/image`: chọn ảnh trong thư mục inputs/previews của
   lượt local; filters `{}`, page=1, limit=3. Chỉ ra query hash và image event.
6. Với event text và image vừa nhận, gửi feedback `relevance=true` rồi `false`;
   đối chiếu HTTP 201, feedback IDs và `storage=postgresql`.
7. Mở kết nối SQL mới bằng lệnh dưới; thay IDs trong SELECT bằng IDs vừa demo,
   đối chiếu query/filters/versions/result IDs, asset và relevance.
8. Gửi text limit=0, xem HTTP 400/INVALID_REQUEST. Giải thích validation,
   commit trước success, rollback/session cleanup theo implementation/tests
   đã review; lượt demo này không tiêm lỗi DB hoặc đo lại rollback.

```json
{"query":"wooden chair","filters":{},"page":1,"limit":3}
```

Kết nối DB demo từ repo root (không đưa password lên command line):

```powershell
rtk proxy docker compose --env-file data/processed/issue173/demo-20261208/.env.demo -p issue173-demo-20261208 -f docker-compose.yml exec postgres psql -U issue173 -d test_issue149_173_demo_20261208
```

Ví dụ SQL dùng IDs của lượt Codex đã kiểm (đổi thành IDs mới nếu trình bày mới):

```sql
BEGIN READ ONLY;
SELECT search_event_id, query_type, query_text, query_image_ref,
       filters, result_asset_ids, model_version, index_version,
       config_version, dataset_snapshot
FROM search_events
WHERE search_event_id IN (
  '2e1fe03c-5cf1-4f9d-9baa-b66c058fa859',
  '6e947719-c738-462f-80b7-3a161406ccef'
);
SELECT feedback_id, search_event_id, asset_id, relevance, created_at
FROM feedbacks
WHERE search_event_id IN (
  '2e1fe03c-5cf1-4f9d-9baa-b66c058fa859',
  '6e947719-c738-462f-80b7-3a161406ccef'
)
ORDER BY created_at;
COMMIT;
```

Sau trình bày, bổ sung ngày/người thao tác, người nhận nếu có, kết quả/IDs
thực tế và link ảnh/video hoặc biên bản nhỏ tại #173. Không bắt buộc video
nếu đã có bản ghi bàn giao đủ rõ và được người nhận xác nhận.

## Bổ sung thao tác trực tiếp của Quỳnh Anh — 08/12/2026

Quỳnh Anh báo đã thực hiện tất cả các bước hướng dẫn trên Swagger/PostgreSQL
và kết quả đều đạt; gửi lại output `psql` cho hai search events, bốn feedback
và `COMMIT`. Môi trường/index demo do Codex chuẩn bị; các thao tác lần này do
Quỳnh Anh thực hiện theo hướng dẫn. Chưa có thông tin người xem, buổi trình
bày có người chứng kiến hoặc xác nhận tiếp nhận; không tự ghi những phần đó.

Codex kiểm lại hai events và bốn feedback từ **kết nối PostgreSQL vật lý mới**,
NullPool và `SET TRANSACTION READ ONLY`; xác nhận READ ONLY=on. Không tạo
request search/feedback, ghi DB, chạy model hoặc E2E mới trong lần đối chiếu.
[JSON bản ghi thao tác và đối chiếu](issue173-manual-demo.json) giữ nguồn user
báo cáo và phạm vi kiểm độc lập riêng với [walkthrough tự động](issue173-api-db-demo.json).

| Loại | Event ID | Query / asset đầu trang |
|---|---|---|
| Text | `8a8b3eb5-e3ca-4f10-8dfe-8682999e9b6f` | `wooden chair`; `objaverse_a0fa677edd6a417f869d7dcf224484c4` |
| Image | `425e2b91-0c29-46ed-925b-0a454689f5f5` | SHA-256 ảnh `12d077e8…aea46b`; `objaverse_2ba64b0c024e4661b4a896de0422e9be` |

| Event | Relevance | Feedback ID | Thời điểm DB (UTC) |
|---|---|---|---|
| Text | true | `1ae1ef24-809d-4234-ae0d-6f158af334e1` | 06:58:07.086690 |
| Text | false | `eafeac9b-2b14-42c3-a11c-a29d2a468bf7` | 06:59:02.584872 |
| Image | true | `85babaf5-8a42-455b-8c85-c533b7bf8f37` | 07:00:36.119041 |
| Image | false | `dfd0c665-ee2d-4b58-b0b8-3005e7c4f377` | 07:01:01.104863 |

Các feedback trên được lưu khoảng **13:58–14:01 Asia/Bangkok**; không dùng
khoảng này làm thời gian bắt đầu/kết thúc toàn buổi demo. Cả hai events có
filters `{}` và ba result IDs; feedback thuộc đúng asset đầu trang, relevance
khớp. Model/index/config/dataset, query text và query image hash khớp manifest
demo mới. Bản ghi không nhận bốn feedback này là bốn feedback cũ của lượt Codex.

Các bước health/list/detail/pagination/filter/empty/validation thành công theo
lời Quỳnh Anh; output HTTP/ảnh màn hình của lượt thủ công chưa được gửi kèm.
Phần được kiểm lại độc lập lần này chỉ là hai events/bốn feedback đã cung cấp,
không suy toàn bộ DB hoặc một suite E2E mới đã được audit. Các số 7 events/4
feedback ở bảng kỹ thuật phía trên chỉ thuộc snapshot lượt tự động ban đầu.

## Trạng thái bàn giao và giới hạn

- [x] Chuẩn bị môi trường riêng và walkthrough API/DB tự động đạt.
- [x] Có report, source/inputs/versions và snapshot đối chiếu persistence.
- [x] Quỳnh Anh báo trực tiếp thao tác demo theo hướng dẫn; có output SQL và
      đối chiếu DB độc lập cho hai events/bốn feedback.
- [ ] Reviewer/người nhận xác nhận tiếp nhận demo; chưa ghi nhận người xem
      hoặc buổi trình bày có người chứng kiến.
- [ ] Tiếp nhận đầy đủ xác nhận đóng góp W8 của nhóm theo #173.
- [ ] PR bổ sung được review/CI và tích hợp. Nhánh tài liệu đã push; trạng thái
      Draft/Ready, số PR và checks mới theo dõi trên GitHub riêng.

Không có blocker kỹ thuật trong phạm vi vừa chạy. Không chạy frontend/nginx,
full UI E2E, benchmark, SLA/cold-start, main hoặc release/tag. Không thay bằng
chứng readiness #169/#170/#174; source candidate và SHA công bố tài liệu sau
này phải được phân biệt. Không tự đóng #173 hoặc đánh dấu cả M7 hoàn thành.
