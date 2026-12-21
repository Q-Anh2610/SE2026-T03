# A5 #201 — bằng chứng DB/API snapshot 1.000

## Source/phạm vi

- Base develop `906b9de`, nhánh `feat/201-snapshot1000-postgres`.
- `1d7c85c`: package verifier pinned #199 và ingestion CLI offline-only; giữ
  DatabaseWriter/repository/migrations/assets API hiện có.
- Công cụ chuẩn bị `scripts/prepare_issue201_db.py` dùng PostgreSQL test riêng,
  không kết nối DB nghiệp vụ/baseline200, model hoặc Qdrant.
- Snapshot `home-interior-1000-v1`; artifacts #199/#213 giữ nguyên.
  [Runbook/SQL/bàn giao](../guides/issue201-snapshot1000-db.md).

## Kết quả local — 18/12/2026

[Report](issue201-db-api-20261218.json) ghi snapshot/hash, schema/revision, source,
hai lần CLI ingestion và API. Đây là report kỹ thuật, không chứa URL/mật khẩu.

| Kiểm tra | Kết quả |
|---|---|
| Gói đầu vào | ZIP hash đạt; 1.041 checksum entries khớp; metadata SourceAdapter không đổi; 1.000 preview mapping/checksum/dimensions/decode đạt. |
| Nạp lần 1 | CLI exit0, preview skipped1000 vì cache hợp lệ; database_saved1000, failed0, attempts0. |
| Chạy lại | CLI exit0, database_saved1000; không thêm ID/source pair; metadata/protected fields/created_at giống nhau, chỉ cho phép updated_at thay đổi. |
| Read-back | Đúng 1.000 records/unique IDs/source pairs, missing0, extra0, metadata mismatch0. |
| Protected/status | Model_path/model checksum/model_version/index_version đều null; downloaded sau preview hợp lệ, không searchable. |
| HTTP | Uvicorn loopback, 20 pages×50 và 1.000 detail; dữ liệu trả khớp manifest theo mapping DTO độc lập. |
| Filters | Category furniture-home491; license by-nc114; format glb1000; face_count1000–100000 có630; AND category/license/format/minface có442; category không tồn tại0. |
| API errors/pagination | 400 input sai, 404 ID thiếu và page vượt phạm vi đạt. |
| Reader | Đọc đủ 1.000 bằng role riêng; UPDATE bị chặn, rollback và đọc lại đạt. |
| Bảo toàn | Hash files baseline200/354/frozen W6 trước/sau khớp; không mở model hoặc Qdrant; không đổi default DB/API phục vụ. |

Môi trường: Windows 11, Python 3.13.7, PostgreSQL 17 Docker. Schema được giữ cho
bàn giao; API kiểm chứng tạm được đóng. Container test `se-issue201-postgres`,
database `test_issue201`, schema `issue201_ffe8ad5b9fb44355bdbd118678e0cc96`.
Credential chỉ ở `data/processed/issue201-db-20261218/{reader,writer}.env` local,
không nằm trong Git/report. Dừng container giữ nguyên volume/schema; start lại
khi đọc. Laptop khác tái lập từ cùng ZIP thay vì dùng localhost của laptop này.

## Tests

- **241 passed**, 7,48 giây: snapshot-package fixtures và toàn bộ ingestion unit
  tests, gồm chế độ offline cache thiếu/hỏng không gọi downloader/persistence.
- **277 passed**, 13,85 giây: nhóm trên cùng PostgreSQL tests repository,
  ingestion incremental, asset list/detail/stack và migration/database.
  Không skip. Không cộng hai lượt overlapping thành tổng.
- Integration PostgreSQL kiểm asset đã index không bị ghi đè, protected fields,
  xung đột ID/source pair, constraint lỗi rollback asset và batch tiếp tục; các
  probes chạy schema test riêng, không thêm records giả vào schema 1.000 bàn giao.
- Giai đoạn đầu CLI unit test phát hiện options default bị thêm offline_only=false.
  Đã giữ default call shape cũ, chỉ chuyển flag khi `--offline` được bật và chạy
  lại hai nhóm kiểm tra đạt. Không nới guard hoặc bỏ test để che lỗi.

## Đã có / còn chờ

**Đã có:** nạp và audit DB 1.000, API read đúng, chạy lại, tests transaction/
protection và hướng dẫn đọc/tái lập/SQL cho @doanminhkhue25 và @TrinhHuyen05.

**Còn chờ:** C5 của @LLC536 tại #218 bàn giao index/manifests/versions/mapping
trên cùng snapshot. Sau đó Huyền mới đối chiếu manifest–DB–Qdrant; Khuê khóa
đầu vào và chạy benchmark #205. Không coi A5 đã xác minh Qdrant/retrieval1.000
hoặc đã kích hoạt nguồn mới từ counts DB/API.

Chưa push/mở PR/CI/review/merge trong lượt local này. Giữ phần đối chiếu trong
#201 chưa tick cho đến khi đủ index/bằng chứng, không yêu cầu Chi cung cấp lại
những artifact #199 đã nhận và giữ nguyên hash.
