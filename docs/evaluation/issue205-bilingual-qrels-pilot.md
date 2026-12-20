# Rà query song ngữ và chấm thử qrels validation — Issue #205

Rà offline trên `home-interior-1000-v1`. Codex rà 15 cặp query Anh–Việt và
chấm thử nhóm `k3-vase` trên preview được bàn giao. Đây là bằng chứng chuẩn
bị để hai reviewer thống nhất cách chấm. Qrels cuối vẫn chờ hai lượt chấm
độc lập và xử lý bất đồng.

## Rà 15 cặp query

Đối chiếu đối tượng, chức năng và thuộc tính phải nhìn thấy trong hai câu.
Rà các ý định gần nhau trong K3 và trong 70 query text W8. Các nhóm có cùng
chủ đề dưới đây yêu cầu đối tượng hoặc thuộc tính khác nhau. Bộ query sau
rà vẫn có 6 nhóm validation và 9 nhóm test.

| Nhóm | Split | Kết quả rà |
| --- | --- | --- |
| `k3-ottoman` | validation | Sửa EN thành bọc vải để khớp VI. So với stool W8 `q0006`, query này yêu cầu đôn bọc và có thêm tiêu chí về tay vịn. |
| `k3-bar-stool` | test | Cả hai hỏi ghế bar cao có gác chân. Stool W8 `q0006` chỉ yêu cầu ghế đẩu không tựa. |
| `k3-ceiling-fan` | test | Cả hai yêu cầu quạt lắp trần và cánh lộ. W8 `q0067` hỏi quạt đứng trên sàn. |
| `k3-microwave` | validation | Sửa EN để cả cửa và bảng điều khiển cùng ở mặt trước. W8 `q0061` hỏi lò nướng lắp trong bếp. |
| `k3-washer` | validation | Sửa VI để “hình tròn” bổ nghĩa cho cửa nạp. |
| `k3-stacked-books` | validation | Cả hai hỏi chồng sách rời. W8 `q0017` hỏi kệ sách. |
| `k3-candlestick` | test | Sửa EN thành nến trong chân nến để bàn. W8 `q0040` hỏi đèn trang trí. |
| `k3-teapot` | test | Cả hai yêu cầu ấm trà, vòi rót và tay cầm. |
| `k3-vase` | validation | Cả hai yêu cầu bình hoa trang trí cổ hẹp. W8 `q0048` hỏi giá bày cây. |
| `k3-fireplace` | test | Cả hai yêu cầu lò sưởi trong nhà có khoang đốt hở. |
| `k3-radiator` | validation | Cả hai yêu cầu bộ tản nhiệt trong phòng có dãy lá kim loại. |
| `k3-range-hood` | test | Cả hai yêu cầu máy hút mùi lắp trên bếp. Đối tượng khác mặt bếp của `k3-gas-cooktop`. |
| `k3-gas-cooktop` | test | Sửa VI thành “mặt bếp ga” để chỉ đúng cooktop. Giữ tiêu chí đầu đốt lộ và kiềng đặt nồi. |
| `k3-coffee-maker` | test | Cả hai yêu cầu máy pha cà phê để bàn, có khoảng đặt cốc dưới vòi. |
| `k3-mug` | test | Cả hai yêu cầu cốc gốm có quai bên hông. |

[Query đã rà](../../data/benchmark/issue205/queries.csv) · [Query text W8](../../data/benchmark/queries.csv)

## Chấm thử nhóm validation `k3-vase`

Hai query `k3-vase-en` và `k3-vase-vi` cùng yêu cầu một bình hoa trang trí
có cổ hẹp. Mỗi dòng là một phán đoán thử cho một asset theo ý định chung.
Mức 2 cần thấy bình trang trí và phần cổ hẹp rõ so với thân. Asset dạng
bộ có thể đạt 2 nếu nhìn rõ bình đáp ứng cả hai tiêu chí. Mức 1 dùng cho
bình trang trí khi phần cổ hẹp thiếu hoặc chưa thấy rõ. Mức 0 dùng khi
đối tượng có chức năng khác, ví dụ chai có nắp, ấm có vòi hoặc chậu trồng cây.

Mẫu 30 asset được chọn offline từ manifest #199. Sắp xếp asset theo SHA-256
của UTF-8 `205:k3-vase:<asset_id>` và lấy lần lượt các nhóm sau, loại ID
đã chọn khi sang nhóm kế tiếp.

| Nhóm lấy mẫu | Quy tắc theo tên asset | Số dòng | Mức 0 | Mức 1 | Mức 2 |
| --- | --- | ---: | ---: | ---: | ---: |
| `vase_title` | Tất cả tên khớp từ nguyên `vase` hoặc `vases` | 4 | 0 | 2 | 2 |
| `container_title` | 11 tên đầu khớp mẫu đồ đựng bên dưới | 11 | 11 | 0 | 0 |
| `cohort_sample` | Năm ID đầu chưa chọn ở mỗi cohort W8 200, phần còn lại của 354, và 646 asset mới | 15 | 15 | 0 | 0 |
| **Tổng** | **20 asset mới, 5 W8, 5 kế thừa ngoài W8** | **30** | **26** | **2** | **2** |

Mẫu regex dưới đây tìm tên đồ đựng và bỏ qua chữ hoa/thường.

```text
\b(?:flower\s*pot|planter|pottery|pitcher|jug|urn|cruet|bottle|flask|jar|teapot|vessel)s?\b
```

Codex xem 30 preview đã decode và đối chiếu SHA-256 từng preview với
`package-preview-map.csv`. [CSV pilot](../../data/benchmark/issue205/qrels-pilot-vase.csv)
lưu asset ID, nhóm lấy mẫu, hash preview, điểm và ghi chú quan sát. Mẫu có
chủ đích lấy thêm bình và đồ đựng để hiệu chỉnh ranh giới nhãn. 970 cặp
ý định–asset còn lại của nhóm validation này vẫn chưa chấm. Trạng thái
của cả 30 dòng là `ai_pilot`. Qrels K3 đã chốt vẫn có 0 dòng.

Điểm cần thống nhất khi hai người chấm là cách xử lý asset dạng bộ và
phân biệt cổ hẹp với miệng loe. Lượt pilot dùng preview, không có ranking
retrieval, không gọi API và không tính metric. [Quy tắc gán nhãn](benchmark-labeling.md) ·
[Bàn giao snapshot #199](https://github.com/Q-Anh2610/SE2026-T03/issues/199#issuecomment-7798928842)
