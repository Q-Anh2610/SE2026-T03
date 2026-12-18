# Tiến độ snapshot nội thất 1.000 asset — Issue #199

> Báo cáo lịch sử của giai đoạn pool provisional, trước khi hoàn tất rà nguồn và đóng gói snapshot 1.000 asset. Các số pending/hold và “việc tiếp theo” bên dưới phản ánh thời điểm ghi nhận, không phải trạng thái hiện tại. Xem [báo cáo bàn giao mới](snapshot-1000-handoff.md) và [guide nhận gói](../../guides/interior-snapshot-1000-199.md) để biết kết quả và xác nhận tiếp nhận mới nhất.

Ngày ghi nhận: 16/12/2026. Trạng thái: pool dự kiến, chưa nghiệm thu hoặc đóng băng `home-interior-1000-v1`.

Source baseline: `6550813eeebf4dbf3f3bd18a673a45c3170512d1`. Reviewer cho các lượt AI được mô tả bên dưới: `AI assistant`; không ghi nhận human review hoặc xác nhận tiếp nhận của thành viên khác.

## Dữ liệu và bằng chứng hiện có

| Nội dung | Kết quả và giới hạn |
|---|---|
| Pool dự kiến | 1.006 record: 354 baseline và 652 candidate keep nội dung sơ bộ |
| Quan hệ baseline | Bộ 200 là tập con của 354; hợp có 354 record, không phải 554 |
| Schema và định danh | 1.006 valid, 0 invalid; asset IDs và cặp source/source_id duy nhất |
| Metadata archive | 1.006 record khớp UID, tên, tác giả, token license và URL nguồn trong annotation đã lưu |
| Nguồn cho 652 candidate mới | Đối chiếu candidates.json với annotation trong 4 shard cache đã kiểm SHA-256, revision `556637099bf4fa79ea7b239d0d9c328b8a2e9ac8` |
| Preview baseline | Gói có 366 checksum entries và 354/354 preview đạt kiểm hash/verify/decode; exit code 0 |
| Preview mới | 652 preview đạt kiểm hash, giới hạn ảnh, verify/decode trong lượt kiểm riêng |
| Đối chiếu nguồn online | 400 phản hồi API; 395 token license khớp, 1 lệch, 4 thiếu license hiện tại |
| Chưa kiểm online thành công | 606 record: 401 bị HTTP 429; 402–1.006 chưa gọi nguồn |
| Attribution | Đủ 1.006 bản nháp; không thay xác nhận license hoặc phạm vi sử dụng/phân phối |
| Khác tên/tác giả | 56 record; cùng UID asset và UID tài khoản tác giả trong archive và phản hồi API đã lưu |
| Trạng thái chấp nhận cuối | 0 record được đánh dấu accepted; toàn bộ decision vẫn pending |

Các kết quả trên thuộc những lượt kiểm riêng. Không sửa báo cáo lịch sử để gộp chúng thành một lượt chạy mới hoặc coi bằng chứng archive là kiểm tra nguồn hiện tại.

Manifest provisional giữ SHA-256:

```text
065822f55f42dafd126fafe6ab849f0e1b2585c105bc50a189098f1707d852ae
```

Manifest 200/354 vẫn giữ nguyên hash:

```text
200: 9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd
354: 93f65237ca51060aad75f0f672b2b16f76c89a64dce64d7473791f428e944614
```

## Năm vấn đề license được giữ pending

| Record | Tên trong manifest | Bằng chứng đã lưu | Hướng xử lý |
|---|---|---|---|
| 55 | 70s retro lamp | API không cung cấp license; archive có token by | Giữ pending, cần bằng chứng nguồn/license phù hợp phạm vi sử dụng |
| 115 | Bangku / Chair | API không cung cấp license; archive có token by | Giữ pending, chưa dùng token lịch sử làm xác nhận hiện tại |
| 356 | Bed Version 03 | Archive by; API hiện trả st, nhãn Standard | Giữ pending, đối chiếu khác biệt và phạm vi sử dụng; không ghi đè token nguồn |
| 368 | Small Wooden Cabinet | API không cung cấp license; archive có token by | Giữ pending, cần đối chiếu nguồn/license khi truy cập lại được |
| 382 | Wooden floor lamp. (FREE) | API không cung cấp license; archive có token by | Giữ pending; tên có FREE không thay thế bằng chứng license |

Đã ghi hướng xử lý và trạng thái hold riêng trong CSV; attribution của năm record được gắn HOLD. Không kết luận quyền sử dụng hoặc phân phối từ các token này, không tự sửa metadata nguồn và không loại vĩnh viễn asset chỉ vì nguồn tạm thời không truy cập được.

## Sàng lọc nghi trùng preview offline

Đã đọc 1.006 preview local, đối chiếu SHA-256 với mapping bằng chứng và tính hai fingerprint 64-bit: horizontal dHash và mean aHash. Cặp được đưa ra xem khi khoảng cách dHash <= 2 và aHash <= 6; ảnh được resize toàn khung, không crop. Đây là ngưỡng sàng lọc, không phải quy tắc gộp asset.

- Không có nhóm trùng bytes SHA-256.
- Có 82 cặp qua ngưỡng; AI assistant xem đủ 82 cặp qua 21 contact sheets.
- 76 cặp có đối tượng hoặc thiết kế nhìn thấy khác nhau.
- 6 cặp còn nghi giống nhau, tạo 4 nhóm gồm 9 asset cần kiểm tiếp.

| Nhóm cần đối chiếu | Record trong pool | Điểm cần làm rõ |
|---|---|---|
| Đèn chùm Favourite trắng | 237, 306 | Preview rất giống nhưng tên/mã sản phẩm khác |
| Đèn nhiều vòng Odeon Light | 556, 635, 738 | Preview rất giống; có mã 3885/25LA và 3885/25LG |
| Bàn thấp | 832, 870 | Hình dạng/bố cục giống; màu mặt bàn hoặc thảm khác |
| Đèn tường Loft It | 966, 988 | Preview rất giống; mã WH và BL khác |

Chưa gộp hoặc xóa ID. Việc xem các cặp sàng lọc không thay thế rà phạm vi nội dung toàn bộ 1.006 ảnh; không chứng minh đã tìm hết near-duplicate và không kiểm hình học/mesh.

Năm record license và chín record nghi giống preview không giao nhau: tổng 14 ID có hold. Nếu giữ cả 14 ngoài lựa chọn cuối thì pool còn tối đa 992 record. Đây là giới hạn số học, chưa phải số accepted; cần xử lý các hold hoặc bổ sung candidate nếu vẫn thiếu sau khi chốt lựa chọn.

## Artifact local

Đường dẫn dưới đây nằm ngoài Git, tính từ repository root; không thể suy ra người nhận đã có chúng chỉ từ việc đọc PR:

- `work/issue199-rereview-sets-001/candidate-manifest.provisional.json`: pool chưa phát hành.
- `work/issue199-source-license-MqBp1k/source-license-review.csv`: kết quả API, phần rà offline, attribution nháp và các hold riêng.
- `work/issue199-source-license-MqBp1k/offline-metadata-review-001/`: đối chiếu archive và attribution ban đầu.
- `work/issue199-source-license-MqBp1k/online-review-run-001/`: các lượt gọi nguồn, lỗi HTTP 429 và vấn đề license.
- `work/issue199-source-license-MqBp1k/offline-license-followup-001/`: hướng xử lý năm vấn đề license, 14 ID hold, backup CSV trước/sau và kiểm chứng mới nhất.
- `work/issue199-source-license-MqBp1k/offline-duplicate-screen-001/`: fingerprints, quyết định 82 cặp, 4 nhóm pending, contact sheets và checksum.

## Môi trường, kiểm tra và giới hạn

Windows 11, Git Bash/PowerShell; Python 3.13.17, Pillow 13.0.0, Git 2.56.0.windows.4. Lượt xử lý hold và so ảnh chạy offline; không gọi mạng, không chạy lại PostgreSQL, không tải preview, không mở index hoặc chạy benchmark.

Đã đối chiếu metadata nguồn trước/sau, hash manifest, bằng chứng API lưu và checksums artifact. Source và test sản phẩm không thay đổi; không chạy lại pytest và không tuyên bố CI đạt. Công cụ xử lý lượt này là helper local trong work/Codex outputs, chưa phải exporter snapshot dùng chung đã đưa vào PR.

## Việc tiếp theo

1. Khi API cho phép, kiểm tiếp từ record 401 theo lượt 50, một request mỗi lần và khoảng cách 5 giây; lưu kết quả trước khi sang lượt mới.
2. Đối chiếu năm vấn đề license và bốn nhóm nghi trùng/biến thể bằng nguồn phù hợp, giữ nguyên bằng chứng cũ.
3. Hoàn tất rà phạm vi toàn snapshot; chốt danh sách đạt ít nhất 1.000 asset đáp ứng đầy đủ tiêu chí.
4. Xuất manifest/provenance/attribution và kiểm tính tái lập hai lần theo bytes, chuẩn bị gói ngoài Git sau khi chốt phạm vi bàn giao.
5. Bàn giao cùng version, IDs và manifest hash cho Vũ Nguyễn Quỳnh Anh (@Q-Anh2610), Lê Thị Linh Chi (@LLC536) và Đoàn Thị Minh Khuê (@doanminhkhue25); ghi xác nhận thực tế, PR/CI/review/merge theo quy trình.

Xem [hướng dẫn chuẩn bị bàn giao](../../guides/interior-snapshot-1000-199.md). Chưa có gói snapshot cuối hoặc xác nhận tiếp nhận trong báo cáo này; không suy ra đã seed DB, build index hay đổi benchmark.
