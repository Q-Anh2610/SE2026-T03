# Hướng dẫn kiểm tra và tái lập reconciliation snapshot 1.000 asset — #224

## 1. Mục đích và phạm vi

Hướng dẫn kiểm tra bằng chứng và tái lập các bước đối chiếu chỉ đọc
reference–PostgreSQL–CLIP–E5 cho snapshot home-interior-1000-v1.

Người thực hiện: Trịnh Thị Thu Huyền (@TrinhHuyen05).

Các đầu vào và người phối hợp:
- PostgreSQL #201: Vũ Nguyễn Quỳnh Anh (@Q-Anh2610).
- CLIP/E5 #218: Lê Thị Linh Chi (@LLC536).
- Tiếp nhận kết quả tại #205: Đoàn Thị Minh Khuê (@doanminhkhue25).

Phân biệt ba hoạt động:
- Tests fixture/offline kiểm hành vi công cụ.
- Reference preflight chỉ kiểm đầu vào reference.
- Các helper đọc DB/index thật thực hiện từng lượt riêng,
  sau đó tổng hợp bằng chứng theo cùng snapshot và hashes.

CLI reference preflight hiện không phải CLI audit tích hợp.
Không dùng exit code 0 của pytest để kết luận DB/index đã khớp.

## 2. Kết quả đã bàn giao

Các lượt kiểm PostgreSQL, CLIP và E5 đều đọc và so đủ 1.000
candidate records; không phát hiện IDs thiếu/thừa/trùng,
source pairs lỗi hoặc metadata mismatches trong phạm vi đã kiểm.

- PostgreSQL reader: READ ONLY, repeatable read.
- CLIP/E5: candidate IDs, mapping, config và payload versions passed.
- Tests audit cuối: 148 passed trong 2,73 giây, exit code 0.

Summary bổ sung ghi linked_metadata_reconciliation_passed,
dựa trên các lượt đọc riêng và artifacts đã pin.

Không xác nhận:
- Một transaction chung hoặc lượt đọc đồng thời xuyên các hệ thống.
- Trạng thái hiện tại của toàn bộ stack đang phục vụ.
- Vector values/normalization được #224 kiểm lại.
- Toàn bộ passage E5 được tái tạo độc lập.
- Quality, latency hoặc E2E đạt.

evaluation_gate_open=false.

## 3. Reference và các pins bắt buộc

Snapshot: home-interior-1000-v1.

- Đúng 1.000 asset.
- asset IDs và source/source_id duy nhất.
- Giữ nguyên metadata nguồn, thứ tự list và null/rỗng.
- Không sửa reference để làm khớp DB/index.

assets.json SHA-256:

`7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73`

candidate-ids.txt SHA-256:

`8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64`

## 4. Môi trường

Các lệnh dưới đây dùng PowerShell từ repository root.

Môi trường đã ghi nhận:
- Windows.
- Python 3.13.17.
- pytest 9.1.1.
- psycopg 3.3.6.
- qdrant-client 1.15.1 cho lượt đọc private copies.

Dùng Python của virtualenv backend:

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'

& .\backend\.venv\Scripts\python.exe --version
& .\backend\.venv\Scripts\python.exe -m pytest --version
```

Không tự cập nhật qdrant-client để mở storage cũ. Khi thay môi trường,
ghi phiên bản mới và đánh giá compatibility trước khi đọc.

## 5. Chạy tests audit offline

Tạo thư mục evidence mới cho mỗi lượt:

```powershell
$issue224TestsOutput = Join-Path $PWD.Path (
    'work/issue224-guide-tests-' + [guid]::NewGuid().ToString('N')
)

New-Item -ItemType Directory -Path $issue224TestsOutput -ErrorAction Stop |
    Out-Null

$issue224TestFiles = @(
    Get-ChildItem -Path .\backend\tests\unit\ingestion\test_snapshot*.py |
        Sort-Object Name |
        ForEach-Object { $_.FullName }
)

if ($issue224TestFiles.Count -eq 0) {
    throw 'Không tìm thấy tests snapshot.'
}

& .\backend\.venv\Scripts\python.exe -m pytest `
    @issue224TestFiles `
    backend/tests/unit/ingestion/test_metadata_audit.py `
    "--basetemp=$issue224TestsOutput/pytest-tmp" `
    "--junitxml=$issue224TestsOutput/results.xml" `
    --tb=short -q `
    *> (Join-Path $issue224TestsOutput 'pytest.log')

$issue224TestsExit = $LASTEXITCODE

Set-Content -LiteralPath (Join-Path $issue224TestsOutput 'exit-code.txt') `
    -Value "$issue224TestsExit" -Encoding ascii

Get-Content -LiteralPath (Join-Path $issue224TestsOutput 'pytest.log') -Tail 30
Write-Host "Exit code: $issue224TestsExit"
Write-Host "Evidence: $issue224TestsOutput"
```

Kỳ vọng tests pass, exit code 0. Ghi số cases thực tế của lượt mới;
không mặc định mọi phiên bản source đều có 148 cases.

Tests dùng fixtures/mocks; không thay kết quả đọc PostgreSQL/Qdrant thật.

## 6. Chạy reference preflight

Nhập đường dẫn thực tế đến hai file từ gói snapshot đã nhận:

```powershell
$issue224AssetsPath = Read-Host 'Đường dẫn đầy đủ tới assets.json'
$issue224IdsPath = Read-Host 'Đường dẫn đầy đủ tới candidate-ids.txt'

if (-not (Test-Path -LiteralPath $issue224AssetsPath -PathType Leaf)) {
    throw 'Không tìm thấy assets.json.'
}
if (-not (Test-Path -LiteralPath $issue224IdsPath -PathType Leaf)) {
    throw 'Không tìm thấy candidate-ids.txt.'
}

$issue224PreflightOutput = Join-Path $PWD.Path (
    'work/issue224-guide-preflight-' + [guid]::NewGuid().ToString('N')
)

& .\backend\.venv\Scripts\python.exe `
    .\scripts\audit_snapshot_1000.py `
    --assets "$issue224AssetsPath" `
    --candidate-ids "$issue224IdsPath" `
    --assets-sha256 '7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73' `
    --ids-sha256 '8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64' `
    --output "$issue224PreflightOutput"

$issue224PreflightExit = $LASTEXITCODE
Write-Host "Preflight exit code: $issue224PreflightExit"
Write-Host "Output: $issue224PreflightOutput"
```

Không tạo sẵn thư mục output; CLI yêu cầu thư mục mới.

Kỳ vọng khi reference hợp lệ:
- preflight.json được tạo.
- Reference validation passed.
- Tổng trạng thái blocked, exit code 2 vì CLI này không đọc DB/index.
- integrated_audit_performed=false.
- evaluation_gate_open=false.

Reference metadata không hợp lệ trả failed, exit code 1.
Hash/input không đọc được hoặc môi trường chưa sẵn sàng trả blocked,
exit code 2. Không diễn giải mọi exit code 2 là lỗi metadata.

## 7. Nhận PostgreSQL và kiểm restore

[Bàn giao PostgreSQL #201](https://github.com/Q-Anh2610/SE2026-T03/issues/201#issuecomment-7864689265).

Gói: issue201-postgres-handoff.zip.

SHA-256:

`3b2478280815f93e292b4d4e88116089ba14e88a5fb6a06f5dde467bfd8ecb88`

Dump SHA-256:

`b43f56006bbebbd8f3fca284207d2bca65a06b7a74e5f7d12db279af005cc59b`

Quy trình phía nhận:
1. Kiểm hash ZIP theo comment bàn giao.
2. Giải nén vào thư mục mới và kiểm CHECKSUMS.sha256.
3. Đọc README trong gói.
4. Restore vào DB test trống riêng; không dùng DB baseline/đang phục vụ.
5. Tạo reader bằng script của gói, đặt password riêng.
6. Chạy SQL đối chiếu bằng reader và lưu log, exit code.

Lượt đã kiểm dùng:
- Host/port: 127.0.0.1:18712.
- Database: test_issue201_received.
- Schema: issue201_ffe8ad5b9fb44355bdbd118678e0cc96.
- Table: assets.
- Reader: issue201_reader_ebdeef70ffd9.
- Migration: 0005.
- PostgreSQL nguồn: 17.9; máy nhận thực tế: 17.12.

Máy tái lập có thể dùng target khác nhưng phải ghi identity thực tế.
Không sao chép password hoặc URL private từ máy xuất.

Receipt máy xuất và bằng chứng máy nhận phải được phân biệt:
- Receipt máy xuất ghi kiểm restore và table row digests trên máy xuất.
- Bản ghi restore máy nhận của lượt đã bàn giao được lập hồi tố.
- Không có log pg_restore gốc hoặc timestamp restore chính xác
  cho lượt máy nhận đã bàn giao.
- Lượt tái lập mới cần lưu log/exit code và thời điểm ngay khi thực hiện.

## 8. Đọc PostgreSQL qua adapter

API công cụ:
read_postgres_metadata(target, password=..., max_rows=...).

Target phải chỉ rõ host, port, database, schema và user.
Adapter giới hạn target local, database test_ và schema cô lập.

Yêu cầu kết quả:
- Xác nhận database/user thực tế.
- READ ONLY và repeatable read trước khi SELECT assets.
- Đọc trong giới hạn; vượt giới hạn không coi là hoàn chỉnh.
- Có receipt UTC, counts và thông tin identity.
- Rollback và đóng connection khi thành công hoặc lỗi.
- Không ghi password vào evidence.

Helper đã sử dụng:
work/check_issue224_postgres.py, có trong gói bằng chứng.

Helper này còn chứa đường dẫn reference và target của lượt trên máy Huyền.
Trước khi tái lập, đọc và cấu hình lại cho máy nhận; không chạy nguyên
đường dẫn cũ hoặc coi đây là CLI audit tích hợp chính thức.

So metadata qua compare_metadata với fields/outside_policy rõ ràng:
- DB test riêng của snapshot: outside_policy=fail.
- DB dùng chung: report ngoài candidate riêng theo contract.
- Actual IDs trùng hoặc không hợp lệ luôn làm thất bại.
- Không chọn một bản từ các record trùng để che lỗi.

## 9. Nhận và đọc CLIP/E5 trên private copies

[Bàn giao index và guide #218](https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7849638659).

ZIP ghép: 33.546.883 bytes.

SHA-256:

`a5247b16cd26a2c2dc4cfad2a297c158dd8f7df4c9f78551fbb29747505055ca`

CLIP manifest SHA-256:

`8f14d72383ca0d390664be93d5d2ef19c31cb74749ec9b6b63636c96e30120cd`

E5 manifest SHA-256:

`1d61cdb9f0333b6ea895ed57ed6e80ff20f8cb96d3d774e2957ace0e44fcaca5`

| Profile | Collection | Named vector | Dimension | Distance |
|---|---|---|---:|---|
| CLIP | issue218_home_interior_1000_clip_v1 | clip_6f3a271647617274 | 512 | Cosine |
| E5 | issue218_home_interior_1000_e5_v1 | e5_5eff72d6a9d2bbb5 | 384 | Cosine |

Quy trình:
1. Kiểm transport/ZIP và checksum nội bộ theo guide #218.
2. Giữ gói nguồn riêng, không mở storage gốc.
3. Tạo private copy mới.
4. Kiểm inventory/hashes bản copy bằng nguồn trước khi mở.
5. Kiểm manifests/input hashes, reference binding, mapping và corpus provenance.
6. Đọc config/count/payload bằng adapter, with_vectors=false.
7. So metadata và runtime versions theo từng manifest.
8. Đóng clients; kiểm lại hashes nguồn và ghi thay đổi private copy.

Helper đã dùng:
work/check_issue224_indexes.py, có trong gói bổ sung.

Helper nhận đường dẫn private copy qua argument, nhưng đường dẫn gói
nguồn, reference và audit root vẫn là cấu hình theo máy Huyền.
Cần rà/cấu hình lại trước khi dùng trên máy khác.

Private copy đã mở có thể có .lock. Helper hiện yêu cầu inventory
trước mở khớp nguồn; dùng private copy mới cho lượt mới, không xóa
lock để ép guard thành công.

Report mới ghi timestamp bắt đầu/kết thúc từng lời gọi adapter
và thời điểm hoàn tất metadata comparison.
created_at_utc trong manifest không thay timestamp audit.

## 10. Metadata và runtime fields

- So chính xác kiểu dữ liệu và giá trị.
- Phân biệt missing, null, chuỗi rỗng và list rỗng.
- Giữ thứ tự list; không tự trim, dịch hoặc chuẩn hóa để làm khớp.
- Metadata nguồn và passage E5 được xét riêng.
- Corpus provenance/hash không đồng nghĩa tái tạo toàn bộ passage.

Lifecycle của lượt đã kiểm:
- Reference/index ingestion_status=PENDING.
- PostgreSQL ingestion_status=downloaded.
- DB model_path/checksum/model_version/index_version đều null.
- Index versions được kiểm theo manifest từng profile.
- Không ép versions DB bằng versions index.
- Checksum preview không được gán vào checksum model.

Xem field matrix để biết chính xác từng trường và chính sách.

## 11. Kiểm bằng chứng đã bàn giao

### Evidence trong repository

- [Summary bổ sung](../evidence/issue224-supplement/summary.json).
- [Index report có timestamp](../evidence/issue224-supplement/index-read-timestamped.json).
Tests audit: 148 passed trong 2,73 giây, exit code 0.
Log và JUnit XML được giữ ngoài Git, trong gói bằng chứng bổ sung:

[Gói bổ sung và checksum](https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7888083973).

- Tests audit: 148 passed trong 2,73 giây, exit code 0.
Log và JUnit XML được giữ ngoài Git trong
[gói bằng chứng bổ sung](https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7888083973).

- [Checksums bổ sung](../evidence/issue224-supplement/CHECKSUMS.sha256).
- [Backup receipt #201](../evidence/issue224-provenance/issue201-backup-receipt.json).
- [Bản ghi restore máy nhận](../evidence/issue224-provenance/receiver-restore-record.json).
- [PostgreSQL report](../evidence/issue224-provenance/postgres-read.json).
- [CLIP manifest](../evidence/issue224-provenance/clip-index-manifest.json).
- [E5 manifest](../evidence/issue224-provenance/e5-index-manifest.json).

Giữ report/summary cũ trong issue224-provenance làm lịch sử.
Dùng summary bổ sung để xem liên kết với lượt index có timestamp mới.

### Gói ban đầu

issue224-reconciliation-evidence.zip, 475.307 bytes.

SHA-256:

`a319ed908b356ec9289f0d51be3bed7ec3f29c142cdd0f5bafaea58a042adedd`

### Gói bổ sung

issue224-timestamp-supplement.zip, 117.071 bytes.

SHA-256:

`5d792c0f11622a827c8c73cb653f7719be8cea5f1fcc35c445ec0472a6733e90`

[Comment gửi đúng gói bổ sung](https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7888083973).

summary.json nằm ngay gốc ZIP bổ sung.

Kiểm ZIP bằng PowerShell:

```powershell
Get-FileHash -LiteralPath .\issue224-timestamp-supplement.zip -Algorithm SHA256
```

Sau khi giải nén vào thư mục mới, dùng Git Bash tại gốc gói để kiểm
các file theo CHECKSUMS.sha256:

```bash
sha256sum -c CHECKSUMS.sha256
```

Đây là lệnh checksum, không phải thao tác Git.
Nếu file thiếu hoặc hash sai, dừng và đối chiếu nguồn bàn giao.

## 12. Tổng hợp và xử lý sai lệch

Summary cần liên kết:
- Reference hashes/counts.
- Target và receipt PostgreSQL.
- Hash gói/dump và nguồn receipt restore.
- Manifests CLIP/E5 và report payload/config.
- Counts, IDs thiếu/thừa/trùng, metadata/runtime mismatches.
- Timestamp từng nguồn, source hashes và giới hạn nhất quán.

Tổng hợp bằng chứng đã lưu không đồng nghĩa chạy lại DB/index.
Không đổi cờ trong JSON lịch sử để tạo kết luận mới.

Nếu phát hiện mismatch:
1. Giữ evidence lần đầu.
2. Báo asset_id, field, nguồn và giá trị sai lệch.
3. Phối hợp owner xử lý ở bước riêng.
4. Audit lại bằng output mới hoặc ghi blocked rõ ràng.

Không sửa DB/payload trong bước audit, không rebuild/encode để
làm kết quả khớp và không tự mở gate đánh giá.

## 13. Xác nhận và bước đánh giá tiếp theo

- [Quỳnh Anh xác nhận phần PostgreSQL](https://github.com/Q-Anh2610/SE2026-T03/issues/224#issuecomment-7886709862).
- [Chi xác nhận phần index](https://github.com/Q-Anh2610/SE2026-T03/issues/224#issuecomment-7887118609).

Các xác nhận này là rà bằng chứng theo phạm vi, không thay formal
approval, CI hoặc kết quả benchmark.

Đoàn Thị Minh Khuê (@doanminhkhue25) đã xác nhận nhận đúng ZIP,
kiểm SHA-256 và 27/27 checksum nội bộ, tiếp nhận bằng chứng
đối chiếu chỉ đọc #224 cho phần dữ liệu #205:

https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7897535303

Việc kiểm cấu hình phục vụ trên stack đo và benchmark #205
được theo dõi riêng; không thuộc xác nhận metadata này.

Quality/latency/E2E tiếp tục theo các gate và đầu vào cuối của #205.

## 14. Tài liệu liên quan

- [Contract](../contracts/snapshot-1000-reconciliation-224.md).
- [Field matrix](../contracts/snapshot-1000-field-matrix-224.md).
- [Báo cáo chuẩn bị](../reports/issue224/preparation.md).
- [Báo cáo reconciliation](../reports/issue224/reconciliation.md).