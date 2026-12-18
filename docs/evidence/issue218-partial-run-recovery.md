# C5 #218 — lượt partial và khôi phục vectors đã tạo

## Lượt thực tế đã dùng ngân sách

Chi tự chạy runner trong Git Bash từ source
`24f140ae23a7da72f96f78557229c1b330884a7c`, nhánh `feat/218-snapshot1000-index`.

- Plan SHA-256: `8924b8ce070d7e4bdbd603c077625c8670383e96d4ee08c012e372e951975350`.
- Authorization SHA-256: `60e33fad45044942458d6e9dbc4820543badfcca195bfcda613b38713ec6d6a1`.
- Output gốc: `data/processed/issue218/build-01/`, giữ nguyên để truy vết.
- `run-summary.json` SHA-256: `c4cf5434c9d7a7b47087c405680442a63c934e678d1dc6b7428a00b2042f57d8`.
- Status `partial`, `ValueError`, code `idempotency_changed`.
- Thời gian trong summary: 18/12/2026 14:54:33.403893 UTC đến14:56:25.966724 UTC,
  **112,562831 giây**. Peak process RSS **977.076.224 bytes**.
- CLIP asset encode attempts **1.000**, `clip/failure.json` ghi encoded **1.000**,
  failed-batch IDs rỗng, retries0. E5 passages **0**, query/image smoke encodes **0**,
  search attempts **0**. Không có gói bàn giao hoặc manifest index thành công.
- Summary ghi references/sources/cache/inputs/agreement preserved đều `true`
  tại cuối lượt đó. Thay đổi code khôi phục sau này có provenance riêng.

Trước lượt trên có preflight/run bị chặn bởi RAM; các lần đó chưa tạo run output
hoặc gọi model. Đã đóng ứng dụng nền và thu gọn working set VS Code, giữ terminal.
Warning deprecation `TRANSFORMERS_CACHE` không phải nguyên nhân lỗi idempotency.

## Nguyên nhân và bản sửa

Qdrant client1.15.1 local `_add_point` chuyển vector sang float32 trước cosine
normalization; `_update_point` tính norm của list Python qua float64 rồi gán lại.
V1 so fingerprint hai matrix RAM nên báo thay đổi dù cùng vectors được submit.
Fixture one-hot che khác biệt precision này.

Idempotency v2 vẫn dùng storage test mới, replay hai lần cùng vectors, đóng client
và mở lại sau mỗi lần. **Cả hai persisted snapshots phải khớp exact IDs/payload/
vectors submitted**. Fingerprints RAM được ghi làm quan sát, không yêu cầu chúng
giống nhau. Không round vectors, không nới L2 tolerance1e-5 và không encode lại.

Regression fixture dùng ba phần tử `float32(1/sqrt(3))`, phần còn lại0 cho cả
512D/384D, kiểm persisted exact và khác biệt RAM dự kiến. Chi chạy hai file
`test_snapshot_run.py`, `test_snapshot_index.py`: **38 passed in13.14s** cho
bản sửa idempotency trước khi bổ sung luồng adoption/recovery. Đây không phải
kết quả tests của toàn bộ code recovery bổ sung sau đó.

## Luồng khôi phục đang chuẩn bị

Không sửa source artifacts, receipts hoặc summary trong `build-01`. Plan recovery
pin external summary hash ở trên, raw plan/authorization/journals, inputs, toàn bộ
origin files và cold storage hashes; giữ OS locks để copy. Plan/preflight không
mở Qdrant clients hoặc nạp model.

Trong run được giao, helper adoption không nhận encoder: copy CLIP storage sang
output mới, đối chiếu đủ IDs/payload/dimension/finite/L2 và replay persisted
idempotency v2 trên storage riêng. Chỉ sau khi đạt mới ghi manifest/receipt C5.
Receipt ghi **0 asset encodes mới**, **1.000 reused vectors** và nguồn source/plan/
summary/storage cũ. Bằng chứng gốc nhỏ được đưa vào `origin-evidence/` trong gói.
CLIP model vẫn cần nạp lại trong process recovery để chạy text/image smoke;
không tạo lại1.000 asset vectors.

Ngân sách recovery dự kiến:

- CLIP asset images0; E5 passages1.000; CLIP text3, E5 text3, CLIP image1; search7.
- Tổng cả hai lượt: CLIP asset1.000 + E5 passage1.000 +7 query encodes =2.007,
  retries/downloads/warmups/benchmark0.
- Wall còn **3.487 giây** =3.600−ceil(112,562831), checkpoint policy giữ nguyên;
  không tự tăng lại thời gian về3.600 cho lượt recovery.
- Output mới đề xuất `data/processed/issue218/recovery-01/`; plan và authorization
  recovery riêng, source SHA sau commit mới. Không dùng lại authorization đã tiêu thụ.

Runner báo `used` cho lượt hiện tại và `aggregate_used` gồm lượt gốc. Giữ source
gốc của vectors trong manifest bên cạnh source code recovery; kiểm origin bytes
trước/sau. Authorization recovery có scope riêng, không nhận initial-build scope.

## Tests luồng recovery

Chi chạy lại hai file `test_snapshot_run.py`, `test_snapshot_index.py`:

- Lượt đầu sau bổ sung recovery:45 passed,1 failed in17.31s. Luồng recovery
  fixture hoàn tất nhưng ZIP thiếu `origin-evidence/run-summary.json`: bộ lọc
  loại mọi basename `run-summary.json` thay vì chỉ file summary ở gốc gói.
- Đã sửa đúng bộ lọc, giữ nguyên assertion kiểm hash summary gốc trong ZIP.
- Chạy lại cùng lệnh: **46 passed in16.88s**.

Bao gồm origins/hash/journals/payload mismatch, preflight không mở client/model,
adoption trước model load, CLIP asset encodes mới0, đúng E5/query budgets còn lại,
aggregate counts, origin bytes giữ nguyên và provenance gốc trong ZIP. Fixtures
chỉ dùng vectors/cache/authorization giả và storage test mới. Không cộng46 với38
hoặc các lượt trước vì có tests trùng.

## Recovery thực tế đã hoàn tất

Sau tests, Chi commit bản sửa tại `b1c349b9f66b35cb5002e7dcddb53d26694a5685`
và chạy recovery theo plan SHA-256
`1b4d320e19be8ffabf480ab48ae6a66f704b936e6d6428950454a38ddca27ed7`,
authorization SHA-256
`7b1c783d772d684756d00ed53b5150e055abbca3c48b4405dfda2c59268a4a7c`.

Output `recovery-01` có status **complete**: CLIP tái sử dụng 1.000 vectors,
E5 encode đủ 1.000 passages, 7 query encodes/7 searches; 5 success và
2 valid_empty đúng kỳ vọng. Cả hai profiles passed/1.000 points; mọi preservation
flag, gồm `origin_preserved`, đều true. Không encode lại CLIP asset images.

Gói ZIP SHA-256
`a5247b16cd26a2c2dc4cfad2a297c158dd8f7df4c9f78551fbb29747505055ca`
đã kiểm độc lập 2.045 checksum entries, không mismatch. Xem
[kết quả và ngân sách thực tế](issue218-c5-index-results.md),
[JSON bằng chứng](issue218-indexes-20261218.json) và
[hướng dẫn bàn giao](../guides/issue218-index-handoff.md).

Theo yêu cầu của Chi, chỉ chuẩn bị bàn giao #205 sau khi đủ đầu ra đã kiểm chứng;
không dùng kết quả này thay CI/review/merge hoặc reconciliation DB #224.
