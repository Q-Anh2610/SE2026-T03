# Contract audit manifest–PostgreSQL–Qdrant — Issue #224

## 1. Mục tiêu và trạng thái

Đối chiếu chỉ đọc manifest, PostgreSQL và payload/config CLIP–E5 trên snapshot home-interior-1000-v1 trước khi bàn giao biên bản reconciliation cho #205.

Người thực hiện: Trịnh Thị Thu Huyền (@TrinhHuyen05).

Phối hợp:

- Vũ Nguyễn Quỳnh Anh (@Q-Anh2610): PostgreSQL và bàn giao #201.
- Lê Thị Linh Chi (@LLC536): CLIP/E5 index và bàn giao #218.
- Đoàn Thị Minh Khuê (@doanminhkhue25): tiếp nhận kết quả cho đánh giá #205.

Trạng thái: đã có kết quả đọc thực tế PostgreSQL và private copies
CLIP/E5, cùng reference đã pin. Các comparison metadata đều đạt.

Đang hoàn thiện liên kết receipt/manifests và kết luận reconciliation
liên nguồn theo phản hồi #205. Các giới hạn timestamp/log được ghi
rõ trong báo cáo; chưa tự mở gate đánh giá.

[Báo cáo reconciliation](../reports/issue224/reconciliation.md).

Kết quả baseline không xác nhận đã audit PostgreSQL hoặc index thật.

### Baseline công cụ audit #101

- Nhánh tại thời điểm chạy: `develop`.
- Python: `3.13.17`.
- pytest: `9.1.1`.
- Bộ tests: `backend/tests/unit/ingestion/test_metadata_audit.py`.
- Kết quả: 37 passed trong 1,97 giây, exit code 0.
- Evidence local: `work/issue224-baseline-gcxsxv/`.
- Log: `metadata-audit-baseline.log`.
- JUnit XML: `results.xml`.
- Exit code lưu tại: `exit-code.txt`.
- Source SHA baseline: `906b9deb991ae64ddc212133f7b802a60bb19881`.
- psycopg: `3.3.6`.
- qdrant-client: `1.15.1`.

Đây là unit tests dùng fixtures/mocks cho công cụ #101; chưa phải audit tích hợp PostgreSQL/Qdrant trên snapshot 1.000 asset.

### Kiểm chứng reference candidate1000

- Loader kiểm đúng 1.000 record, 1.000 asset IDs và 1.000 cặp source/source_id duy nhất.
- assets.json và candidate-ids.txt khớp hashes đã pin.
- Validation toàn bộ 18 trường bằng SourceAdapter: 1.000 valid, 0 invalid.
- Không có field errors hoặc normalization changes.
- Exit code của lượt chạy thành công: 0.
- Helper chạy từ repository root với PYTHONPATH=.
- Lượt đầu thiếu đường dẫn import backend bị lỗi; log lỗi được giữ riêng, không thay bằng kết quả thành công.
- PostgreSQL và Qdrant chưa chạy; kết quả này chỉ xác nhận reference offline.

### Regression sau bổ sung loader và metadata comparison

- Suite: `backend/tests/unit/ingestion`.
- Kết quả: 287 passed trong 9,56 giây, exit code 0.
- Log: `pytest.log`.
- JUnit XML: `results.xml`.
- Exit code lưu tại: `exit-code.txt`.
- Thư mục bằng chứng: d/SE/SE2026-T03/work/issue224-ingestion-regression-I3wlL5

Đây là regression unit tests offline; không xác nhận PostgreSQL hoặc Qdrant thật đã được audit.

## 2. Reference snapshot

- Version: home-interior-1000-v1.
- Số lượng kỳ vọng: 1.000 asset.
- Thành phần: 354 baseline + 646 bổ sung.
- Nguồn bàn giao: #199, PR #213.
- assets.json SHA-256: `7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73`.
- candidate-ids.txt SHA-256: `8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64`.
- ZIP SHA-256: `909ca80fadfb6082ec09515f26fc267ee0cbc263fc72d940e77ff32b075d02ad`.

Giữ nguyên manifest, metadata và bằng chứng nguồn. Kiểm hash trước khi dùng; không sửa hash tham chiếu để chấp nhận input khác.

## 3. Đầu vào phải nhận trước audit tích hợp

### PostgreSQL — #201

- Database/schema test và phương thức kết nối đọc.
- Source SHA, migration revision và báo cáo nạp.
- Snapshot/version/hash đã nạp.
- Phạm vi DB: riêng candidate1000 hay dùng chung.
- Quy tắc chuyển đổi metadata/trạng thái nếu có.
- Thông tin lifecycle để môi trường còn tồn tại trong lúc audit.

Không đăng credentials vào issue, source hoặc report.

### CLIP/E5 — #218

- Config/index manifests và checksum đã bàn giao.
- Collection, named vector và storage/service tương ứng.
- Model ID/revision, index version, dimension, distance và normalization.
- Point-ID mapping và payload schema.
- Candidate IDs, ready-record manifests, corpus recipe/hash và provenance.
- Hướng dẫn tạo private copy, mở và đóng client.

Không điền tên collection/version bằng suy đoán hoặc dùng pins candidate200.

## 4. Quy tắc IDs và counts

Reference là 1.000 IDs từ assets.json và candidate-ids.txt đã kiểm hash.

Kiểm riêng manifest, PostgreSQL, CLIP và E5:

- IDs hợp lệ và duy nhất.
- Cặp source/source_id duy nhất trong phạm vi candidate.
- IDs thiếu, ngoài phạm vi và trùng.
- Point-ID → asset_id khớp mapping được bàn giao.
- Số point thực tế, số payload đọc được và số candidate IDs khớp.

DB dùng chung có asset ngoài candidate1000 thì báo ngoài phạm vi riêng. Không tự yêu cầu toàn bộ DB chỉ có 1.000 record.

Index riêng candidate1000 phải đủ 1.000 candidate IDs; IDs ngoài tập hoặc point trùng/mapping lỗi là sai lệch cần xử lý.

## 5. Metadata comparison

Các trường metadata gốc dự kiến đối chiếu:

source, source_id, source_url, author, license, name, description, tags, category, thumbnail_path, formats và face_count.

asset_id là khóa ghép và được kiểm riêng.

- Phân biệt missing, null, chuỗi rỗng và list rỗng.
- So sánh kiểu dữ liệu và giá trị; giữ thứ tự list trừ khi contract đầu ra có quy tắc khác được ghi rõ.
- Không tự trim, dịch, gộp hoặc thay metadata để che sai lệch.
- Category nguồn không được thay bằng reviewed_category_vi.
- Trường không được payload lưu phải ghi N/A theo payload schema được xác nhận; không âm thầm bỏ qua.
- Mọi chuyển đổi kiểu do DB hoặc serialization phải có quy tắc cụ thể và tests trước khi áp dụng.

model_path và checksum được kiểm theo field matrix cuối sau khi nhận schema; checksum model không được đồng nhất với checksum preview.

created_at, updated_at và các trường vận hành không được so trực tiếp như metadata nguồn. ingestion_status, searchable, model_version và index_version được kiểm theo contract đầu ra thực tế.

Trước audit tích hợp cần hoàn thiện field matrix cho PostgreSQL, CLIP và E5: trường có lưu, đường dẫn trong payload, quy tắc so sánh và lý do N/A nếu có.

Hàm compare_metadata yêu cầu truyền fields và outside_policy rõ ràng.

- outside_policy=report: báo IDs ngoài candidate, phù hợp DB dùng chung.
- outside_policy=fail: IDs ngoài candidate làm thất bại kiểm tra, phù hợp index riêng.
- Actual IDs trùng hoặc không hợp lệ luôn làm thất bại.
- Record có ID trùng không được tự chọn một bản để so metadata; báo riêng phần bị bỏ qua.
- Kiểm source/source_id áp dụng cho các candidate record có asset_id duy nhất.
- So sánh đệ quy giữ kiểu dữ liệu và thứ tự list; không chuẩn hóa whitespace hoặc null/rỗng.

## 6. Passage và compatibility

Metadata gốc được so riêng với passage E5 đã chuẩn hóa.

- Kiểm corpus recipe, corpus hash, corpus manifest và IDs theo index thực tế đã pin.
- Nếu tái tạo passage để đối chiếu, dùng đúng recipe đã bàn giao; không gọi encoder.
- Kiểm collection, named vector, dimension/distance và model/index versions theo từng manifest.
- Không yêu cầu CLIP và E5 có cùng versions.
- Không dùng corpus hash lịch sử candidate200 cho candidate1000.
- Không yêu cầu source manifest chứa versions đã gán tại index.

Normalization được kiểm qua config/receipt hoặc bằng phép kiểm vector riêng nếu được triển khai. Không kết luận vector normalization đạt chỉ từ đọc payload hoặc dimension/distance.

## 7. Bảo đảm chỉ đọc

### PostgreSQL

- Dùng target test theo bàn giao #201 và kiểm danh tính DB/schema trước khi đọc dữ liệu.
- Transaction REPEATABLE READ, READ ONLY.
- Kiểm transaction_read_only thực sự bật trước SELECT dữ liệu.
- Dùng identifier quoting cho schema/table.
- Không migration, seed, INSERT, UPDATE, DELETE hoặc sửa protected fields.
- Ưu tiên tài khoản chỉ có quyền đọc.
- Không tự ghi DB test là DB nghiệp vụ đã đồng bộ.

Adapter PostgreSQL đã có tests dùng connection giả xác minh:

Receipt ghi thời điểm bắt đầu/kết thúc đọc bằng UTC theo đồng hồ máy chạy, target host/port, database, schema, connected user và server version. Database/user/version được đọc trong transaction; schema được kiểm có bảng assets.

read_completed_at_utc là thời điểm đọc xong dữ liệu, không phải thời điểm đóng client hoặc hoàn tất reconciliation.

Tests fixture đã ghép kết quả read_postgres_metadata với compare_metadata, kiểm trường hợp khớp, metadata lệch và IDs ngoài candidate theo hai policies. database_read_completed không được dùng thay kết quả comparison passed.

Kết quả này chưa xác nhận PostgreSQL thật, CLIP hoặc E5 đã được audit.

- Bật REPEATABLE READ, READ ONLY trước khi đọc dữ liệu.
- Kiểm trạng thái read-only và isolation thực tế.
- Sai target hoặc thiếu bảng bị chặn trước SELECT assets.
- Schema/table được quote bằng Identifier.
- Có giới hạn số dòng; vượt giới hạn không báo đọc hoàn chỉnh.
- Rollback transaction và đóng connection khi thành công hoặc lỗi.
- Lỗi kết nối/query được chuyển thành thông báo không chứa credentials.

Chưa chạy adapter trên PostgreSQL thật. Target test_issue224/audit_fixture trong tests chỉ là fixture, không phải target bàn giao #201.

### Qdrant

- Chỉ mở private copy nếu dùng local storage.
- Giữ nguyên bản bàn giao gốc và kiểm hash nguồn trước/sau.
- Client local có thể tạo lock hoặc thay đổi file phụ trên private copy; không gọi đó là storage bất biến.
- Ghi riêng thay đổi file trên private copy, nếu có.
- Không upsert, delete, rebuild, encode hoặc activate index.
- Đóng client cả khi thành công và khi có lỗi.

Nếu dùng service, chốt phương thức đọc và cơ chế giữ dataset/index không đổi trong cửa sổ audit. Không tự chuyển từ local copy sang endpoint khác.

## 8. Tính nhất quán và giới hạn

PostgreSQL và Qdrant không có transaction chung.

Ghi thời điểm đọc từng nguồn, identity/version và cơ chế bảo đảm đầu vào ổn định. Nếu nguồn thay đổi trong lúc chạy, báo blocked hoặc yêu cầu đầu vào ổn định để audit lại.

Kết luận chỉ áp dụng cho môi trường, artifacts và thời điểm đã kiểm. Không suy ra runtime mặc định, chất lượng retrieval hoặc DB nghiệp vụ đã đồng bộ.

## 9. Kết quả và exit codes dự kiến

- passed: đủ đầu vào, kiểm đủ các nguồn và không còn sai lệch chặn.
- failed: đã kiểm được nhưng phát hiện sai lệch dữ liệu hoặc compatibility.
- blocked: thiếu input, hash sai, sai target, không bảo đảm read-only hoặc nguồn không ổn định.

Dự kiến exit codes:

- 0: audit tích hợp passed.
- 1: audit có sai lệch failed.
- 2: blocked do input hoặc môi trường.

Preflight riêng phải ghi rõ không phải audit tích hợp; không dùng thành công preflight để mở gate đánh giá #205.

Mỗi lần chạy tạo output mới. Không ghi đè hoặc chỉnh evidence lịch sử.

Report ghi counts, missing/outside/duplicate IDs, metadata mismatches, compatibility mismatches, versions, hashes và các trường N/A có lý do.

### Hàm điều phối offline

build_offline_report chỉ ghép dữ liệu/evidence trong bộ nhớ, không gọi PostgreSQL hoặc mở Qdrant.

- Thiếu nguồn hoặc thiếu bằng chứng kiểm bắt buộc: blocked.
- Có sai lệch đã xác minh: failed.
- Đủ fixtures và checks giả đều đạt: fixture_passed.
- Khi vừa thiếu nguồn vừa có sai lệch, status=blocked và vẫn giữ failed_reasons.
- integrated_audit_performed và evaluation_gate_open luôn false.

fixture_passed chỉ dùng cho đường kiểm thử offline, không phải passed của audit tích hợp và không mở gate #205.

Các checks index hiện do fixture cung cấp; chưa thay thế việc đọc và xác minh manifests/config/payload thật. Hàm này chưa phải CLI và chưa phát exit code trực tiếp.

CLI reference preflight đã được bổ sung:

- Chỉ kiểm reference đã pin và validation metadata.
- Xuất preflight.json vào thư mục output mới, không ghi đè.
- Reference hợp lệ nhưng PostgreSQL/CLIP/E5 chưa đọc: blocked, exit code 2.
- Reference metadata không hợp lệ: failed, exit code 1.
- Hash/input không đọc được hoặc môi trường chưa sẵn sàng: blocked, exit code 2.
- Không gọi adapter PostgreSQL hoặc mở Qdrant.
- integrated_audit_performed=false và evaluation_gate_open=false.
- Chưa cung cấp đường chạy audit tích hợp hoặc exit code 0 cho CLI này.

Exit code 0 của pytest là kết quả tests; không đồng nhất với exit code 2 dự kiến của CLI preflight.

## 10. Phần tái sử dụng từ #101

- digest/checked_bytes: kiểm SHA-256.
- compare_records: cách đối chiếu chính xác, báo missing/outside/duplicate IDs và missing/null.
- fingerprint: ý tưởng sắp theo ID trước khi tạo fingerprint; chỉ áp dụng cho schema đã xác định, không dùng thay raw-file hash.
- PostgreSQL transaction read-only và identifier quoting.
- Qdrant scroll, kiểm offset lặp và đóng client.
- Report chi tiết, output riêng và tests fixture.

Cần giữ các tests #101 để bảo toàn hành vi lịch sử.

Receipt và bằng chứng liên kết PostgreSQL:

- [Backup receipt #201](../evidence/issue224-provenance/issue201-backup-receipt.json).
- [Bản ghi restore máy nhận](../evidence/issue224-provenance/receiver-restore-record.json).
- [PostgreSQL read/comparison](../evidence/issue224-provenance/postgres-read.json).

Bản ghi restore máy nhận được lập hồi tố, phân biệt với receipt máy
xuất. Không có log pg_restore gốc hoặc timestamp restore chính xác.

## 11. Phần phải điều chỉnh cho #224

- Reference path/hash/count từ candidate200 sang đầu vào candidate1000 được pin rõ.
- Collection/vector/index/corpus pins theo #218.
- Target DB/schema và lifecycle theo #201.
- Field matrix metadata/runtime cho từng nguồn.
- Tách strict candidate index khỏi DB có IDs ngoài phạm vi.
- Kiểm source/source_id trùng và point-ID mapping theo handoff.
- Phân biệt bảo toàn nguồn gốc với thay đổi phụ trên private copy.
- Status/exit codes và báo cáo mới cho #224.

Không sửa các pins #101 để khiến evidence lịch sử trông như audit bộ 1.000. Không chạy prepare_issue101_db.py trong bước audit chỉ đọc.

## 12. Kiểm thử dự kiến

Dùng fixtures/mocks để kiểm:

- Match đủ candidate và input không bị sửa.
- Metadata lệch giá trị/kiểu; missing khác null; chuỗi/list rỗng.
- Expected IDs trùng, actual IDs thiếu/thừa/trùng hoặc không hợp lệ.
- Cặp source/source_id trùng.
- Hash input, snapshot hoặc versions không khớp.
- Point-ID mapping lỗi và scroll offset lặp.
- DB read-only được bật trước SELECT; sai target bị chặn.
- Client được đóng khi lỗi.
- Preflight hoặc audit thiếu nguồn không được báo tích hợp passed.
- Output failed/blocked và exit codes đúng.

Tests fixture không thay thế audit tích hợp trên đầu ra thật của #201/#218.

## 13. Đầu ra bàn giao

- Script và tests phù hợp với phần triển khai.
- Contract/field matrix và guide nhận input, chạy audit.
- Báo cáo Markdown, JSON, log và checksum evidence.
- Snapshot/IDs hashes, DB/schema và CLIP/E5 versions đã audit.
- Danh sách sai lệch, hướng xử lý và kết quả tái kiểm nếu có.

Bàn giao cho Đoàn Thị Minh Khuê (@doanminhkhue25) tại #205 sau khi kết quả đủ điều kiện. Nếu blocked, bàn giao trạng thái và đầu vào còn thiếu; chưa xác nhận gate đánh giá đã mở.

Refs #199
Refs #201
Refs #218
Refs #205

## Trạng thái xác minh reference

Reference đã qua loader và validation 18 trường: 1.000 valid, 0 invalid, không có normalization changes, exit code 0.

Kết quả này chỉ xác nhận metadata nguồn. Các cột PostgreSQL/CLIP/E5 còn chờ schema, payload và manifests được bàn giao; chưa coi các trường đó đã khớp.

## Bằng chứng cần điền khi nhận đầu vào

| Nguồn | Thông tin cần ghi | Trạng thái |
|---|---|---|
| PostgreSQL #201 | DB/schema, migration/source revision, báo cáo nạp, cách kết nối đọc, lifecycle | Chờ bàn giao |
| CLIP #218 | Index manifest/hash, collection/vector, model/index versions, payload schema, point-ID mapping | Chờ bàn giao |
| E5 #218 | Index/corpus manifests và hashes, recipe, collection/vector, model/index versions, payload schema | Chờ bàn giao |

Không dùng pins candidate200 hoặc tự chuyển các trường chưa xác nhận thành N/A.