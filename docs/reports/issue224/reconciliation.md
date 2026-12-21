# Reconciliation metadata snapshot 1.000 asset — Issue #224

## 1. Phạm vi và người thực hiện

Trịnh Thị Thu Huyền (@TrinhHuyen05) đối chiếu reference
home-interior-1000-v1 với PostgreSQL restore và private copies CLIP/E5.

Đầu vào được bàn giao bởi:
- Vũ Nguyễn Quỳnh Anh (@Q-Anh2610): PostgreSQL, #201.
- Lê Thị Linh Chi (@LLC536): CLIP/E5, #218.

Kết quả phục vụ Đoàn Thị Minh Khuê (@doanminhkhue25) tại #205.

Báo cáo tổng hợp các lượt đọc riêng trên cùng reference đã pin,
không phải một lượt đọc đồng thời xuyên các hệ thống.

## 2. Reference

- Snapshot: home-interior-1000-v1.
- Số lượng: 1.000 asset.
- Validation: 1.000 valid, 0 invalid; không có normalization changes.

assets.json SHA-256:

`7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73`

candidate-ids.txt SHA-256:

`8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64`

## 3. Kết quả

| Nội dung | PostgreSQL | CLIP | E5 |
|---|---:|---:|---:|
| Records đã đọc và so metadata | 1.000 | 1.000 | 1.000 |
| IDs thiếu | 0 | 0 | 0 |
| IDs ngoài candidate | 0 | 0 | 0 |
| IDs trùng | 0 | 0 | 0 |
| Invalid records | 0 | 0 | 0 |
| Invalid source pairs | 0 | 0 | 0 |
| Duplicate source pairs | 0 | 0 | 0 |
| Records bỏ qua vì ID trùng | 0 | 0 | 0 |
| Metadata mismatches | 0 | 0 | 0 |

Các comparison đều passed, outside_policy=fail.
Phạm vi trường và quy tắc runtime được ghi trong field matrix
và JSON của từng lượt kiểm.

## 4. PostgreSQL

- Nguồn bàn giao: #201, PR #226, commit d064174.
- Migration: 0005, đã kiểm bằng SQL trên DB nhận.
- PostgreSQL nguồn: 17.9.
- PostgreSQL thực tế trên máy nhận:
  17.12 (Debian 17.12-1.pgdg13+1).
- Target: 127.0.0.1:18712, database test_issue201_received.
- Schema: issue201_ffe8ad5b9fb44355bdbd118678e0cc96.
- Table: assets.
- Reader: issue201_reader_ebdeef70ffd9.
- READ ONLY, isolation repeatable read; receipt_verified=true.
- Đọc đủ 1.000 record, runtime checks passed, exit code 0.

Thời gian đọc UTC:
- Bắt đầu: 2026-12-19T16:59:03.095517+00:00.
- Đọc xong: 2026-12-19T16:59:03.219093+00:00.

### Liên kết backup, restore và lượt đọc trên máy nhận

Gói PostgreSQL #201 SHA-256:

`3b2478280815f93e292b4d4e88116089ba14e88a5fb6a06f5dde467bfd8ecb88`

snapshot1000.dump SHA-256:

`b43f56006bbebbd8f3fca284207d2bca65a06b7a74e5f7d12db279af005cc59b`

- [Receipt backup/restore của máy xuất](../../evidence/issue224-provenance/issue201-backup-receipt.json).
- [Receipt kiểm gói phía nhận](../../evidence/issue224-provenance/issue201-package-receipt.json).
- [Bản ghi restore phía nhận](../../evidence/issue224-provenance/receiver-restore-record.json).
- [Receipt và comparison PostgreSQL thực tế](../../evidence/issue224-provenance/postgres-read.json).

Backup source SHA:
d064174fafda034ecced146badf7f62d2e7aab3f.

Receipt máy xuất ghi restore và toàn bộ table row digests khớp.
Đây không phải kết quả tái tính toàn bộ table row digests trên máy nhận.

Máy nhận restore exit code 0 theo ghi nhận của người thực hiện;
không lưu log pg_restore gốc hoặc thời điểm restore chính xác.
Bản ghi bổ sung nêu rõ giới hạn này, không thay thế log gốc.

Sau restore, SQL kiểm tra và adapter reader đều đạt. Receipt adapter
ghi target, PostgreSQL version và thời gian đọc thực tế. Metadata
đã xuất được so chính xác với reference, đủ 1.000 candidate records.

## 5. CLIP/E5 và runtime fields

- CLIP: issue218_home_interior_1000_clip_v1,
  named vector clip_6f3a271647617274, 512D, Cosine.
- E5: issue218_home_interior_1000_e5_v1,
  named vector e5_5eff72d6a9d2bbb5, 384D, Cosine.
- Mapping, candidate IDs, vector config và payload versions passed.
- Index versions và manifest hashes nằm trong index-read.json
  và field matrix.
- Gói index nhận gốc giữ nguyên inventory/hashes sau lượt đọc.
- Private copy thay đổi hai file .lock, được ghi riêng trong report.

Reference và payload index giữ ingestion_status=PENDING;
PostgreSQL ingestion_status=downloaded theo bàn giao #201.
Đây là khác biệt lifecycle được kiểm riêng, không sửa dữ liệu để ép khớp.

DB model_path/checksum/model_version/index_version đều null.
Index model/index versions được kiểm theo từng manifest.
Checksum preview không được gán vào checksum model.

### Liên kết manifests #218

- [CLIP index manifest](../../evidence/issue224-provenance/clip-index-manifest.json).
- [E5 index manifest](../../evidence/issue224-provenance/e5-index-manifest.json).
- [Report đọc index trên private copy](../../evidence/issue224-provenance/index-read.json).

CLIP manifest SHA-256:

`8f14d72383ca0d390664be93d5d2ef19c31cb74749ec9b6b63636c96e30120cd`

E5 manifest SHA-256:

`1d61cdb9f0333b6ea895ed57ed6e80ff20f8cb96d3d774e2957ace0e44fcaca5`

Manifests được liên kết với reference hashes, mapping, config và
payload versions qua report đọc index đã đạt.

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

## 6. Bằng chứng

- Summary:
  work/issue224-consolidated-0023438606b140bf9be982b98f2347d9/summary.json
- PostgreSQL:
  work/issue224-postgres-adapter-d53f40dae2794fea891ead8661d2ff06/postgres-read.json
- CLIP/E5:
  work/issue224-index-read-8cafb3a6a91e/index-read.json
- SQL log:
  D:/SE/handoff-issue224/audit-runs/postgres-read-a4cd1e9a71bc497a8e27f219015801d2/

Các JSON nguồn giữ nguyên. Summary ghi hashes của các report nguồn.

## 7. Kết luận reconciliation liên nguồn và giới hạn

Bằng chứng reference, PostgreSQL restore và private copies CLIP/E5
đã được liên kết bằng snapshot hashes, schema/identity DB,
index manifests và các comparison chi tiết.

Trong phạm vi metadata/config đã kiểm, cả ba đầu ra đủ 1.000
candidate records, không thiếu/thừa/trùng hoặc metadata mismatches.
Runtime fields được kiểm theo lifecycle và manifest từng nguồn.

Đây là kết luận reconciliation liên nguồn dựa trên các lượt đọc
riêng và artifacts đã pin. Không tuyên bố có transaction chung
hoặc một lần chạy đồng thời xuyên PostgreSQL và Qdrant.

Các report lịch sử giữ integrated_audit_performed=false theo
phạm vi từng helper. Báo cáo tổng hợp này không sửa các cờ đó
hoặc tuyên bố đã có CLI audit tích hợp mới.

Điểm bằng chứng còn giới hạn:
- Restore trên máy nhận có exit code 0 do người thực hiện ghi nhận,
  chưa có log pg_restore gốc hoặc timestamp restore chính xác.
- Report index ban đầu chưa có timestamp; lượt đọc bổ sung đã ghi
  timestamp từng profile, xem mục 10.
- Chưa tái tính toàn bộ table row digests trên máy nhận.
- Chưa kiểm lại vector values/normalization hoặc tái tạo passage E5.
- Chưa xác nhận cấu hình phục vụ toàn stack hoặc benchmark đạt.

Không phát hiện sai lệch metadata/config trong phạm vi đã kiểm.
Các giới hạn bằng chứng nêu trên cần được Đoàn Thị Minh Khuê
(@doanminhkhue25) xem xét theo yêu cầu tiếp nhận #205;
chưa tự kết luận mọi điểm chặn của audit tích hợp đã được giải quyết.

evaluation_gate_open=false.

## 8. Tài liệu liên quan

- [Field matrix](../../contracts/snapshot-1000-field-matrix-224.md).
- [Contract](../../contracts/snapshot-1000-reconciliation-224.md).
- [Báo cáo chuẩn bị](preparation.md).

## 9. Gói bằng chứng bàn giao

- File: issue224-reconciliation-evidence.zip.
- Kích thước: 475.307 bytes.
- SHA-256:
  a319ed908b356ec9289f0d51be3bed7ec3f29c142cdd0f5bafaea58a042adedd
- Đường dẫn local:
  D:/SE/SE2026-T03/work/issue224-handoff-c4ca2a4eb5414b67ace2a4319a3d9dc5/
- Kiểm summary, hashes report nguồn, bản copy, ZIP CRC và nội dung
  ZIP so với thư mục đóng gói: PASS, exit code 0.

Gói gồm tài liệu, summary/report JSON, metadata PostgreSQL đã đọc,
SQL log và source helpers. Không chứa credentials, backup DB
hoặc storage Qdrant; các artifacts lớn tham chiếu #201 và #218.

Báo cáo trong ZIP là bản trước khi bổ sung mục ghi nhận thông tin
gói này. Giữ nguyên ZIP đã kiểm; không cập nhật đè để tránh thay hash.

## 10. Gói bằng chứng bổ sung timestamp và provenance

- File: issue224-timestamp-supplement.zip.
- Kích thước: 117.071 bytes.
- SHA-256:
  5d792c0f11622a827c8c73cb653f7719be8cea5f1fcc35c445ec0472a6733e90
- Thư mục local:
  work/issue224-supplement-66b1b46feb1741e084bf3c819251ffaf/
- Summary mới: summary.json, nằm ngay gốc ZIP.

Đã kiểm timestamp, reference pins, receipts, source hashes và
manifests. Bản copy, checksums và nội dung ZIP đều PASS,
exit code 0.

Gói bổ sung gồm:
- Receipt #201, hash ZIP/dump và bản ghi restore phía nhận.
- Manifests CLIP/E5 #218.
- Report index mới có timestamp từng profile.
- Kết quả PostgreSQL đã đọc trước đó.
- Tài liệu cập nhật và bằng chứng tests offline.

Summary mới có status=linked_metadata_reconciliation_passed,
tổng hợp các lượt đọc riêng trên cùng reference đã pin.
Không ghi nhận một lượt chạy đồng thời hoặc integrated runner mới.

evaluation_gate_open=false.

Giữ nguyên gói bàn giao ban đầu và các JSON lịch sử.
Báo cáo trong ZIP bổ sung là bản trước khi thêm mục ghi nhận này;
không cập nhật đè ZIP để tránh thay đổi hash đã công bố.

Bản evidence trong repository:

- [Summary bổ sung](../../evidence/issue224-supplement/summary.json).
- [Report index có timestamp](../../evidence/issue224-supplement/index-read-timestamped.json).

Tests audit: 148 passed trong 2,73 giây, exit code 0.
Log và JUnit XML được giữ ngoài Git, trong gói bằng chứng bổ sung:

[Gói bổ sung và checksum](https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7888083973).

- [Checksums](../../evidence/issue224-supplement/CHECKSUMS.sha256).

Gói bổ sung đúng đã được gửi tại:
https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7888083973

## 11. Xác nhận theo phạm vi

- Vũ Nguyễn Quỳnh Anh (@Q-Anh2610) xác nhận phần metadata PostgreSQL
  đạt, không có điểm chặn trong phạm vi bằng chứng đã rà:
  https://github.com/Q-Anh2610/SE2026-T03/issues/224#issuecomment-7886709862

- Lê Thị Linh Chi (@LLC536) xác nhận phần metadata/config/compatibility
  CLIP–E5 đạt trong phạm vi bằng chứng đã rà:
  https://github.com/Q-Anh2610/SE2026-T03/issues/224#issuecomment-7887118609

- Đoàn Thị Minh Khuê (@doanminhkhue25) đã xác nhận nhận đúng ZIP,
kiểm SHA-256 và 27/27 checksum nội bộ, tiếp nhận bằng chứng
đối chiếu chỉ đọc #224 cho phần dữ liệu #205:

https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7897535303

Việc kiểm cấu hình phục vụ trên stack đo và benchmark #205
được theo dõi riêng; không thuộc xác nhận metadata này.

Các xác nhận trên không thay formal approval hoặc CI của PR.
evaluation_gate_open=false.

