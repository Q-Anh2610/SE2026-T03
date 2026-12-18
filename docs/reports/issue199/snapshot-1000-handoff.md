# Bàn giao snapshot nội thất 1.000 asset — Issue #199

## 1. Trạng thái và phạm vi

Đã chuẩn bị, kiểm chứng kỹ thuật và bàn giao gói `home-interior-1000-v1`, gồm đúng 1.000 asset.

Lê Thị Linh Chi (@LLC536), Vũ Nguyễn Quỳnh Anh (@Q-Anh2610) và Đoàn Thị Minh Khuê (@doanminhkhue25) đã xác nhận tiếp nhận đầu vào kỹ thuật theo phạm vi riêng. Các xác nhận và giới hạn được ghi tại mục 8.

Đã bổ sung thống kê coverage metadata và phân bố category nguồn trên đúng manifest đã bàn giao. PR #213 đang được review; formal approval, CI trên head cuối, merge và nghiệm thu tổng thể được theo dõi riêng.

Phạm vi sử dụng đã được người phụ trách xác nhận: nội bộ học tập/nghiên cứu, phi thương mại.

Reviewer của lượt rà dữ liệu và thống kê coverage: AI assistant; không ghi nhận human review. Kiểm chứng kỹ thuật của thành viên được ghi riêng.

Snapshot mới không tự thay thế candidate 200, corpus E5, index hoặc cấu hình benchmark hiện hành.

## 2. Thành phần và định danh

- Snapshot version: `home-interior-1000-v1`.
- Giữ nguyên toàn bộ 354 record baseline, bao gồm 200 record đã đóng băng.
- Bổ sung 646 record mới.
- Tổng cộng 1.000 record, 1.000 asset IDs và 1.000 cặp source/source_id duy nhất.
- Selection recipe: `archive-cc-internal-research-representatives-v1`.
- Source revision Objaverse: `556637099bf4fa79ea7b239d0d9c328b8a2e9ac8`.
- Source commit chuẩn bị inventory: `6550813eeebf4dbf3f3bd18a673a45c3170512d1`.

SHA-256 của assets.json:

`7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73`

SHA-256 của candidate-ids.txt:

`8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64`

assets.json được ghi UTF-8 không BOM, LF, indent=2, có newline cuối file và sắp xếp theo asset_id.

Pool provisional 1.006 record là đầu vào lịch sử, không phải manifest cuối. Frozen manifest 200/354 và manifest provisional giữ nguyên hash.

## 3. Kết quả kiểm chứng local của bên chuẩn bị

- SourceAdapter: 1.000 record hợp lệ, 0 record không hợp lệ.
- Asset IDs và cặp source/source_id đều duy nhất.
- Đủ 1.000 preview local đạt kiểm SHA-256, giới hạn ảnh, verify và decode.
- Hai lần build tạo assets.json, candidate-ids.txt và snapshot-manifest.json giống nhau từng byte.
- Thay đổi thứ tự input không làm thay đổi output.
- Script đóng gói kiểm checksum 1.041 file cấp gói đạt.
- Toàn bộ file trong ZIP khớp bytes với bản trước đóng gói.
- Kiểm checksum toàn gói và ZIP bằng Git Bash đạt.
- Script đóng gói kết thúc với exit code 0.

Bằng chứng nhỏ trong repository: [verification JSON](../../evidence/issue199-snapshot-1000-verification.json).

Bằng chứng đóng gói gồm package-verification.json và CHECKSUMS.sha256 trong gói, cùng ZIP_SHA256SUMS.txt được bàn giao bên ngoài ZIP.

Các kết quả trên thuộc các lượt kiểm chứng local đã lưu bằng chứng; không ghi thành lượt tải preview mới hoặc kết quả CI. CI của PR #213 được theo dõi riêng trên từng head.

## 4. Coverage metadata và phân bố category nguồn

### Phương pháp thống kê

Thống kê offline trên đúng assets.json gồm 1.000 record, SHA-256:

`7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73`

Không sửa metadata hoặc tự gán category. Reviewer: AI assistant.

Quy tắc phân loại:

- missing: không có key.
- null: có key nhưng giá trị là null.
- empty: chuỗi rỗng/chỉ whitespace hoặc list/dict rỗng.
- present: các giá trị còn lại; số 0 và false vẫn được tính có giá trị.
- List không rỗng được tính present; không suy ra từng phần tử đều hữu ích.

Coverage chỉ phản ánh có giá trị trong metadata, không xác nhận nội dung chính xác.

### Coverage 18 trường

| Trường | Có giá trị | Missing | Null | Empty | Coverage |
|---|---:|---:|---:|---:|---:|
| asset_id | 1000 | 0 | 0 | 0 | 100.0% |
| source | 1000 | 0 | 0 | 0 | 100.0% |
| source_id | 1000 | 0 | 0 | 0 | 100.0% |
| source_url | 1000 | 0 | 0 | 0 | 100.0% |
| author | 1000 | 0 | 0 | 0 | 100.0% |
| license | 1000 | 0 | 0 | 0 | 100.0% |
| name | 1000 | 0 | 0 | 0 | 100.0% |
| description | 727 | 0 | 0 | 273 | 72.7% |
| tags | 793 | 0 | 0 | 207 | 79.3% |
| category | 828 | 0 | 172 | 0 | 82.8% |
| thumbnail_path | 1000 | 0 | 0 | 0 | 100.0% |
| model_path | 0 | 0 | 1000 | 0 | 0.0% |
| formats | 1000 | 0 | 0 | 0 | 100.0% |
| face_count | 1000 | 0 | 0 | 0 | 100.0% |
| checksum | 0 | 0 | 1000 | 0 | 0.0% |
| ingestion_status | 1000 | 0 | 0 | 0 | 100.0% |
| model_version | 0 | 0 | 1000 | 0 | 0.0% |
| index_version | 0 | 0 | 1000 | 0 | 0.0% |

Tổng present/missing/null/empty của mỗi trường bằng 1.000.

Các trường định danh, tác giả, license, tên và URL preview đều có giá trị trong manifest. Có 273 description rỗng, 207 tags rỗng và 172 category null.

model_path, checksum, model_version và index_version đều null. Không điền các trường này để suy ra model đã tải, checksum model đã kiểm hoặc index đã được triển khai. Checksum preview được lưu và kiểm qua mapping riêng.

formats và face_count có giá trị không chứng minh đã tải các định dạng model hoặc kiểm chứng hình học.

### Phân bố category nguồn

Đếm đúng chuỗi nguồn; không trim, dịch, gộp hoặc thay bằng nhãn curation. Chuỗi trong bảng được biểu diễn bằng JSON để nhìn rõ whitespace nếu có.

- Số giá trị category nguồn khác nhau, không rỗng: 10.
- Số record có giá trị category: 828.
- Số record không có giá trị category: 172, đều là null.

| Category nguồn | Số record | Tỷ lệ trên 1.000 |
|---|---:|---:|
| "furniture-home" | 491 | 49.1% |
| "architecture" | 141 | 14.1% |
| "electronics-gadgets" | 64 | 6.4% |
| "art-abstract" | 42 | 4.2% |
| "food-drink" | 33 | 3.3% |
| "cultural-heritage-history" | 25 | 2.5% |
| "fashion-style" | 23 | 2.3% |
| "animals-pets" | 7 | 0.7% |
| "cars-vehicles" | 1 | 0.1% |
| "characters-creatures" | 1 | 0.1% |

Tổng phân bố có category và 172 record không có category bằng 1.000. Các nhãn ngoài furniture-home được giữ nguyên theo nguồn, không tự đổi thành nhãn nội thất.

Category nguồn có thể thiếu, rộng hoặc không phản ánh chính xác đối tượng trong preview; không coi đây là ground truth. Phân bố không đều và số giá trị category khác nhau không chứng minh các lớp độc lập. Không dùng category nguồn thay reviewed_category_vi.

Bằng chứng và phương pháp chi tiết:

- [Báo cáo coverage metadata và category nguồn](metadata-coverage.md).
- [JSON bằng chứng coverage](../../evidence/issue199-metadata-coverage.json).

Thống kê bổ sung được tạo từ metadata giữ nguyên; không thay đổi ZIP hoặc hashes đã bàn giao.

## 5. Nguồn, license và attribution

License nguồn trong danh sách 1.000 asset:

| Token | Số lượng |
|---|---:|
| by | 850 |
| by-nc | 114 |
| by-sa | 22 |
| by-nc-sa | 12 |
| cc0 | 2 |
| Tổng | 1.000 |

20 cảnh báo license được xử lý cho phạm vi nội bộ đã xác nhận bằng bằng chứng archive đúng revision, annotation từng object và preview đã lưu. Token license nguồn và các cảnh báo mismatch/missing của API lịch sử được giữ nguyên.

Căn cứ phiên bản license được ghi tại [dataset card Objaverse đúng revision nguồn](https://huggingface.co/datasets/allenai/objaverse/blob/556637099bf4fa79ea7b239d0d9c328b8a2e9ac8/README.md). License database không thay thế license riêng của từng object.

Attribution, URL license, điều kiện NC/SA khi áp dụng và giới hạn sử dụng được ghi trong attribution.csv, SOURCE_NOTICE.md và evidence/license-resolution-002/ của gói.

Không suy rộng bằng chứng archive sang material phiên bản mới hoặc xác nhận quyền phân phối rộng. Xác nhận tiếp nhận kỹ thuật của thành viên không thay việc thẩm định quyền sử dụng pháp lý.

## 6. Các trường hợp bỏ khỏi phiên bản này

Danh sách được chọn từ pool 1.006 record:

- School_Bench vẫn trả HTTP 404 khi kiểm tra lại: bỏ khỏi phiên bản hiện tại.
- Bốn nhóm preview gần giống giữ một asset_id đại diện mỗi nhóm: bỏ năm ID còn lại.

Đủ sáu trường hợp có lý do và mapping đại diện trong exclusions.csv của gói. Không loại vĩnh viễn hoặc kết luận các mesh đồng nhất.

CSV rà nguồn lịch sử giữ decision=pending và các trường API đã quan sát. Lớp lựa chọn mới dùng snapshot_selection_status với selected_internal_research hoặc omitted_current_version; không dùng trạng thái này để suy ra nghiệm thu thành viên.

## 7. Gói bàn giao và hướng dẫn kiểm tra

### Thông tin gói

- Tên gói: `issue199-home-interior-1000-v1.zip`.
- SHA-256 ZIP: `909ca80fadfb6082ec09515f26fc267ee0cbc263fc72d940e77ff32b075d02ad`.
- [Comment bàn giao tại #199](https://github.com/Q-Anh2610/SE2026-T03/issues/199#issuecomment-7778763788).
- [Tải ZIP snapshot](https://github.com/user-attachments/files/36454232/issue199-home-interior-1000-v1.zip).
- [Tải ZIP_SHA256SUMS.txt](https://github.com/user-attachments/files/36454256/ZIP_SHA256SUMS.txt).

Gói được lưu ngoài Git. Không cần có các thư mục work trên máy chuẩn bị để kiểm checksum và đọc preview đã đóng gói.

### Artifact chính trong gói

- assets.json, candidate-ids.txt và snapshot-manifest.json.
- selection.csv, exclusions.csv và selection-rules.json.
- attribution.csv và SOURCE_NOTICE.md.
- package-preview-map.csv và thư mục previews/.
- preview-map.csv giữ mapping local lịch sử để truy vết.
- verification.json, provenance.json và package-verification.json.
- evidence/license-resolution-002/ và provisional input trong evidence/.
- build-run1/ và build-run2/ lưu các đầu ra của hai lần build.
- CHECKSUMS.sha256 của gói hoàn chỉnh.

Báo cáo coverage và JSON coverage được bổ sung trong repository sau khi đóng gói. Không sửa ZIP đã bàn giao để thêm tài liệu này; liên kết báo cáo được ghi tại mục 4.

### Mapping dùng trên máy bên nhận

Bên nhận dùng package-preview-map.csv. Cột preview_path là đường dẫn tương đối từ gốc thư mục home-interior-1000-v1 sau giải nén; đối chiếu bằng asset_id, sha256, bytes, width và height.

Không dùng current_local_path trong preview-map.csv làm đường dẫn trên máy bên nhận. File này giữ nguyên thông tin máy chuẩn bị để truy vết provenance.

### Kiểm checksum

Lưu ZIP và ZIP_SHA256SUMS.txt cùng thư mục. Từ thư mục đó, chạy trong Git Bash:

```bash
sha256sum -c ZIP_SHA256SUMS.txt
```

Sau khi giải nén vào thư mục mới, chạy từ thư mục home-interior-1000-v1:

```bash
sha256sum --quiet -c CHECKSUMS.sha256 \
  && echo "PASS: checksum toan goi"
```

Kiểm thêm hai artifact chính:

```bash
sha256sum assets.json candidate-ids.txt
```

Đối chiếu với hash tại mục 2. Checksum khớp xác nhận tính toàn vẹn bytes, không tự thay thế kiểm nội dung, điều kiện sử dụng hoặc nghiệm thu.

### Vị trí local để truy vết

- Snapshot chuẩn bị: `work/issue199-source-license-MqBp1k/snapshot-selection-001/`.
- Bằng chứng license: `work/issue199-source-license-MqBp1k/license-resolution-002/`.
- Gói đã tạo: `work/issue199-package-8d9821575ca5/`.

Các đường dẫn local trên không phải yêu cầu bố trí thư mục của bên nhận.

## 8. Phối hợp và xác nhận tiếp nhận

### Bên chuẩn bị

Trịnh Thị Thu Huyền (@TrinhHuyen05) chuẩn bị snapshot, attribution, preview, gói bàn giao và bằng chứng; tổng hợp phản hồi, bổ sung thống kê coverage và cập nhật tài liệu trong PR #213.

### Embedding/retrieval

Lê Thị Linh Chi (@LLC536) xác nhận đã kiểm gói và tiếp nhận đầu vào kỹ thuật của home-interior-1000-v1 cho index riêng C5.

Phạm vi kiểm đã ghi nhận:

- ZIP khớp SHA-256 công bố; 1.041 mục checksum cấp gói đều khớp.
- SourceAdapter nhận 1.000 record hợp lệ, 0 lỗi, metadata không thay đổi sau chuẩn hóa.
- Asset IDs và cặp source/source_id duy nhất.
- package-preview-map.csv ánh xạ đủ 1.000 ID tới 1.000 preview; đường dẫn tương đối, checksum, dung lượng, dimensions và decode đều đạt.
- Giữ nguyên 354 baseline, gồm candidate200; attribution phủ đủ 1.000 ID.
- Ba đầu ra lưu trong build-run1/build-run2 giống nhau từng byte; chưa chạy lại exporter.

[Bằng chứng xác nhận của Lê Thị Linh Chi (@LLC536)](https://github.com/Q-Anh2610/SE2026-T03/issues/199#issuecomment-7779230283).

### API/PostgreSQL

Vũ Nguyễn Quỳnh Anh (@Q-Anh2610) xác nhận đã kiểm gói và tiếp nhận đầu vào kỹ thuật cho bước PostgreSQL tại #201.

Phạm vi kiểm đã ghi nhận:

- ZIP và 1.041 mục checksum trong gói đều khớp.
- SourceAdapter nhận 1.000 record hợp lệ, 0 lỗi, metadata không thay đổi sau chuẩn hóa.
- Asset IDs và cặp source/source_id duy nhất; kiểm giới hạn trường ORM chưa thấy xung đột.
- Mapping, checksum, dung lượng, dimensions và decode đủ 1.000 preview đều đạt.
- Giữ nguyên metadata 354 baseline, gồm candidate200; attribution phủ đủ 1.000 ID.
- Ba đầu ra lưu trong build-run1/build-run2 giống nhau từng byte; chưa chạy lại exporter.

Không còn điểm chặn tiếp nhận đầu vào API/DB trong phạm vi đã kiểm. Không cần thêm vòng xác nhận schema nếu artifact không thay đổi. Phần nạp PostgreSQL, transaction, chạy lại và kiểm API được thực hiện tại #201; chưa ghi nhận đã hoàn tất từ xác nhận này.

[Bằng chứng xác nhận của Vũ Nguyễn Quỳnh Anh (@Q-Anh2610)](https://github.com/Q-Anh2610/SE2026-T03/issues/199#issuecomment-7794188383).

Vũ Nguyễn Quỳnh Anh (@Q-Anh2610) yêu cầu bổ sung coverage metadata, phân bố category nguồn và giới hạn vào dataset card/báo cáo trước khi chốt review. Phần thống kê đã được bổ sung tại mục 4 và các tài liệu liên quan.

[Góp ý review về coverage và tài liệu](https://github.com/Q-Anh2610/SE2026-T03/pull/213#issuecomment-7809256734).

### Đánh giá

Đoàn Thị Minh Khuê (@doanminhkhue25) đã tải gói và đối chiếu PR #213 tại head `5ae6a10021f88594f792f7744efedf635e23bb19`.

Phạm vi kiểm đã ghi nhận:

- ZIP khớp ZIP_SHA256SUMS.txt và hash công bố.
- Đã tính lại SHA-256 cho 1.041/1.041 file trong CHECKSUMS.sha256; bảng checksum bao phủ toàn bộ file dữ liệu trong gói.
- Snapshot version là home-interior-1000-v1; hashes của assets.json và candidate-ids.txt khớp PR và snapshot manifest.
- Đủ 1.000 candidate IDs duy nhất, khớp toàn bộ ID và thứ tự trong assets.json.
- Manifest có 1.000 record và 1.000 cặp source/source_id duy nhất.

Đã xác nhận tiếp nhận version và danh sách IDs làm đầu vào cho kế hoạch đánh giá #205 trong phạm vi nội bộ học tập/nghiên cứu, phi thương mại.

Lượt đo quality, latency và E2E sẽ bắt đầu sau khi DB, Qdrant/index và biên bản đối chiếu manifest–DB–index được bàn giao trên cùng snapshot. Xác nhận này không ghi nhận các phép đo đã hoàn tất.

[Bằng chứng xác nhận của Đoàn Thị Minh Khuê (@doanminhkhue25)](https://github.com/Q-Anh2610/SE2026-T03/issues/199#issuecomment-7798928842).

## 9. Giới hạn và phần còn lại

- Coverage metadata và phân bố category nguồn đã được thống kê trong metadata-coverage.md và đồng bộ vào dataset card. Có 273 description rỗng, 207 tags rỗng và 172 category null; không tự điền dữ liệu để tăng coverage.
- Category nguồn không phải ground truth; phân bố không đều và không chứng minh các lớp độc lập.
- Lê Thị Linh Chi (@LLC536) và Vũ Nguyễn Quỳnh Anh (@Q-Anh2610) kiểm tính toàn vẹn, schema, định danh, mapping và khả năng đọc ảnh. Đoàn Thị Minh Khuê (@doanminhkhue25) kiểm tính toàn vẹn, version, hashes và tập IDs cho kế hoạch đánh giá.
- Không suy ra các bên đã duyệt ngữ nghĩa thủ công toàn bộ asset hoặc thẩm định quyền sử dụng pháp lý.
- Lê Thị Linh Chi (@LLC536) và Vũ Nguyễn Quỳnh Anh (@Q-Anh2610) đã đối chiếu các đầu ra build có sẵn, chưa chạy lại exporter; phản hồi của Đoàn Thị Minh Khuê (@doanminhkhue25) không ghi nhận chạy lại exporter.
- build_snapshot.py và selection-rules.json còn tham chiếu đầu vào local lịch sử; chưa ghi nhận quy trình tái xuất độc lập hoàn chỉnh từ ZIP.
- Snapshot mới chưa tự có benchmark labels; không dùng score candidate200 để mô tả chất lượng bộ 1.000.
- Chưa ghi nhận hoàn thành nạp PostgreSQL, build/activate index, đối chiếu DB–payload hoặc benchmark từ các xác nhận bàn giao.
- Xác nhận tiếp nhận kỹ thuật không thay formal approval của PR #213.
- Required checks trên head cuối, formal review, merge và nghiệm thu tổng thể được theo dõi riêng.

## 10. Tài liệu liên quan

- [Contract snapshot 1.000 asset](../../contracts/interior-snapshot-1000-199.md).
- [Dataset card](../../dataset-card.md).
- [Guide nhận và kiểm chứng gói](../../guides/interior-snapshot-1000-199.md).
- [Báo cáo coverage metadata và category nguồn](metadata-coverage.md).
- [Coverage JSON](../../evidence/issue199-metadata-coverage.json).
- [Báo cáo tiến độ lịch sử](snapshot-readiness.md).
- [Verification JSON](../../evidence/issue199-snapshot-1000-verification.json).
- [PR #213](https://github.com/Q-Anh2610/SE2026-T03/pull/213).
- [Issue #199](https://github.com/Q-Anh2610/SE2026-T03/issues/199).