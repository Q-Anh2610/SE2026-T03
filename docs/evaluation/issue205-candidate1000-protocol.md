# Protocol dự thảo K3 cho snapshot 1.000 asset — Issue #205

Bản chuẩn bị K3 của Đoàn Thị Minh Khuê dùng snapshot `home-interior-1000-v1`
đã tiếp nhận tại #199. Lượt đánh giá quality, latency và E2E chỉ bắt đầu sau
khi nhận đủ PostgreSQL, Qdrant và biên bản đối chiếu trên cùng snapshot.
Tài liệu này chốt phạm vi chuẩn bị. Query set, qrels, split và cấu hình thực
thi sẽ được khóa khi đủ đầu vào. [Issue #205](https://github.com/Q-Anh2610/SE2026-T03/issues/205),
[xác nhận nhận snapshot](https://github.com/Q-Anh2610/SE2026-T03/issues/199#issuecomment-7798928842),
[kịch bản latency và E2E](../guides/issue205-candidate1000-execution.md).

## Độ phủ nhãn hiện có

Audit offline kiểm SHA-256 gói #199, manifest, danh sách ID và bảy file đối chiếu
đã pin trong repo. Tập 1.000 gồm 200 candidate W8, 154 asset kế thừa từ bộ 354 ngoài W8 và
646 asset mới so với bộ 354. Cả 200 record W8 và SHA-256 preview tương ứng
đều khớp gói mới. Các số dưới đây chỉ đếm **nhãn lịch sử** trên tập mở rộng,
gồm cả relevance 0 đã chấm. [JSON audit](../evidence/issue205-label-coverage.json),
[quy tắc gán nhãn](benchmark-labeling.md).

| Bộ truy vấn W8 | Split | Query | Cặp đã chấm | Cặp chưa chấm trên 1.000 |
| --- | --- | ---: | ---: | ---: |
| Text tiếng Anh | Validation | 28 | 5.600 | 22.400 |
| Text tiếng Anh | Test | 42 | 8.400 | 33.600 |
| Ảnh similarity | Validation | 8 | 1.600 | 6.400 |
| Ảnh similarity | Test | 12 | 2.400 | 9.600 |
| Tổng | Cả hai split | 90 | 18.000 | 72.000 |

Còn 800 ID ngoài phạm vi qrels W8 cho cả text và ảnh similarity. Độ phủ cặp
hiện là 20% trên từng split. 7 query text validation và 4 query text test
chưa có positive **trong nhãn W8**. Kết luận về những query này cần nhãn cho
candidate mới. Các cặp chưa chấm giữ trạng thái unjudged.

Tái lập audit từ repo root, với `$bundle` là ZIP bàn giao #199 và
`$receipt` là đường dẫn JSON mới trong thư mục kết quả local:

~~~powershell
rtk proxy backend/.venv/Scripts/python.exe -B scripts/audit_issue205_label_coverage.py --bundle $bundle --output $receipt
~~~

Audit chỉ đọc ZIP và file W8, không cần DB, Qdrant hay encoder. Checkout cần
giữ raw bytes LF/CRLF theo [`.gitattributes`](../../.gitattributes).

## Quy trình chuẩn bị query, split và qrels

1. Tạo bộ query/qrels K3 riêng, có modality, ngôn ngữ, `query_group_id`,
   provenance/license và checksum cho ảnh. Dùng 90 query W8 làm tập tham
   chiếu nếu cần so quy mô. Giữ split gốc của chúng và báo cáo riêng với
   held-out K3. Với query K3 mới, gom paraphrase, query có cùng ảnh gốc
   hoặc cùng asset đích trước khi chia nhóm khoảng 40/60 validation–test.
   Seed dự thảo `205`. Lưu số nhóm, số query thực tế theo split và thuật
   toán chọn nhóm trước khi khóa.
2. Với text và ảnh similarity, xác định ngân sách chấm theo từng split và
   theo cohort 200/154/646. Chấm đầy đủ nếu mục tiêu là Recall trên cả
   snapshot. Phương án ít nhãn hơn là pool ứng viên từ profile retrieval
   đã cố định, cộng mẫu ID độc lập theo cohort và danh mục. Trước khi tạo
   pool, ghi các nguồn, độ sâu mỗi nguồn, cỡ mẫu, seed, quy tắc dedup và
   nguồn lực gán nhãn. Tạo pool bằng stack đã bàn giao rồi ẩn rank/score
   khi chấm độc lập. Lưu người chấm, nhãn 0/1/2 và kết quả xử lý bất đồng.
3. Nếu có track ảnh same-ID, dùng ID đích có bằng chứng và ảnh render/góc
   nhìn phù hợp. Đối chiếu hash và ảnh gần trùng với **1.000 preview** và
   giữa các split. Báo Hit@1/5/10 trên track riêng, ghi số ảnh đủ điều kiện
   và giới hạn của cùng mesh. [Protocol K2](../guides/issue204-image-same-id.md).
4. Khóa manifest, ID, query/split, qrels, policy/seed, profile và versions
   của từng nguồn bằng SHA-256 trước lượt tính điểm test. Ghi riêng các
   nhóm chưa chấm hoặc chưa xử lý bất đồng. Dùng validation cho lựa chọn
   cấu hình. Lượt test theo đúng tập và cấu hình đã khóa.

## Cách báo điểm quality

- **Tập chấm đầy đủ:** báo Recall@5/10 và binary nDCG@10 với relevance
  ≥1 theo protocol W8, chia theo modality, split và profile. Ghi số query
  có positive dùng cho Recall và số query không có positive sau khi đã
  chấm đầy đủ. Báo số query thất bại và mẫu số dự kiến bên cạnh mẫu số
  thực đo. Tập same-ID có một target đã xác minh nên dùng Hit@K riêng.
- **Tập chấm theo pool:** báo kích thước pool, `judged@K` và số kết quả
  trả về thiếu nhãn theo query. Chỉ công bố nDCG theo pool ở những query
  có positive trong pool và đủ nhãn top K. Ghi rõ mẫu số đủ điều kiện.
  Để trống chỉ số Recall toàn snapshot ở phép đo theo pool. Chốt cách xử lý kết quả rỗng và lỗi
  dependency trước lượt đo để hai loại có trạng thái riêng trong raw.
- **Binding retrieval:** profile đo phải dùng đúng snapshot được bàn giao
  ở #218. Dự thảo đăng ký CLIP cho text/ảnh. E5 metadata và RRF được đo
  theo profile riêng nếu stack có đường thực thi cùng snapshot. Cấu hình
  C3 đã khóa và ngưỡng C4 0,26 thuộc candidate200. Giữ các artifact đó
  làm tham chiếu. [C5 #218](https://github.com/Q-Anh2610/SE2026-T03/issues/218),
  [giới hạn factory RRF](../guides/issue215-text-rrf-api.md).

## Ba đầu vào phải có trước lượt chạy thật

| Đầu vào | Bằng chứng cần để chạy K3 | Trạng thái lúc chuẩn bị |
| --- | --- | --- |
| PostgreSQL — Quỳnh Anh | Bàn giao DB test riêng, revision/schema, đúng 1.000 ID, nguồn/hash, bằng chứng đọc API và cách audit event/feedback. | Đã nhận gói #199. Chưa thấy bàn giao DB test. [#201](https://github.com/Q-Anh2610/SE2026-T03/issues/201) |
| Qdrant — Chi | Bàn giao collection riêng, manifest/index/model/config versions, hash, 1.000 candidate IDs, mapping point–asset và profile chạy được. | Đã nhận gói #199. Chưa thấy index đã kiểm và bàn giao. [#218](https://github.com/Q-Anh2610/SE2026-T03/issues/218) |
| Đối chiếu — Huyền | Biên bản đã xử lý chênh lệch, ghi tập ID, counts, metadata và versions giữa manifest–DB–index trên cùng snapshot. | Chưa có biên bản bàn giao. [#205](https://github.com/Q-Anh2610/SE2026-T03/issues/205) |

Khi đủ ba đầu vào, đối chiếu snapshot/version với gói đã xác nhận và chốt
run binding trong [kịch bản thực thi](../guides/issue205-candidate1000-execution.md).
Hồ sơ coverage, latency, E2E và kết quả K3 được lưu riêng khỏi W8 và K2.
