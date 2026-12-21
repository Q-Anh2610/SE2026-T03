# Field matrix manifest–PostgreSQL–CLIP–E5 — Issue #224

## 1. Mục đích và trạng thái

Ghi rõ cách đối chiếu reference snapshot, PostgreSQL và payload/config
CLIP–E5 cho nhiệm vụ audit chỉ đọc #224 trên home-interior-1000-v1.

Reference đã qua loader và validation đầy đủ: 1.000 record hợp lệ,
không có normalization changes.

CLIP/E5 đã được đọc trên private copy thật. Mỗi index đủ 1.000 record;
các kiểm tra candidate IDs, point-ID mapping, payload versions và
collection config đều passed; metadata mismatches=0.

PostgreSQL đã được restore vào DB test riêng và đọc qua adapter
bằng reader. Receipt xác nhận đúng database/schema/user,
transaction READ ONLY và isolation repeatable read.

So sánh PostgreSQL với reference đã pin đạt đủ 1.000 record:
không phát hiện IDs thiếu/thừa/trùng, source pairs lỗi hoặc metadata
mismatches. Runtime checks passed, exit code 0.

PostgreSQL, CLIP và E5 được kiểm trong các lượt đọc riêng trên cùng
reference đã pin. Các kết quả được tổng hợp trong báo cáo reconciliation;
không coi đây là một lượt đọc đồng thời xuyên các hệ thống.

Chưa xác minh lại vector values/normalization, tái tạo độc lập toàn bộ
passage E5 hoặc kiểm cấu hình phục vụ của toàn bộ stack.

- integrated_audit_performed=false.
- evaluation_gate_open=false.

Kết quả được chuẩn bị để bàn giao cho Đoàn Thị Minh Khuê
(@doanminhkhue25) xem xét gate đối chiếu metadata tại #205;
không tự xác nhận quality/latency/E2E đã sẵn sàng hoặc hoàn thành.

## 2. Reference và bằng chứng

- Snapshot: home-interior-1000-v1.
- Số lượng: 1.000 record.
- Thành phần: 354 baseline + 646 bổ sung.
- Reference không bị chuẩn hóa hoặc sửa để làm khớp đầu ra.

assets.json SHA-256:

`7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73`

candidate-ids.txt SHA-256:

`8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64`

Kết quả reference:

- 1.000 asset IDs và source pairs duy nhất.
- SourceAdapter: 1.000 valid, 0 invalid.
- Không có field errors hoặc normalization changes.
- Exit code của lượt kiểm thành công: 0.

Bằng chứng đọc index:

- Report local: `work/issue224-index-read-8cafb3a6a91e/index-read.json`.
- Private copy: `D:/SE/handoff-issue224/audit-runs/run-6pDpZU/package/`.
- Trạng thái: index_metadata_audit_passed.
- Exit code: 0.
- [JSON bằng chứng index metadata audit](../evidence/issue224-index-metadata-audit.json).

Các kết quả áp dụng cho artifact và private copy của lượt kiểm đã ghi, không tự xác nhận trạng thái service/runtime khác.

## 3. Quy tắc so sánh

- asset_id là khóa ghép và được kiểm riêng.
- Metadata so chính xác kiểu dữ liệu và giá trị.
- Phân biệt missing, null, chuỗi rỗng và list rỗng.
- Giữ thứ tự list; không tự sort hoặc dedup để che sai lệch.
- Không trim, dịch, thay category hoặc chuẩn hóa lại metadata.
- Mọi chuyển đổi kiểu do DB/schema phải được ghi cụ thể và có tests trước khi áp dụng.
- Trường không được lưu phải có N/A kèm lý do và bằng chứng schema; chưa biết không đồng nghĩa N/A.
- Record có asset_id trùng không được tự chọn một bản để so metadata.
- Kiểm source/source_id áp dụng cho candidate records có asset_id duy nhất.
- fields và outside_policy được truyền rõ vào compare_metadata, không dùng mặc định FIELDS của #101.

Chính sách IDs ngoài candidate:

- PostgreSQL dùng chung: outside_policy=report, báo ngoài phạm vi riêng.
- CLIP/E5 index riêng: outside_policy=fail, IDs ngoài candidate làm thất bại.
- Actual asset IDs trùng hoặc không hợp lệ luôn làm thất bại.

## 4. Metadata field matrix

Các đường dẫn payload CLIP/E5 dưới đây đã được kiểm trên private copy. Cột PostgreSQL đã được kiểm trên DB restore thực tế.
Các trường metadata dưới đây được so chính xác kiểu dữ liệu,
giá trị và thứ tự list; asset_id được kiểm riêng làm khóa ghép.

| Trường | Reference | PostgreSQL thực tế | CLIP thực tế | E5 thực tế | Quy tắc/kết quả |
|---|---|---|---|---|---|
| asset_id | asset_id | assets.asset_id | payload.asset_id | payload.asset_id | Khóa ghép; mỗi đầu ra đủ 1.000 IDs duy nhất, không thiếu/thừa/trùng |
| source | source | assets.source | payload.source | payload.source | Chính xác kiểu/giá trị; cả ba đầu ra khớp reference |
| source_id | source_id | assets.source_id | payload.source_id | payload.source_id | Chính xác; source pairs khớp reference, không trùng |
| source_url | source_url | assets.source_url | payload.source_url | payload.source_url | Giữ URL nguồn; cả ba đầu ra khớp reference |
| author | author | assets.author | payload.author | payload.author | Phân biệt missing/null/rỗng; cả ba đầu ra khớp reference |
| license | license | assets.license | payload.license | payload.license | Giữ token nguồn; cả ba đầu ra khớp reference |
| name | name | assets.name | payload.name | payload.name | Không trim/dịch; cả ba đầu ra khớp reference |
| description | description | assets.description | payload.description | payload.description | Phân biệt missing/null/rỗng; cả ba đầu ra khớp reference |
| tags | tags | assets.tags | payload.tags | payload.tags | Giữ kiểu và thứ tự list; cả ba đầu ra khớp reference |
| category | category | assets.category | payload.category | payload.category | Giữ category nguồn; cả ba đầu ra khớp reference |
| thumbnail_path | thumbnail_path | assets.thumbnail_path | payload.thumbnail_path | payload.thumbnail_path | Giữ URL/giá trị nguồn; cả ba đầu ra khớp reference |
| model_path | model_path | assets.model_path | payload.model_path | payload.model_path | Cả ba đầu ra khớp giá trị null của reference |
| formats | formats | assets.formats | payload.formats | payload.formats | Giữ kiểu và thứ tự list; cả ba đầu ra khớp reference |
| face_count | face_count | assets.face_count | payload.face_count | payload.face_count | Phân biệt int/bool/float; cả ba đầu ra khớp reference |
| checksum | checksum | assets.checksum | payload.checksum | payload.checksum | Cả ba đầu ra khớp null của reference; không thay bằng preview hash |

PostgreSQL, CLIP và E5 được kiểm trong các lượt đọc riêng trên cùng
reference đã pin. Mỗi đầu ra đủ 1.000 record, metadata mismatches=0.

ingestion_status, model_version và index_version được trình bày
riêng tại phần runtime fields; không suy ra chúng từ bảng này.

Kết quả metadata comparison:

- CLIP: 1.000 records, metadata mismatches=0.
- E5: 1.000 records, metadata mismatches=0.

Việc metadata khớp không tự xác nhận nội dung nguồn chính xác hoặc các quyền sử dụng pháp lý.

## 5. Runtime fields và provenance payload

| Nội dung | PostgreSQL thực tế | CLIP/E5 thực tế | Chính sách/kết quả |
|---|---|---|---|
| ingestion_status | assets.ingestion_status=downloaded; runtime check passed | payload.ingestion_status=PENDING; khớp reference | Reference giữ PENDING; DB chuyển downloaded theo bàn giao #201. Không sửa giá trị để ép các đầu ra bằng nhau |
| model_version | assets.model_version=null; khớp reference | payload.model_version khớp model_id@model_revision của từng profile | DB kiểm theo reference và bàn giao #201; index kiểm riêng theo manifest |
| index_version | assets.index_version=null; khớp reference | payload.index_version khớp index_version của từng profile | Không yêu cầu versions của DB, CLIP và E5 bằng nhau |
| _index | Không thuộc các trường DB được đối chiếu | payload._index khớp index_config cộng distance | Kiểm riêng theo manifest từng profile; đã passed |
| _corpus | Không thuộc các trường DB được đối chiếu | E5 payload._corpus khớp corpus hash, corpus manifest hash và recipe | Đã kiểm provenance/hash; chưa tái tạo độc lập toàn bộ passage E5 |
| searchable nếu có | Chưa kiểm riêng | Chưa kiểm riêng | Không suy ra trạng thái searchable hoặc cấu hình phục vụ từ kết quả metadata |
| created_at/updated_at nếu có | Không thuộc phép so metadata nguồn | Không thuộc phép so metadata nguồn | Không ép bằng reference; thời điểm đọc được ghi riêng trong receipt |

PostgreSQL runtime checks đã passed: ingestion_status=downloaded;
model_path, checksum, model_version và index_version đều null.

Reference ingestion_status=PENDING được giữ nguyên. CLIP/E5 khớp
trạng thái reference trong lượt kiểm payload; điều này không xác nhận
trạng thái phục vụ của API hoặc toàn bộ hệ thống.

CLIP/E5 model_version và index_version được kiểm riêng theo manifests.
Không yêu cầu hai profile có cùng model/index versions hoặc bằng
versions null của PostgreSQL.

Các kết quả đến từ các lượt đọc riêng trên cùng reference đã pin.
Chưa xác minh lại vector normalization hoặc chạy quality/latency/E2E.
evaluation_gate_open=false.

## 6. Profile và collection config đã kiểm

| Thuộc tính | CLIP | E5 |
|---|---|---|
| Collection | issue218_home_interior_1000_clip_v1 | issue218_home_interior_1000_e5_v1 |
| Named vector | clip_6f3a271647617274 | e5_5eff72d6a9d2bbb5 |
| Dimension thực tế | 512 | 384 |
| Distance thực tế | Cosine | Cosine |
| Index version | issue218-home-interior-1000-v1-clip-v1 | issue218-home-interior-1000-v1-e5-v1 |
| Exact point count | 1000 | 1000 |
| Payload records đã đọc | 1000 | 1000 |
| Vector config check | passed | passed |
| Payload versions check | passed | passed |

### CLIP

- Model ID: openai/clip-vit-base-patch32.
- Model revision: 3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268.
- Preprocessing version: clip-slow-processor-rgb-l2-v1.
- Index manifest SHA-256: `8f14d72383ca0d390664be93d5d2ef19c31cb74749ec9b6b63636c96e30120cd`.

### E5

- Model ID: intfloat/multilingual-e5-small.
- Model revision: 614241f622f53c4eeff9890bdc4f31cfecc418b3.
- Preprocessing version: e5-fast-right-truncate512-mask-mean-fp32-l2-v1.
- Index manifest SHA-256: `1d61cdb9f0333b6ea895ed57ed6e80ff20f8cb96d3d774e2957ace0e44fcaca5`.

Dataset binding trong index_config:

`home-interior-1000-v1-sha256:7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73`

Normalization L2 là thông tin khai báo trong manifests/config. Lượt đọc của #224 dùng with_vectors=false, chưa xác minh giá trị vector, tính hữu hạn hoặc norm.

Manifests nguồn được lưu nguyên bytes:

- [CLIP](../evidence/issue224-provenance/clip-index-manifest.json).
- [E5](../evidence/issue224-provenance/e5-index-manifest.json).

## 7. Point-ID mapping và candidate IDs

- File nguồn mapping: inputs/point-id-map.json trong từng profile.
- Cấu trúc: list các object có asset_id và point_id.
- Recipe: uuid5(NAMESPACE_URL, 'ai04/asset/{asset_id}').

Đã kiểm:

- Mapping file khớp tập reference và công thức UUID5.
- Point IDs thực tế khớp asset_id theo mapping.
- Mỗi index có đúng 1.000 candidate IDs.
- Candidate-ID check và point-ID mapping check đều passed.

Không dùng point-ID recipe candidate200 bằng suy đoán. Công thức hiện tại được kiểm theo artifact #218 và points thực tế.

## 8. Ready records, preview và E5 corpus

### Ready metadata

inputs/ready.json gồm image_path, checksum và metadata.

Đã đối chiếu metadata trong ready records với reference trước khi mở storage. Metadata ready khớp reference.

- checksum cấp ready record là checksum preview.
- metadata.checksum là checksum model và vẫn null theo nguồn.
- image_path là đường dẫn ảnh input, không tự thay model_path hoặc thumbnail_path.

Lượt kiểm toàn gói xác minh bytes các file được liệt kê trong checksum; không ghi thành một lượt decode preview mới.

### E5 corpus provenance

- Recipe: e5-metadata-passage-v1-draft.
- Corpus SHA-256: `0ce74bd0b75d7b83c8e2206e95d2566dc2eb3bc8b6b29d8bf4a0c7e96c7502da`.
- Corpus manifest SHA-256: `91ec7eda4671311a6d136597728ae44f8edd664c98dda13acd593c2e44a13bd9`.
- prefix_in_corpus=false.
- Corpus manifest khai báo 1.000 asset và 1.000 passage không rỗng.

Đã kiểm các liên kết source hash, candidate IDs hash, asset IDs, counts, recipe và corpus hash theo manifests/input files. Payload E5 _corpus khớp các giá trị provenance kỳ vọng.

Chưa tái tạo toàn bộ passage để so nội dung. Kiểm hash/provenance không đồng nghĩa đã chạy lại exporter hoặc encoder.

config-draft.json là kế hoạch chuẩn bị lịch sử; không dùng các cờ chưa build trong đó thay index manifests/build receipts sau thực thi.

## 9. Bảo toàn nguồn và private copy

- Bản nhận gốc: `D:/SE/handoff-issue224/received/index-receipt-Zjck5T/extracted/`.
- Private copy đã dùng: `D:/SE/handoff-issue224/audit-runs/run-6pDpZU/package/`.
- Inventory/hash toàn bộ file bản nhận gốc giữ nguyên trước–sau lượt đọc.
- Private copy ghi nhận thay đổi clip/qdrant/.lock và e5/qdrant/.lock.
- Adapter đóng client sau khi đọc.
- Không gọi upsert, delete, rebuild, encoder hoặc retrieval trong lượt kiểm.

Không coi toàn bộ storage private copy bất biến. File phụ thay đổi trên bản sao được ghi riêng với tính toàn vẹn của bản nhận gốc.

Lượt private copy cũ bị blocked do inventory có thêm .lock được giữ nguyên bằng chứng; không xóa lock hoặc bỏ guard để ép chạy.

Đã đọc lại CLIP/E5 trên private copy mới và ghi timestamp UTC:

| Profile | Bắt đầu đọc UTC | Kết thúc đọc UTC |
|---|---|---|
| CLIP | 2026-12-20T13:18:23.252765+00:00 | 2026-12-20T13:18:23.446215+00:00 |
| E5 | 2026-12-20T13:18:23.467923+00:00 | 2026-12-20T13:18:23.602944+00:00 |

Report mới:
work/issue224-index-read-99b88ed21d3b/index-read.json

Cả hai profile đủ 1.000 record, metadata mismatches=0;
mapping/config/payload versions/candidate IDs đều passed,
exit code 0. Hashes gói nguồn trước–sau không đổi.

Timestamp bao phủ lời gọi adapter, gồm mở/đọc/đóng client;
thời điểm hoàn tất metadata comparison được ghi riêng.

Report cũ không có timestamp được giữ làm bằng chứng lịch sử.
Kết quả PostgreSQL vẫn là lượt đọc ngày 19/12/2026;
không tuyên bố DB và index được đọc đồng thời hoặc xác nhận
trạng thái hiện tại của hệ thống đang phục vụ.

## 10. PostgreSQL đã kiểm trên máy nhận

### Nguồn bàn giao

- Người bàn giao: Vũ Nguyễn Quỳnh Anh (@Q-Anh2610), tại #201.
- Source DB/API theo bàn giao: PR #226, commit d064174.
- Snapshot: home-interior-1000-v1.
- Migration revision: 0005, đã kiểm bằng SQL trên DB nhận.
- PostgreSQL nguồn theo backup receipt: 17.9.
- PostgreSQL thực tế trên máy nhận:
  17.12 (Debian 17.12-1.pgdg13+1).

### Target và chế độ đọc

- Host/port: 127.0.0.1:18712.
- Database: test_issue201_received.
- Schema: issue201_ffe8ad5b9fb44355bdbd118678e0cc96.
- Table: assets.
- Reader: issue201_reader_ebdeef70ffd9.
- Transaction: READ ONLY.
- Isolation: repeatable read.
- Adapter max_rows=1000.
- outside_policy=fail vì đây là DB test riêng cho snapshot.
- Không ghi credentials vào báo cáo.

### Kết quả đã kiểm

- SQL: counts, unique asset IDs và unique source pairs đều 1.000;
  các truy vấn duplicate trả 0 hàng; exit code 0.
- Adapter đọc đủ 1.000 record; receipt_verified=true.
- Metadata comparison passed.
- IDs thiếu/thừa/trùng: 0.
- Invalid records và invalid/duplicate source pairs: 0.
- Records bị bỏ qua vì ID trùng: 0.
- Metadata mismatches: 0.
- Runtime checks passed theo mục 5.
- Adapter exit code 0.

Thời gian đọc UTC:
- Bắt đầu: 2026-12-19T16:59:03.095517+00:00.
- Đọc xong: 2026-12-19T16:59:03.219093+00:00.

### Bằng chứng

SQL và log:

`D:/SE/handoff-issue224/audit-runs/postgres-read-a4cd1e9a71bc497a8e27f219015801d2/`

Adapter report:

`work/issue224-postgres-adapter-d53f40dae2794fea891ead8661d2ff06/postgres-read.json`

Receipt cấp adapter giữ candidate_reconciliation=not_run vì adapter
chỉ đọc dữ liệu. Kết quả so sánh được ghi riêng tại comparison và
runtime_check trong cùng report. Không sửa receipt lịch sử.

Kết quả áp dụng cho DB restore và thời điểm đọc đã ghi, không tự
xác nhận một DB phục vụ khác hoặc trạng thái đồng thời với Qdrant.

Receipt và bằng chứng liên kết PostgreSQL:

- [Backup receipt #201](../evidence/issue224-provenance/issue201-backup-receipt.json).
- [Bản ghi restore máy nhận](../evidence/issue224-provenance/receiver-restore-record.json).
- [PostgreSQL read/comparison](../evidence/issue224-provenance/postgres-read.json).

Bản ghi restore máy nhận được lập hồi tố, phân biệt với receipt máy
xuất. Không có log pg_restore gốc hoặc timestamp restore chính xác.

## 11. Giới hạn kết luận

Các lượt kiểm riêng xác nhận PostgreSQL và metadata/config CLIP/E5
trên các bản nhận đã kiểm phù hợp với cùng reference đã pin.

Mỗi đầu ra đủ 1.000 record; không phát hiện IDs thiếu/thừa/trùng,
source pairs lỗi hoặc metadata mismatches trong phạm vi so sánh.
Runtime fields được kiểm theo chính sách riêng tại mục 5,
không yêu cầu mọi giá trị giữa DB và index bằng nhau.

Các kết quả được tổng hợp từ các lượt đọc riêng, không phải một
lượt đọc đồng thời xuyên PostgreSQL và Qdrant.

Chưa xác nhận:

- Một lượt audit tích hợp đồng thời manifest–PostgreSQL–CLIP–E5.
- Vector values, tính hữu hạn hoặc normalization được #224 kiểm lại.
- Toàn bộ passage E5 được tái tạo độc lập và so nội dung.
- DB nghiệp vụ đồng bộ hoặc runtime mặc định đã đổi.
- Cấu hình phục vụ thực tế của API/retrieval dùng đúng các artifacts đã kiểm.
- Quality, latency hoặc E2E của snapshot mới đạt.

Các report nguồn giữ nguyên trạng thái và phạm vi của từng lượt kiểm.

- integrated_audit_performed=false.
- evaluation_gate_open=false.

Kết quả đối chiếu metadata được bàn giao để xem xét gate dữ liệu
tại #205; không tự mở toàn bộ gate đánh giá hoặc thay thế benchmark.

## 12. Phối hợp và tài liệu

- Trịnh Thị Thu Huyền (@TrinhHuyen05): thực hiện audit và tổng hợp field matrix #224.
- Vũ Nguyễn Quỳnh Anh (@Q-Anh2610): schema, metadata và đầu vào PostgreSQL #201.
- Lê Thị Linh Chi (@LLC536): manifests, payload/config và đầu vào index #218.
- Đoàn Thị Minh Khuê (@doanminhkhue25): tiếp nhận biên bản reconciliation cho #205.

Tài liệu:

- [Contract chính](snapshot-1000-reconciliation-224.md).
- [Báo cáo chuẩn bị](../reports/issue224/preparation.md).
- [Index metadata audit JSON](../evidence/issue224-index-metadata-audit.json).
- [Bàn giao index #218](https://github.com/Q-Anh2610/SE2026-T03/issues/218#issuecomment-7845764658).