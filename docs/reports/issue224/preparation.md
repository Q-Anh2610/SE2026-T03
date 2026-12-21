# Chuẩn bị audit snapshot 1.000 asset — Issue #224

## 1. Phạm vi và trạng thái

Trịnh Thị Thu Huyền (@TrinhHuyen05) chuẩn bị công cụ audit chỉ đọc manifest–PostgreSQL–CLIP–E5 trên snapshot home-interior-1000-v1.

Đã triển khai và kiểm thử offline:

- Loader reference kiểm hashes, counts, IDs và source pairs.
- Validation 18 trường bằng SourceAdapter, không chấp nhận chuẩn hóa âm thầm.
- So sánh metadata giữ kiểu dữ liệu, missing/null/rỗng và thứ tự list.
- Adapter PostgreSQL kiểm READ ONLY bằng connection giả.
- Receipt PostgreSQL ghi thời gian UTC và danh tính kết nối.
- Adapter Qdrant được kiểm bằng client giả về đọc phân trang, mapping, payload versions, collection config và đóng client.
- Hàm điều phối fixtures, không mở gate đánh giá.
- CLI reference preflight xuất JSON và báo blocked khi chưa đọc DB/index.

Đã nhận gói index #218, kiểm toàn vẹn, đọc manifests/config/mapping và tạo private copy. Checksum bản sao và bản gốc đều đạt.

Đã đọc metadata/config trên private copy CLIP và E5 thật: mỗi index đủ 1.000 points/records, metadata mismatches=0; candidate IDs, point-ID mapping, payload versions và vector config đều passed. Lượt kiểm kết thúc với exit code 0.

Bản nhận gốc giữ nguyên inventory/hashes trước–sau. Private copy ghi nhận thay đổi hai file .lock; thay đổi này được báo riêng, không coi toàn bộ storage bản sao bất biến.

Lượt đọc dùng with_vectors=false, chưa kiểm vector values/normalization hoặc tái tạo toàn bộ passage E5. Kiểm corpus provenance/hash không đồng nghĩa chạy lại exporter hoặc encoder.

Đã đọc PostgreSQL restore bằng adapter qua reader trên
127.0.0.1:18712, database test_issue201_received, schema
issue201_ffe8ad5b9fb44355bdbd118678e0cc96.

Receipt xác nhận transaction READ ONLY, isolation repeatable read,
đúng database và reader; đọc đủ 1.000 record. So sánh với reference
đạt, runtime checks đạt, exit code 0.

PostgreSQL nguồn khai báo trong gói là 17.9; server trên máy nhận
ghi nhận thực tế là 17.12. Không thay phiên bản thực tế bằng phiên
bản của máy xuất.

PostgreSQL, CLIP và E5 đã có kết quả kiểm riêng đạt trên cùng
reference đã pin. Chưa có lượt audit tích hợp chạy đồng thời;
evaluation gate vẫn đóng.

## 2. Baseline và reference

### Baseline công cụ #101

- Source baseline: `906b9deb991ae64ddc212133f7b802a60bb19881`.
- Nhánh tại thời điểm chạy: develop.
- Python: 3.13.17.
- pytest: 9.1.1.
- psycopg: 3.3.6.
- qdrant-client: 1.15.1.
- Tests công cụ #101: 37 passed trong 1,97 giây, exit code 0.
- Evidence local: `work/issue224-baseline-gcxsxv/`.

Baseline phản ánh source tại thời điểm chạy, không phải SHA của toàn bộ thay đổi đang chuẩn bị cho #224.

### Reference candidate1000

- Version: home-interior-1000-v1.
- Số lượng: 1.000 record.
- asset IDs và cặp source/source_id duy nhất.
- assets.json SHA-256: `7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73`.
- candidate-ids.txt SHA-256: `8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64`.
- Loader và validation metadata: 1.000 valid, 0 invalid.
- Không có field errors hoặc normalization changes.
- Exit code của lượt kiểm thành công: 0.

Lượt đầu helper thiếu đường dẫn import backend bị lỗi. Lần chạy lại với PYTHONPATH=. đạt; bằng chứng hai lần được giữ riêng.

## 3. Kiểm chứng offline

Tests loader, metadata comparison, validation, PostgreSQL reader giả, receipt, điều phối và CLI đã chạy đạt theo logs local.

Một lượt regression trước khi bổ sung CLI ghi nhận 287 passed trong 9,56 giây, exit code 0. Lượt regression ingestion sau thay đổi CLI cũng đã được người thực hiện báo passed, exit code 0; không dùng số 287 thay cho số cases của lượt cuối.

Các log, JUnit XML và exit-code files được lưu theo từng lượt trong work/. Đường dẫn bằng chứng chi tiết được ghi trong contract; không gộp các lượt thành một lần kiểm mới.

CLI reference preflight:

- Reference: passed.
- PostgreSQL, CLIP và E5: not_run.
- Trạng thái tổng: blocked.
- Exit code: 2, đúng thiết kế.
- integrated_audit_performed=false.
- evaluation_gate_open=false.

Exit code 0 của pytest xác nhận tests đạt, không đồng nghĩa audit tích hợp passed. Các kết quả dùng fixtures/mocks không thay kiểm trên DB/index thật.

## 4. Bàn giao PostgreSQL #201

Đã nhận gói của Vũ Nguyễn Quỳnh Anh (@Q-Anh2610), kiểm ZIP và
checksum nội bộ, restore vào PostgreSQL test riêng trên máy nhận.

SQL kiểm tra và adapter reader READ ONLY đều đạt: đủ 1.000 record,
không có IDs thiếu/thừa/trùng hoặc metadata mismatches.
Runtime checks passed; exit code 0.

Receipt nguồn, bản ghi restore phía nhận và report đọc thực tế
được liên kết trong [báo cáo reconciliation](reconciliation.md).

Bản ghi restore phía nhận lập hồi tố; không có log pg_restore gốc
hoặc timestamp restore chính xác. Không gán kết quả kiểm restore
của máy xuất thành kết quả độc lập của máy nhận.

## 5. Bàn giao index #218

Lê Thị Linh Chi (@LLC536) đã công bố gói CLIP/E5 tại [comment bàn giao #218](https://github.com/Q-Anh2610/SE2026-T03/issues/218#issuecomment-7845764658).

Theo công bố của bên bàn giao, hai index có đủ 1.000 IDs/points và đã được kiểm payload/vectors, persistence, idempotency và smoke. Các kết quả đó là bằng chứng phía #218, không thay audit độc lập của #224.

### Kiểm toàn vẹn gói phía nhận

- Hai phần gzip vận chuyển khớp checksum.
- ZIP ghép lại có 33.546.883 bytes.
- ZIP SHA-256: `a5247b16cd26a2c2dc4cfad2a297c158dd8f7df4c9f78551fbb29747505055ca`, khớp công bố.
- Kiểm đường dẫn ZIP và CRC đạt.
- Đã giải nén vào thư mục mới.
- 2.045 checksum entries cấp gói khớp.
- Receipt local: `D:/SE/handoff-issue224/received/index-receipt-Zjck5T/package-receipt.json`.
- Gốc gói: `D:/SE/handoff-issue224/received/index-receipt-Zjck5T/extracted/`.

Receipt xác nhận tính toàn vẹn package; không xác nhận đã mở hoặc audit Qdrant.

### Manifests/config đã đọc

| Thuộc tính | CLIP | E5 |
|---|---|---|
| Collection | issue218_home_interior_1000_clip_v1 | issue218_home_interior_1000_e5_v1 |
| Named vector | clip_6f3a271647617274 | e5_5eff72d6a9d2bbb5 |
| Dimension | 512 | 384 |
| Distance khai báo | Cosine | Cosine |
| Normalization khai báo | L2 | L2 |
| Index version | issue218-home-interior-1000-v1-clip-v1 | issue218-home-interior-1000-v1-e5-v1 |
| Asset/point count khai báo | 1000/1000 | 1000/1000 |

CLIP index manifest SHA-256:

`8f14d72383ca0d390664be93d5d2ef19c31cb74749ec9b6b63636c96e30120cd`

E5 index manifest SHA-256:

`1d61cdb9f0333b6ea895ed57ed6e80ff20f8cb96d3d774e2957ace0e44fcaca5`

E5 corpus SHA-256:

`0ce74bd0b75d7b83c8e2206e95d2566dc2eb3bc8b6b29d8bf4a0c7e96c7502da`

E5 corpus manifest SHA-256:

`91ec7eda4671311a6d136597728ae44f8edd664c98dda13acd593c2e44a13bd9`

Recipe E5: e5-metadata-passage-v1-draft; prefix_in_corpus=false.

point-id-map.json là danh sách asset_id/point_id. Config khai báo mapping uuid5(NAMESPACE_URL, 'ai04/asset/{asset_id}').

ready.json chứa image_path, checksum preview và metadata nguồn. Metadata trong ready records không được dùng thay bằng chứng payload Qdrant thực tế.

config-draft.json là kế hoạch chuẩn bị lịch sử; các cờ chưa build trong file này không được dùng thay kết quả index manifest/build receipt sau thực thi.

Các pins đã được bổ sung vào field matrix. Collection config, mapping và payload thực tế vẫn cần kiểm bằng adapter.

### Chuẩn bị private copy

Đã tạo private copy trong thư mục audit-runs riêng. Checksum cấp gói của bản sao và bản gốc đều đạt, exit code 0; logs được lưu trong thư mục lượt tạo bản sao.

Chỉ mở storage clip/qdrant và e5/qdrant trong private copy. Không mở storage thuộc bản nhận gốc.

Client Qdrant local có thể tạo lock hoặc thay đổi file phụ trên bản sao. Bảo toàn artifact nguồn và biến động file trên private copy cần được báo riêng.

Chưa mở Qdrant hoặc xác nhận payload/vectors thực tế.

### Trạng thái nghiệm thu upstream

Comment bàn giao #218 chưa xác nhận CI, formal review và merge. Theo dõi trạng thái đó riêng với việc nhận và kiểm toàn vẹn artifact kỹ thuật.

### Kiểm metadata/config trên private copy thật

- Helper local: work/check_issue224_indexes.py.
- Private copy: D:/SE/handoff-issue224/audit-runs/run-6pDpZU/package/.
- Report local: work/issue224-index-read-8cafb3a6a91e/index-read.json.
- Trạng thái: index_metadata_audit_passed.
- Exit code: 0.
- Errors: không có.
- Bản nhận gốc giữ nguyên toàn bộ inventory file/hash trước–sau.
- Private copy ghi nhận thay đổi clip/qdrant/.lock và e5/qdrant/.lock.

| Nội dung | CLIP | E5 |
|---|---|---|
| Exact point count | 1000 | 1000 |
| Payload records đã đọc | 1000 | 1000 |
| Metadata mismatches | 0 | 0 |
| Candidate IDs | passed | passed |
| Point-ID mapping | passed | passed |
| Payload versions | passed | passed |
| Named vector/dimension/distance | passed | passed |

Đã kiểm reference/input hashes, ready metadata, point-ID mapping và các ràng buộc manifests trước khi mở storage. E5 corpus provenance được kiểm theo manifest/hash đã pin.

Đọc points với with_vectors=false. Không xác nhận vector values, tính hữu hạn hoặc normalization từ lượt kiểm này. Chưa tái tạo toàn bộ passage để so nội dung; kiểm corpus provenance không đồng nghĩa chạy lại exporter hoặc encoder.

Bằng chứng: [index metadata audit JSON](../../evidence/issue224-index-metadata-audit.json).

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

### Lượt kiểm bị chặn trước đó

Lượt work/issue224-index-read-631d64e81b3f/index-read.json bị blocked do private copy đã có thêm hai file .lock nên inventory khác bản gốc. Các file chung vẫn khớp; bản nhận gốc không đổi.

Đã giữ nguyên evidence cũ và tạo private copy mới trước lượt kiểm thành công. Không xóa lock hoặc bỏ kiểm tra inventory để ép chạy.

## 6. Field matrix và khoảng trống còn lại

Field matrix hiện đã có:

- Reference 18 trường và quy tắc missing/null/rỗng.
- Chính sách IDs ngoài candidate cho DB dùng chung và index riêng.
- Model/index pins, collection/vector và corpus provenance từ gói #218.
- Phân biệt metadata nguồn, ready records, runtime fields và passage.

Phần còn thiếu:

- Schema và chuyển đổi metadata thực tế từ PostgreSQL #201.
- Vị trí trường trong payload Qdrant thực tế.
- Kiểm collection config và point-ID mapping trên private copy.
- Xác minh input hashes/provenance có liên kết nhất quán giữa các manifests.
- Chốt các trường N/A có bằng chứng; không tự chuyển trường chưa biết thành N/A.
- Hoàn thiện adapter Qdrant và tests trước khi đọc storage thật.

### Bằng chứng chuẩn bị trước bàn giao PostgreSQL

- Thư mục local: `work/issue224-preparation-evidence-UFP4xm/`.
- Các file đã lưu:
  - snapshot-1000-reconciliation-224.md
  - snapshot-1000-field-matrix-224.md
  - preparation.md
  - index-read.json
- Kiểm CHECKSUMS.sha256 bằng Git Bash: 4/4 file OK, exit code 0.
- preparation.md trong thư mục bằng chứng là bản chụp trước khi
  bổ sung đoạn ghi nhận này; giữ nguyên để bảo toàn checksum.
- Bằng chứng gồm tài liệu chuẩn bị và kết quả kiểm metadata CLIP/E5,
  chưa bao gồm đọc PostgreSQL hoặc reconciliation tích hợp.

  ### Tổng hợp kết quả metadata

| Đầu ra | Records | IDs thiếu | IDs ngoài | IDs trùng | Metadata mismatches |
|---|---:|---:|---:|---:|---:|
| PostgreSQL | 1.000 | 0 | 0 | 0 | 0 |
| CLIP | 1.000 | 0 | 0 | 0 | 0 |
| E5 | 1.000 | 0 | 0 | 0 | 0 |

Các lượt kiểm dùng cùng assets.json và candidate-ids.txt đã pin.
Không phát hiện invalid records, invalid/duplicate source pairs
hoặc record bị bỏ qua vì ID trùng.

Phân biệt runtime fields:
- Reference ingestion_status=PENDING được giữ nguyên.
- PostgreSQL ingestion_status=downloaded theo bàn giao #201.
- PostgreSQL model_path/checksum/model_version/index_version đều null.
- CLIP/E5 model/index versions được kiểm riêng theo từng manifest;
  không yêu cầu bằng null của reference hoặc DB.

Bằng chứng:
- PostgreSQL:
  work/issue224-postgres-adapter-d53f40dae2794fea891ead8661d2ff06/postgres-read.json
- CLIP/E5:
  work/issue224-index-read-8cafb3a6a91e/index-read.json
- Summary: ghi đường dẫn issue224-consolidated thực tế vừa tạo.

Trạng thái tổng hợp: consolidated_metadata_evidence_passed.
Đây là tổng hợp các lượt đọc riêng, không phải lần chạy tích hợp mới.
Các report nguồn giữ nguyên nội dung và được ghi SHA-256 trong summary.

integrated_audit_performed=false.
evaluation_gate_open=false.

## 7. Bước tiếp theo

### Kết quả đã có

- Đã kiểm manifest/input hashes, mapping và corpus provenance của gói #218.
- Đã đọc config/payload CLIP và E5 trên private copy:
  mỗi index đủ 1.000 record, metadata mismatches=0.
- Đã cập nhật field matrix theo kết quả kiểm CLIP/E5.
- Các file nguồn của gói nhận được giữ nguyên sau lượt đọc.
- Đã đọc PostgreSQL bằng reader READ ONLY, so đủ 1.000 record
  với reference; metadata comparison và runtime checks passed.
- Đoàn Thị Minh Khuê (@doanminhkhue25) đã xác nhận nhận đúng ZIP,
kiểm SHA-256 và 27/27 checksum nội bộ, tiếp nhận bằng chứng
đối chiếu chỉ đọc #224 cho phần dữ liệu #205:

https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7897535303

Việc kiểm cấu hình phục vụ trên stack đo và benchmark #205
được theo dõi riêng; không thuộc xác nhận metadata này.

### PostgreSQL #201 đã tiếp nhận

Đã nhận, kiểm checksum và restore gói PostgreSQL của
Vũ Nguyễn Quỳnh Anh (@Q-Anh2610) vào DB test riêng.

SQL kiểm tra và adapter READ ONLY đều đạt. Receipt thực tế,
runtime policy và giới hạn restore được ghi trong
[báo cáo reconciliation](reconciliation.md).

Không còn chờ bàn giao PostgreSQL. Phần còn lại là hoàn thiện
PR, phản hồi tiếp nhận gói bổ sung và quy trình review/CI.

### Bằng chứng chuẩn bị trước bàn giao PostgreSQL

- Thư mục local: `work/issue224-preparation-evidence-UFP4xm/`.
- Các file đã lưu:
  - snapshot-1000-reconciliation-224.md
  - snapshot-1000-field-matrix-224.md
  - preparation.md
  - index-read.json
- Kiểm CHECKSUMS.sha256 bằng Git Bash: 4/4 file OK, exit code 0.
- preparation.md trong thư mục bằng chứng là bản chụp trước khi
  bổ sung đoạn ghi nhận này; giữ nguyên để bảo toàn checksum.
- Bằng chứng gồm tài liệu chuẩn bị và kết quả kiểm metadata CLIP/E5,
  chưa bao gồm đọc PostgreSQL hoặc reconciliation tích hợp.

### Công việc còn lại

1. Cập nhật phần PostgreSQL trong field matrix theo receipt thực tế
   và kết quả so sánh đã đạt.
2. Hoàn thiện báo cáo reconciliation Markdown/JSON, ghi rõ kết quả
   các lượt đọc riêng, versions, hashes và giới hạn.
3. Đóng gói bằng chứng kèm checksums và rà khả năng tái lập.
4. Bàn giao kết quả cho Đoàn Thị Minh Khuê (@doanminhkhue25)
   tại #205 để xem xét gate dữ liệu trong phạm vi đã kiểm.

Các lượt kiểm riêng PostgreSQL, CLIP và E5 đều đạt trên cùng
reference đã pin: mỗi đầu ra đủ 1.000 record, không phát hiện
IDs thiếu/thừa/trùng hoặc metadata mismatches trong phạm vi so sánh.

Chưa có lượt audit tích hợp chạy đồng thời. Chưa xác minh lại
vector normalization, chất lượng tìm kiếm hoặc cấu hình phục vụ
của toàn bộ stack.

- integrated_audit_performed=false.
- evaluation_gate_open=false.

Gate quality/latency/E2E của #205 chưa được mở từ các kết quả này.

## 8. Tài liệu liên quan

- [Contract](../../contracts/snapshot-1000-reconciliation-224.md).
- [Field matrix](../../contracts/snapshot-1000-field-matrix-224.md).
- [PostgreSQL #201](https://github.com/Q-Anh2610/SE2026-T03/issues/201).
- [Index #218](https://github.com/Q-Anh2610/SE2026-T03/issues/218).
- [Đánh giá #205](https://github.com/Q-Anh2610/SE2026-T03/issues/205).