# Bàn giao snapshot nội thất 1.000 asset — Issue #199

## 1. Trạng thái và phạm vi

Đã chuẩn bị và kiểm chứng danh sách kỹ thuật `home-interior-1000-v1`, gồm đúng 1.000 asset. Gói bàn giao đang được chuẩn bị; chưa ghi nhận nghiệm thu thành viên hoặc tái lập độc lập của bên nhận.

Phạm vi sử dụng đã được người phụ trách xác nhận: nội bộ học tập/nghiên cứu, phi thương mại.

Reviewer của lượt rà hiện tại: AI assistant; không ghi nhận human review.

Snapshot mới không tự thay thế candidate 200, corpus E5, index hoặc cấu hình benchmark hiện hành.

## 2. Thành phần và định danh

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

## 3. Kết quả kiểm chứng local

- SourceAdapter: 1.000 record hợp lệ, 0 record không hợp lệ.
- IDs và cặp source/source_id đều duy nhất.
- Đủ 1.000 preview local đạt kiểm SHA-256, verify và decode.
- Hai lần build tạo assets.json, candidate-ids.txt và snapshot-manifest.json giống nhau từng byte.
- Thay đổi thứ tự input không làm thay đổi output.
- Frozen manifest 200/354 và manifest provisional 1.006 giữ nguyên hash.

Bằng chứng: [verification JSON](../../evidence/issue199-snapshot-1000-verification.json).

Đây là kết quả kiểm chứng local trên artifact đang lưu, không phải lượt tải mới hoặc kết quả CI. Không suy ra PostgreSQL, payload index hoặc benchmark đã được cập nhật.

## 4. Nguồn, license và attribution

License nguồn trong danh sách 1.000 asset:

| Token | Số lượng |
|---|---:|
| by | 850 |
| by-nc | 114 |
| by-sa | 22 |
| by-nc-sa | 12 |
| cc0 | 2 |
| Tổng | 1.000 |

20 cảnh báo license được xử lý cho phạm vi nội bộ đã xác nhận bằng bằng chứng archive đúng revision, annotation từng object và preview đã lưu. Giữ nguyên token license nguồn và các cảnh báo mismatch/missing của API lịch sử.

Căn cứ phiên bản license được ghi tại [dataset card Objaverse đúng revision nguồn](https://huggingface.co/datasets/allenai/objaverse/blob/556637099bf4fa79ea7b239d0d9c328b8a2e9ac8/README.md). License database không thay thế license riêng của từng object.

Attribution, URL license, điều kiện NC/SA khi áp dụng và giới hạn sử dụng được ghi trong attribution.csv và SOURCE_NOTICE.md của gói artifact. Không suy rộng bằng chứng archive sang material phiên bản mới hoặc xác nhận quyền phân phối rộng.

## 5. Các trường hợp bỏ khỏi phiên bản này

Danh sách được chọn từ pool 1.006 record:

- School_Bench vẫn trả HTTP 404 khi kiểm tra lại: bỏ khỏi phiên bản hiện tại.
- Bốn nhóm preview gần giống giữ một asset_id đại diện mỗi nhóm: bỏ năm ID còn lại.

Đủ sáu trường hợp có lý do và mapping đại diện trong exclusions.csv của gói artifact. Không loại vĩnh viễn hoặc kết luận các mesh đồng nhất.

CSV rà nguồn lịch sử giữ decision=pending và các trường API đã quan sát. Lớp lựa chọn mới dùng snapshot_selection_status với selected_internal_research hoặc omitted_current_version; không dùng trạng thái này để suy ra nghiệm thu thành viên.

## 6. Artifact cần bàn giao

- assets.json, candidate-ids.txt và snapshot-manifest.json.
- selection.csv, exclusions.csv và selection-rules.json.
- attribution.csv và SOURCE_NOTICE.md.
- preview-map.csv và đủ preview theo package_relative_path.
- Báo cáo kiểm chứng, provenance và bằng chứng xử lý license.
- CHECKSUMS.sha256 của gói hoàn chỉnh và SHA-256 của ZIP.

Thư mục chuẩn bị local:

`work/issue199-source-license-MqBp1k/snapshot-selection-001/`

Bằng chứng xử lý license local:

`work/issue199-source-license-MqBp1k/license-resolution-002/`

Các đường dẫn work là vị trí trên máy chuẩn bị, không phải liên kết tải cho bên nhận. Preview-map hiện còn đường dẫn local; cần đóng gói preview theo package_relative_path trước khi bàn giao.

Công cụ tái xuất hiện dùng đầu vào local theo selection-rules.json. Chưa ghi nhận gói ZIP đủ điều kiện tái lập độc lập cho đến khi kèm đủ đầu vào và kiểm tra ở thư mục độc lập.

## 7. Phối hợp tiếp nhận

- Trịnh Thị Thu Huyền (@TrinhHuyen05): chuẩn bị snapshot, attribution, gói preview và bằng chứng.
- Vũ Nguyễn Quỳnh Anh (@Q-Anh2610): đề nghị đối chiếu schema/định danh trước bước nạp PostgreSQL.
- Lê Thị Linh Chi (@LLC536): đề nghị đối chiếu metadata, preview và mapping trước bước build index.
- Đoàn Thị Minh Khuê (@doanminhkhue25): đề nghị tiếp nhận snapshot version, IDs và hash cho kế hoạch đánh giá.

### Trạng thái đóng gói và bàn giao

- Tên gói: `issue199-home-interior-1000-v1.zip`.
- Thư mục local: `work/issue199-package-8d9821575ca5/`.
- SHA-256 ZIP: `909ca80fadfb6082ec09515f26fc267ee0cbc263fc72d940e77ff32b075d02ad`.
- Kiểm SHA-256, verify và decode preview: 1.000/1.000 PASS.
- Kiểm checksum 1.041 file trong gói bằng script: PASS.
- Đối chiếu toàn bộ file trong ZIP với bản trước đóng gói: PASS.
- Script đóng gói kết thúc với exit code 0.
- Kiểm checksum toàn gói và ZIP bằng Git Bash: PASS.
- Bằng chứng: package-verification.json, CHECKSUMS.sha256 và ZIP_SHA256SUMS.txt.
- Link/kênh nhận gói: chưa bổ sung.
- Kiểm chứng độc lập của bên nhận: chưa ghi nhận.
- Nghiệm thu thành viên: chưa ghi nhận.

## 8. Tài liệu liên quan

- [Contract snapshot 1.000 asset](../../contracts/interior-snapshot-1000-199.md).
- [Dataset card](../../dataset-card.md).