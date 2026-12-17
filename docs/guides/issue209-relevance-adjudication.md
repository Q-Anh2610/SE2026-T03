# C4 #209 — chốt các ca liên quan ngày 17/12/2026

Chi đã ghi nhận 40/40 câu với hỗ trợ AI; không yêu cầu rà lại. Trong chat ngày
17/12, Chi đồng ý bốn quyết định cụ thể (dining set, Desk V2, School Desk,
Nightstand End Table), rồi chốt năm cặp còn lại theo quy ước:
“chưa chắc chắn thì sẽ cho là không phù hợp”. Không dùng score model để chốt.

## Quy ước áp dụng

Binary relevance theo **bằng chứng đáp ứng yêu cầu hiện có**, gồm metadata và
preview gốc. Đối tượng phù hợp có thể là thành phần nhận diện rõ trong asset
ghép, như ghế gỗ trong bộ bàn ăn, mặt bếp trên cụm bếp hoặc chậu kèm tủ.
Với thuộc tính bắt buộc chưa được chứng minh, cặp đó nhận relevance 0 theo
quy ước người rà đã chọn. Đây là negative vận hành của benchmark này; không
khẳng định thực tế asset không có thuộc tính đó. Không đổi policy sau khi xem scores.

| Query / asset | Quyết định cuối | Căn cứ và giới hạn |
|---|---|---|
| ID02 / `447a958614524af09826c60303e445b3` Sofa Kenni | 0 | Chưa rõ sofa nhỏ hay ghế đơn; tên Sofa không tự giải quyết số chỗ. |
| ID03 / `6eab2a2fc38c437f843076d8155a69b3` dining table | **1, thêm** | Ghế có khung/tựa gỗ rõ trong preview; tags dining-chair/woodenfurniture; nhận asset ghép. |
| ID03 / `81605d8deacc425e9c8ea7adabeb2a0c` Chair Basic | 0 | Không texture, chưa chứng minh gỗ; không gọi là ghế phi gỗ. |
| ID04 / `38d678aadc264313835f8e0baad7a574` Desk V2 | **1, thêm** | Mặt bàn ngang và khoảng ngồi; nhận bàn trống, nhất quán với Wooden FABLAB. Chưa có kích thước thật. |
| ID04 / `5361819dc022443fb60888937578d9c9` School Desk | 0 | Mặt nghiêng kiểu bàn học; policy workstation cần mặt ngang ổn định cho màn hình/bàn phím. |
| ID06 / `7220663114be44fe8cbc2118426964de` LAVAMANOS | 0 | Chưa chứng minh drawer; giữ positive ID14 vì chậu rửa nhìn rõ. |
| ID06 / `92bb160b69bb47f2a24e9a265c3b9a66` Nightstand End Table | 0 | Bàn phụ đứng chân có ngăn kéo, ngoài loại hộp tủ của ID06; giữ positive ID08. |
| ID11 / `00b360de1846428eb5c23464824c5fc8` KOHLER | 0 | Chưa xác nhận vòng ngồi riêng, không suy từ tên sản phẩm. |
| ID11 / `7b1c177d4292480b85311a196e5080b0` Archer | 0 | Chưa xác nhận vòng ngồi riêng; description phần trong cần chỉnh sửa. |

Các ID ở bảng được viết bỏ tiền tố `objaverse_` cho gọn; JSONL giữ exact IDs.
Sofa_01 vẫn loại vì preview ghế bành đơn. Các quy ước ID13–16 đã chốt giữ nguyên.

## Bản nhãn và provenance

- Bản xuất nguyên byte SHA-256: `6422886edb16e91108ceff15f69acdf1565b32b5078862571aef88b87ff098cf`.
- Bản adjudicated SHA-256: `4e7d5766fa14ed77cfccd2cbe6c2785e6ad64696f79c18b13fc10bb3ec3e43a8`.
- Đường dẫn dự kiến trong repo: `data/benchmark/issue209-queries.reviewed.jsonl`.
- 40 records; 16 ID, 16 OOD, 4 snapshot_missing, 4 ambiguous; query text/IDs/groups
  giữ nguyên. Positive ID03 9→10, ID04 12→13, còn lại giữ nguyên.
- Giữ nguyên toàn bộ `review` (tên, timestamp, rationale, coverage) của lượt rà
  gốc. Năm câu thay đổi/chốt ca có trường `adjudication` ghi xác nhận mới,
  tập positive cũ và quyết định cuối. Rationale cũ nhắc “chờ xác minh” là lịch sử;
  đọc cùng adjudication để lấy quyết định có hiệu lực. Không ký lại checkbox
  hoặc dựng timestamp mới cho lượt rà ban đầu.
- Bản adjudicated là đầu vào **đã chốt các ca nhãn**, chưa phải protocol được
  khóa hoặc giấy phép chạy model. Draft đã merge và W6 giữ nguyên.

## Giới hạn cần ghi trong report

Recall/nDCG đo theo tập positive được hỗ trợ bởi bằng chứng và policy này;
không tuyên bố qrels phản ánh hoàn hảo mọi thuộc tính vật lý của 200 assets.
Năm cặp thiếu bằng chứng được mã hóa 0 có thể làm thấp điểm của kết quả thực
sự phù hợp hoặc làm thiếu mẫu số positive. Report phải nhắc năm cặp này,
kèm query/asset IDs nếu chúng xuất hiện trong top 10 và phân tích lỗi sau run.
Không âm thầm mở rộng positives hoặc đổi quy ước theo scores.
Nếu sửa qrels sau này, tạo phiên bản/approval riêng và tách kết quả khỏi lượt
đánh giá đã đăng ký; không dùng để cứu một threshold không đạt.

Không đổi API/schema/index/default. Chưa có model run hoặc quyết định ngưỡng.
