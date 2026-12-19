# Nhận và kiểm chứng snapshot nội thất 1.000 asset — Issue #199

## 1. Snapshot và phạm vi

Snapshot bàn giao: `home-interior-1000-v1`, gồm đúng 1.000 asset: giữ nguyên 354 baseline và bổ sung 646 asset mới.

Phạm vi sử dụng: nội bộ học tập/nghiên cứu, phi thương mại. Đọc SOURCE_NOTICE.md và attribution.csv trong gói trước khi sử dụng.

Pool provisional 1.006 record là đầu vào lịch sử, không phải manifest cuối. Snapshot cuối bỏ School_Bench đang trả HTTP 404 và năm ID gần giống/biến thể; lý do và mapping đại diện nằm trong exclusions.csv. Không loại vĩnh viễn hoặc kết luận các mesh đồng nhất.

Snapshot mới không tự thay thế candidate 200, corpus E5, index hoặc cấu hình benchmark hiện hành.

## 2. Nhận gói

- [Comment bàn giao tại #199](https://github.com/Q-Anh2610/SE2026-T03/issues/199#issuecomment-7778763788).
- [issue199-home-interior-1000-v1.zip](https://github.com/user-attachments/files/36454232/issue199-home-interior-1000-v1.zip).
- [ZIP_SHA256SUMS.txt](https://github.com/user-attachments/files/36454256/ZIP_SHA256SUMS.txt).

SHA-256 ZIP:

`909ca80fadfb6082ec09515f26fc267ee0cbc263fc72d940e77ff32b075d02ad`

Lưu ZIP và ZIP_SHA256SUMS.txt cùng thư mục.

## 3. Kiểm checksum ZIP

Trong Git Bash, chuyển tới thư mục chứa hai file rồi chạy:

```bash
sha256sum -c ZIP_SHA256SUMS.txt
```

Chỉ tiếp tục khi hiện OK và exit code 0. Nếu hash không khớp, kiểm lại file tải về; không sửa hash tham chiếu để cho qua.

## 4. Giải nén và kiểm toàn gói

Giải nén ZIP vào thư mục mới. Mở Git Bash tại thư mục home-interior-1000-v1 trong gói rồi chạy:

```bash
sha256sum --quiet -c CHECKSUMS.sha256 \
  && echo "PASS: checksum toan goi"
```

Bảng checksum cấp gói gồm 1.041 mục. Checksum khớp xác nhận bytes file, không tự thay thế kiểm nội dung, điều kiện sử dụng hoặc nghiệm thu.

Kiểm thêm hai artifact chính:

```bash
sha256sum assets.json candidate-ids.txt
```

Hash kỳ vọng:

- assets.json: `7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73`
- candidate-ids.txt: `8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64`

## 5. Mapping và artifact sử dụng

Bên nhận dùng package-preview-map.csv:

- asset_id: định danh đối chiếu với assets.json và candidate-ids.txt.
- preview_path: đường dẫn tương đối từ gốc home-interior-1000-v1 đã giải nén.
- sha256, bytes, width, height: giá trị dùng để kiểm preview.

Không dùng current_local_path trong preview-map.csv làm đường dẫn trên máy bên nhận. File đó giữ nguyên đường dẫn máy chuẩn bị để truy vết provenance.

Các artifact chính:

- assets.json, candidate-ids.txt, snapshot-manifest.json: metadata, IDs, version và hashes.
- selection.csv, exclusions.csv, selection-rules.json: lựa chọn và lý do bỏ khỏi phiên bản này.
- attribution.csv, SOURCE_NOTICE.md: attribution, license URL và điều kiện sử dụng.
- package-preview-map.csv, previews/: mapping và ảnh trong gói.
- verification.json, provenance.json, package-verification.json: kết quả kiểm chứng và truy vết.
- evidence/license-resolution-002/: bằng chứng xử lý license.
- CHECKSUMS.sha256: kiểm toàn gói.

## 6. Kết quả kiểm chứng và giới hạn tái lập

Kiểm chứng local của bên chuẩn bị:

- 1.000 record hợp lệ; IDs và cặp source/source_id duy nhất.
- 1.000 preview đạt SHA-256, verify và decode.
- Hai lần build tạo ba đầu ra giống nhau từng byte.
- Đổi thứ tự input không làm thay đổi output.
- Giữ nguyên hash frozen manifest 200/354 và manifest provisional 1.006.

Lê Thị Linh Chi (@LLC536) và Vũ Nguyễn Quỳnh Anh (@Q-Anh2610) đã kiểm ZIP, checksum, schema, mapping và đọc đủ 1.000 preview. Hai bên đã so ba đầu ra lưu trong build-run1/build-run2, chưa chạy lại exporter.

build_snapshot.py và selection-rules.json còn tham chiếu đầu vào local lịch sử. Gói có kèm provisional input trong evidence/, nhưng chưa ghi nhận CLI tái xuất đã được chuyển thành quy trình chạy độc lập hoàn chỉnh từ ZIP. Không coi so sánh hai output có sẵn là chạy lại exporter.

Các bước kiểm checksum và preview local chạy offline; tải gói và truy cập liên kết nguồn cần mạng.

## 7. License và trạng thái review

20 cảnh báo license được xử lý cho phạm vi nội bộ đã xác nhận bằng bằng chứng archive đúng revision; giữ nguyên token nguồn và cảnh báo API lịch sử. Xem attribution.csv, SOURCE_NOTICE.md và evidence/license-resolution-002/.

CSV rà nguồn lịch sử giữ decision=pending. Kết quả lựa chọn nằm trong snapshot_selection_status, gồm selected_internal_research và omitted_current_version.

Reviewer của lượt rà là AI assistant; không ghi nhận human review. Các xác nhận kỹ thuật không chứng minh đã duyệt ngữ nghĩa thủ công toàn bộ asset hoặc thẩm định quyền sử dụng pháp lý.

## 8. Tiếp nhận và bước sau

- Vũ Nguyễn Quỳnh Anh (@Q-Anh2610) đã tiếp nhận đầu vào kỹ thuật PostgreSQL cho #201. [Xác nhận](https://github.com/Q-Anh2610/SE2026-T03/issues/199#issuecomment-7794188383).
- Lê Thị Linh Chi (@LLC536) đã tiếp nhận đầu vào kỹ thuật cho index riêng C5. [Xác nhận](https://github.com/Q-Anh2610/SE2026-T03/issues/199#issuecomment-7779230283).
- Đoàn Thị Minh Khuê (@doanminhkhue25) đã kiểm ZIP, 1.041 mục checksum, snapshot version, hashes và 1.000 IDs; xác nhận tiếp nhận cho kế hoạch đánh giá #205. Quality, latency và E2E được thực hiện sau khi nhận DB, Qdrant/index và biên bản đối chiếu trên cùng snapshot. [Xác nhận](https://github.com/Q-Anh2610/SE2026-T03/issues/199#issuecomment-7798928842).
- Trịnh Thị Thu Huyền (@TrinhHuyen05) tổng hợp bằng chứng, cập nhật tài liệu và xử lý góp ý PR #213.

Không ghi nhận nạp PostgreSQL, build/activate index hoặc benchmark đã hoàn thành từ việc nhận snapshot. Formal review, CI trên head cuối và merge PR được theo dõi riêng.

## 9. Tài liệu liên quan

- [Contract](../contracts/interior-snapshot-1000-199.md).
- [Dataset card](../dataset-card.md).
- [Báo cáo bàn giao hiện tại](../reports/issue199/snapshot-1000-handoff.md).
- [Báo cáo tiến độ lịch sử](../reports/issue199/snapshot-readiness.md).

Báo cáo tiến độ lịch sử phản ánh pool và các lượt kiểm tại thời điểm trước; không dùng các số pending cũ làm trạng thái hiện tại.