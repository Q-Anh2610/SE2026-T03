# Chấm độc lập snapshot 1.000 asset — Issue #205

Mỗi người mở phiên của mình. Khuê dùng `khue` và Huyền dùng `huyen`. Công
cụ đọc query đã rà ở #205 và preview xác minh từ ZIP #199 đã tiếp nhận. Hai
phiên lưu vào hai tệp SQLite riêng, kể cả khi dùng cùng một máy.

## Chấm trong trình duyệt

1. Chọn nhóm validation hoặc test. Đọc hai câu Anh–Việt phía trên ảnh, rồi
   bấm **Cùng ý** nếu bạn thấy chúng diễn đạt cùng nhu cầu. Bấm **Cần rà lại**
   để tạm giữ nhóm. Các nhóm khác vẫn có thể chấm.
2. Với **Gợi ý theo tên asset**, mỗi ảnh có một mức điểm được chọn sẵn theo
   từ khóa trong tên. Xem preview rồi bấm **Enter** nếu đồng ý. Để chỉnh,
   chọn **0 Không phù hợp**, **1 Phù hợp một phần** hoặc **2 Phù hợp** rồi
   bấm **Enter**. Chỉ thao tác lưu mới ghi điểm, ghi chú và tên người chấm,
   sau đó công cụ chuyển sang ảnh chưa chấm tiếp theo. Tắt gợi ý để tự chọn
   điểm và lưu bằng một lần bấm.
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

## Validation, test và ảnh ứng viên

Validation có 6 nhóm ý định (12 câu Anh–Việt), dùng để thử và chọn cấu hình.
Test có 9 nhóm (18 câu), giữ tới lượt đánh giá cuối sau khi cấu hình được
khóa. Mỗi nhóm đối chiếu cùng 1.000 preview của snapshot #199, nên một lượt
đầy đủ có 15.000 cặp ý định–asset mỗi người. Thứ tự ảnh cố định và độc lập
với điểm gợi ý. Gợi ý chỉ chọn trước điểm, không chọn ảnh vào danh sách.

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
