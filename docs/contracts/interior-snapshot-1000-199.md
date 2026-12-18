# Contract mở rộng snapshot nội thất — Issue #199

## 1. Mục tiêu và trạng thái

Tạo snapshot mới có ít nhất 1.000 asset nội thất/đồ gia dụng hợp lệ, có thể truy nguồn và tái lập.

Trạng thái hiện tại: đã chuẩn bị danh sách kỹ thuật `home-interior-1000-v1` gồm đúng 1.000 asset, giữ nguyên 354 record baseline và bổ sung 646 record mới. Danh sách được chọn từ pool 1.006 record; bỏ School_Bench đang trả HTTP 404 và năm ID gần giống/biến thể khỏi phiên bản này. Các trường hợp bị bỏ vẫn được lưu cùng lý do, không bị loại vĩnh viễn.

Phạm vi sử dụng đã được người phụ trách xác nhận: nội bộ học tập/nghiên cứu, phi thương mại. Danh sách kỹ thuật đã kiểm chứng; chưa ghi nhận nghiệm thu của thành viên hoặc hoàn thành nạp PostgreSQL, build index và benchmark.

Reviewer của lượt rà hiện tại: AI assistant; không ghi nhận human review.

SHA-256 của `assets.json`: `7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73`.

Snapshot mới không tự thay thế candidate 200, corpus E5, index hoặc cấu hình benchmark hiện hành.

## 2. Baseline đã kiểm chứng

Source commit: `6550813eeebf4dbf3f3bd18a673a45c3170512d1`.

| Bộ dữ liệu | Đường dẫn | SHA-256 |
|---|---|---|
| 200 | `data/manifests/objaverse_200.json` | `9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd` |
| 354 | `data/manifests/home-interior-354-v1/assets_354.json` | `93f65237ca51060aad75f0f672b2b16f76c89a64dce64d7473791f428e944614` |

Kết quả inventory:

- Bộ 200: 200 record hợp lệ, 200 asset ID và 200 cặp source/source_id duy nhất.
- Bộ 354: 354 record hợp lệ, 354 asset ID và 354 cặp source/source_id duy nhất.
- Toàn bộ 200 ID thuộc bộ 354; nội dung các record chung giống nhau.
- Hợp hai bộ có 354 asset, không phải 554.
- Cần bổ sung ít nhất 646 asset hợp lệ nếu toàn bộ 354 asset hiện có được chấp nhận.

Inventory chỉ xác nhận metadata và tính toàn vẹn manifest; không thay thế kiểm chứng preview, license hoặc review phạm vi của snapshot mới.

Báo cáo inventory được lưu dưới `work/issue199-inventory-*/inventory.json`.

Kiểm chứng preview baseline bổ sung cho #199:

- Kiểm offline gói `work/handoff-interior354-88asuwg0/home-interior-354-v1`.
- 366 checksum entries đạt; 354/354 preview đạt kiểm SHA-256, giới hạn ảnh, verify và decode.
- Exit code: 0; không tải thêm preview.
- Bằng chứng: `work/issue199-baseline-check-nvebee/baseline-check.json` và `check.log`.
- Kết quả này xác nhận tính toàn vẹn artifact; chưa thay thế rà phạm vi, nguồn/license hoặc nghiệm thu snapshot mới.

## 3. Tiêu chí chấp nhận asset

- Thuộc phạm vi nội thất hoặc đồ gia dụng; trường hợp chưa rõ được ghi pending cùng lý do.
- Qua validation của SourceAdapter hiện có.
- Asset ID và cặp source/source_id duy nhất trong snapshot.
- Giữ nguyên định danh của asset đã tồn tại; xung đột phải được báo cáo.
- Có nguồn truy vết và thông tin license theo nguồn; không tự suy diễn license hoặc quyền phân phối.
- Có preview local truy vết được tới annotation nguồn, đạt giới hạn định dạng/kích thước, kiểm SHA-256, verify và decode thành công. Ghi rõ preview được tái sử dụng từ archive hay tải mới; kiểm chứng offline không được ghi thành lượt tải mới.
- Có attribution tương ứng; trường thiếu hoặc chưa xác minh phải được ghi rõ.
- Asset bị loại hoặc chờ xử lý không được tính vào tổng asset hợp lệ.

Schema hợp lệ không tự chứng minh metadata chính xác, asset thuộc nội thất hoặc có quyền phân phối.

Asset dạng bộ có nhiều đồ vật nhận diện rõ và thuộc phạm vi có thể được giữ dưới đúng một asset ID nguồn. Không tách đồ vật hoặc biến thể để tăng số lượng. Quyết định keep nội dung là sơ bộ; chỉ chuyển accepted khi đáp ứng đầy đủ tiêu chí chấp nhận.

## 4. Thu thập và chuẩn hóa

- Lưu metadata nguồn riêng với metadata đã chuẩn hóa.
- Ghi nguồn thu thập, thời điểm thu thập và phiên bản công cụ nếu có.
- Tái sử dụng SourceAdapter, downloader và cache hiện có.
- Không sửa manifest 200/354 đã đóng băng.
- Ghi disposition accepted/rejected/pending và lý do cho từng candidate.
- Giữ category từ nguồn riêng với nhãn kiểm duyệt.
- Ghi rõ review thủ công hay hỗ trợ bằng AI; không gọi kết quả AI là human review.
- Checksum preview trùng là tín hiệu rà soát; không suy diễn hình thức tương tự đồng nghĩa mesh trùng.
- Nếu metadata của asset cũ thay đổi, ghi trường thay đổi, nguồn và lý do trong changelog.

CSV rà nguồn lịch sử giữ nguyên các trường API và `decision=pending`. Lựa chọn cho snapshot mới được ghi riêng tại `snapshot_selection_status`, gồm `selected_internal_research` và `omitted_current_version`. Không dùng trạng thái lựa chọn này để suy ra nghiệm thu thành viên.

## 5. Đầu ra

- Manifest snapshot mới và danh sách asset IDs.
- Provenance, attribution/license và checksum của artifact.
- Danh sách candidate bị loại hoặc pending cùng lý do.
- Báo cáo preview, dữ liệu trùng, metadata thiếu và độ phủ danh mục.
- Changelog mô tả quan hệ với bộ 200/354.
- Dataset card và hướng dẫn tái lập/bàn giao.

Preview, ZIP và dữ liệu lớn được lưu ngoài Git. Không đưa credentials, weights hoặc storage index vào repository.

## 6. Kiểm chứng

- Đếm ít nhất 1.000 asset đạt đầy đủ tiêu chí chấp nhận.
- Kiểm tra ID, source/source_id và xung đột metadata.
- Kiểm checksum và decode preview thực tế; ghi lỗi và số lần thử.
- Kiểm tính tái lập của nội dung manifest khi đầu vào và quy tắc không đổi.
- Tách kết quả tests offline khỏi kiểm chứng tải preview thật.
- Báo số lượng đạt, loại và pending thực tế; không ghi hoàn thành nếu còn thiếu.

### Kết quả kiểm chứng danh sách kỹ thuật

- 1.000 record hợp lệ theo SourceAdapter; 1.000 asset IDs và 1.000 cặp source/source_id duy nhất.
- Giữ nguyên toàn bộ 354 baseline, bao gồm 200 record đã đóng băng; bổ sung 646 record mới.
- 1.000 preview local đạt kiểm SHA-256, verify và decode.
- Hai lần build tạo assets.json, candidate-ids.txt và snapshot-manifest.json giống nhau từng byte; thay thứ tự input không làm đổi output.
- License nguồn: by=850, by-nc=114, by-sa=22, by-nc-sa=12, cc0=2.
- 20 cảnh báo license được xử lý cho phạm vi nội bộ đã xác nhận bằng bằng chứng CC archive đúng revision; giữ nguyên mismatch/missing của API lịch sử và token license nguồn.
- School_Bench vẫn HTTP 404 khi kiểm tra lại; bỏ khỏi phiên bản hiện tại.
- Bốn nhóm preview gần giống giữ một ID đại diện mỗi nhóm, bỏ năm ID còn lại; không kết luận các mesh đồng nhất.
- Frozen manifest 200/354 và manifest provisional 1.006 giữ nguyên hash.
- Chưa ghi nhận nghiệm thu thành viên; không suy ra quyền phân phối rộng hoặc quyền đối với material phiên bản mới từ kết quả này.

Bằng chứng local: `work/issue199-source-license-MqBp1k/snapshot-selection-001/` và `work/issue199-source-license-MqBp1k/license-resolution-002/`. Đường dẫn work chỉ dùng trên máy chuẩn bị; gói bàn giao cần kèm bằng chứng tương ứng và checksum.

## 7. Phối hợp bàn giao

- Trịnh Thị Thu Huyền (@TrinhHuyen05): thu thập, kiểm chứng và bàn giao snapshot.
- Vũ Nguyễn Quỳnh Anh (@Q-Anh2610): đối chiếu schema/định danh và tiếp nhận cho bước nạp PostgreSQL.
- Lê Thị Linh Chi (@LLC536): xác nhận đầu vào preview/metadata và tiếp nhận cho bước build index mới.
- Đoàn Thị Minh Khuê (@doanminhkhue25): tiếp nhận candidate snapshot cho kế hoạch đánh giá tiếp theo.

Các bên sử dụng cùng snapshot version, danh sách IDs và manifest hash.

Nạp DB, build index, đối chiếu DB–payload và benchmark được thực hiện ở bước tiếp theo; không suy ra các bước này đã hoàn thành từ việc xuất manifest.