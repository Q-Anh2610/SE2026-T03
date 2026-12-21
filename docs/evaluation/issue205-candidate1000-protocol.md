# Protocol dự thảo K3 cho snapshot 1.000 asset — Issue #205

Bản chuẩn bị K3 của Đoàn Thị Minh Khuê dùng snapshot `home-interior-1000-v1`
đã tiếp nhận tại #199. Lượt đánh giá quality, latency và E2E chỉ bắt đầu sau
khi audit tích hợp #224 đã hoàn tất và đầu vào đã khóa. [Issue #205](https://github.com/Q-Anh2610/SE2026-T03/issues/205),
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

## Đầu vào quality K3 đã khóa

[Manifest khóa đầu vào](../../data/benchmark/issue205/quality-inputs.lock.json) pin snapshot #199, thứ tự 1.000 candidate IDs, query Anh–Việt, split seed 205 và qrels đã chốt. Hai người chấm độc lập 15.000 cặp ý định–asset mỗi người, thống nhất 151 mục lệch điểm gồm 79 validation và 72 test. Qrels có đủ 30.000 dòng hợp lệ gồm 12.000 validation và 18.000 test. Mỗi phán đoán ứng với cả hai query trong cùng nhóm. Cả 30 query đều có ít nhất một nhãn relevance ≥1.

Bản xuất khớp checksum, hai file chấm gốc và quyết định hai reviewer đã lưu. Giữ ZIP, CSV có ghi chú và phiếu độc lập trong bàn giao riêng. Dùng SHA-256 trong manifest để kiểm từng tệp trước khi tính điểm. Metadata, license và preview giữ nguồn #199. Qrels K3 chỉ dùng cho quality text Anh–Việt. Nhãn W8 và pilot giữ ở phạm vi riêng.

[Bổ sung #224](https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7888083973) xác nhận đối chiếu metadata từ các lượt đọc riêng. Cấu hình đo vẫn ở bản dự thảo cho đến khi API xác minh binding PostgreSQL và Qdrant đúng snapshot, cùng media latency và fixture E2E. Chỉ chạy benchmark thật sau khi khóa cả cấu hình đo.

## Đầu vào dự thảo có thể chuẩn bị offline

- [Query K3](../../data/benchmark/issue205/queries.csv) gồm 15 ý định nội thất
  mới, mỗi ý định có một query tiếng Anh và một query tiếng Việt do Codex soạn
  cho #205. Mỗi query mô tả loại asset và đặc điểm có thể quan sát. Báo kết
  quả riêng theo ngôn ngữ. Hai câu cùng ý định dùng cùng split.
- Với seed `205`, sắp xếp `query_group_id` theo SHA-256 của UTF-8
  `205:<query_group_id>`. Sáu nhóm đầu vào validation, chín nhóm còn lại
  vào test. Có 12 query validation và 18 query test. Trước khóa, rà ý định
  gần trùng, cả giữa các nhóm mới và với W8.
- Phương án dự thảo là chấm đủ 1.000 asset cho từng ý định mới. Mỗi reviewer có
  6.000 cặp validation và 9.000 cặp test. Phiếu ghi cả hai câu, ID asset,
  cohort 200/154/646, đường dẫn và SHA-256 preview tương đối theo gói #199.
  Hai reviewer kiểm độ tương đương EN/VI trước khi dùng chung một phán đoán
  cho hai query. Nếu ý định lệch, sửa trước khi chấm hoặc chấm riêng trước khi
  khóa. Sau lượt chấm độc lập, xử lý bất đồng và chỉ đưa nhãn cuối đã thống
  nhất vào qrels. Cặp chưa chấm hoặc chưa xử lý vẫn để trống.
- 18.000 nhãn W8 đã chốt và split gốc được xuất riêng để tham chiếu. Bộ ảnh
  similarity W8 được lên danh sách cho latency. Giá trị 0 trong nhãn W8 là
  nhãn đã chấm cho đúng 200 asset W8. Quality ảnh K3 cần một bộ query và
  nhãn ảnh riêng cho snapshot 1.000.
- [Cấu hình đo dự thảo](../../evaluation/configs/issue205-candidate1000.draft.json)
  ghi profile CLIP, pins của CLIP/E5, thứ tự latency, E2E desktop/mobile và các
  điều kiện chuyển sang bản khóa. Dự kiến chạy CLIP text và ảnh qua API sản
  phẩm khi có binding candidate1000. E5/RRF chỉ được thêm vào phép đo khi có
  binding đã xác minh cho snapshot này.

Từ repo root, đặt `$bundle` tới ZIP #199 đã nhận, và `$draftDir` tới thư mục
local mới ngoài Git:

~~~powershell
rtk proxy backend/.venv/Scripts/python.exe -B -m scripts.prepare_issue205_inputs --bundle $bundle --output $draftDir
~~~

Kết quả gồm `queries.csv`, hai phiếu chấm `annotations-*.csv`, mẫu
`new-qrels.template.csv`, query/qrels W8 tham chiếu, `latency-order.csv`,
cấu hình và `receipt.draft.json` ghi SHA-256 từng tệp. Tạo một bản phiếu cho
mỗi reviewer, lưu độc lập rồi mới adjudicate. Ảnh và metadata nguồn tiếp
tục lấy từ gói #199 với attribution/license đi kèm. Receipt ghi trạng thái
Draft và số nhãn mới bằng 0.

[Rà 15 cặp query và chấm thử nhóm validation](issue205-bilingual-qrels-pilot.md)
ghi riêng các nhãn thử để reviewer đối chiếu.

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
| PostgreSQL — Quỳnh Anh | DB test riêng, revision/schema, đúng 1.000 ID, nguồn/hash, bằng chứng đọc API và cách audit. | Đã có backup PostgreSQL 17, migration `0005` và hướng dẫn restore/đọc. [Bàn giao #201](https://github.com/Q-Anh2610/SE2026-T03/issues/201#issuecomment-7864689265) |
| Qdrant — Chi | Collection, manifest/index/model/config versions, hashes, candidate IDs và mapping point–asset. | Đã có gói CLIP/E5 candidate1000. [Bàn giao #218](https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7849638659) |
| Đối chiếu — Huyền | Kết luận audit tích hợp, gồm tập ID, counts, metadata, versions và các sai lệch đã xử lý. | Biên bản đã đối chiếu riêng PostgreSQL, CLIP và E5. Trạng thái vẫn là `integrated_audit_performed=false` và `evaluation_gate_open=false`. [Biên bản #224](https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7871625725) |

Khi audit tích hợp #224 hoàn tất, đối chiếu snapshot/version và khóa query,
qrels, candidate, split, profile và cấu hình bằng SHA-256. Dùng
[kịch bản thực thi](../guides/issue205-candidate1000-execution.md) để chốt
binding và kiểm setup. Lưu kết quả K3 riêng khỏi W8 và K2.
