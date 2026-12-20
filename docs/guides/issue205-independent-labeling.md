# Chấm độc lập snapshot 1.000 asset — Issue #205

Mỗi người mở phiên của mình. Khuê dùng `khue` và Huyền dùng `huyen`. Công
cụ đọc query đã rà ở #205 và preview xác minh từ ZIP #199 đã tiếp nhận. Hai
phiên lưu vào hai tệp SQLite riêng, kể cả khi dùng cùng một máy.

## Chấm trong trình duyệt

1. Chọn nhóm validation hoặc test. Đọc hai câu Anh–Việt phía trên ảnh, rồi
   bấm **Cùng ý** nếu bạn thấy chúng diễn đạt cùng nhu cầu. Bấm **Cần rà lại**
   để tạm giữ nhóm. Các nhóm khác vẫn có thể chấm.
2. Xem ảnh rồi bấm **0 Không phù hợp**, **1 Phù hợp một phần** hoặc **2 Phù
   hợp**. Công cụ lưu điểm, ghi chú theo nút đã chọn, người chấm và giờ UTC,
   rồi chuyển tới mục chưa chấm. Các phím 0, 1, 2 có tác dụng tương tự.
3. Dùng **Phóng ảnh** hoặc mở **Thông tin asset** khi cần kiểm thêm. Có thể
   thêm một nhận xét trước khi lưu. **Bỏ qua** để lại mục chưa chấm. Dùng
   mũi tên để quay lại hoặc sửa điểm đã lưu.
4. Bấm **Xuất bản chấm**. Công cụ lưu ZIP vào thư mục `exports` bên cạnh
   tệp tiến độ, hiện đường dẫn và nút **Tải ZIP**. Tiến độ vẫn được lưu khi
   đóng tab và mở lại. Giữ kết quả riêng đến khi cả hai lượt chấm hoàn tất.

Một điểm áp dụng cho ý định Anh–Việt đã được chính người chấm xác nhận là
tương đương. Bản xuất chứa `labels_khue.csv` hoặc `labels_huyen.csv` theo
định dạng nhãn độc lập hiện hành và JSON ghi phiên bản đầu vào, độ phủ,
SHA-256 CSV. Mỗi phán đoán sinh hai dòng khi xuất CSV để liên kết với hai
`query_id`. Một nhóm đang ở **Cần rà lại** được giữ trong tiến độ và tạm
loại khỏi CSV cho đến khi người chấm xác nhận lại ý định.

## Mở lại trên máy có repo

Từ repo root, đặt `$bundle` tới ZIP bàn giao #199 và `$workDir` tới thư mục
lưu tiến độ riêng ngoài Git.

~~~powershell
rtk proxy python -B -m scripts.issue205_labeler --reviewer khue --bundle $bundle --work-dir $workDir --open
~~~

Huyền dùng `--reviewer huyen`. Mặc định hai phiên mở trên
`127.0.0.1:8205` và `127.0.0.1:8206`. Giữ terminal chạy trong khi chấm.
Dùng cùng thư mục tiến độ để mở lại. Nếu query hoặc snapshot đổi sau khi
đã chấm, công cụ yêu cầu thư mục mới và giữ tệp phiên cũ.

Chỉ chấm và xuất nhãn tại bước này. Qrels cuối được tạo sau khi đối chiếu
hai bản chấm và xử lý bất đồng theo [quy tắc gán nhãn](../evaluation/benchmark-labeling.md).
