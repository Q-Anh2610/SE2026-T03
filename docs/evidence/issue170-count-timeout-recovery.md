# #170 — Count ReadTimeout và phục hồi có giới hạn

## Tái hiện ngày 12/12/2026

Đã fetch origin: develop `9bd5efa`, main/v1.0.0
`68383925165f819d5f6a8233d3aab9406e11c5b4`, nội dung runtime trùng nhau.
Lượt HTTP ngắn đầu đạt 10/10, không dùng kết quả đó để khẳng định lỗi hết.

Lượt tiếp dùng ảnh SHA-256
`703ab241bbc1800eb70ee9a08898954be0090655383e3a9263b3da840ca37358`,
filters `{}`, page=1, limit=12; tối đa 120 request/10 phút, nghỉ 5 giây giữa
request, dừng khi có 5xx. Baseline giữ timeout 5 giây và không thêm retry.

**Dừng ở request thứ 3: 2 HTTP 200, 1 HTTP 503.** Request ID
`e71c8796-9a8c-4bd9-b933-244976cf9658`, `2026-12-12T06:44:57Z`:

- Transport ghi `httpx.ReadTimeout` → `httpcore.ReadTimeout` → `TimeoutError`;
  count chờ 5002,523 ms và không nhận được response.
- Completion ghi `search_failure.category=timeout`, `phase=qdrant_count`;
  API trả `SEARCH_UNAVAILABLE`, tổng 7540,169 ms.
- Qdrant ghi count HTTP 200 lúc `06:44:57.894535Z`, sau mốc client timeout;
  server logger ghi 0,644864 giây. Chưa phân biệt được chậm ở transport,
  scheduling hay áp lực tài nguyên host; không gán nguyên nhân chỉ từ snapshot.
- Audit PostgreSQL READ ONLY chỉ có hai event của hai request thành công;
  request lỗi không tạo event. Qdrant giữ 200 points/config không đổi.

Đây là tái hiện thật cùng nhóm triệu chứng/phase với ca 09/12. Ca lịch sử
`be5694f1-c506-4379-9dbf-d638755fb475` không lưu exception gốc nên không
khẳng định hai lần có chính xác cùng nguyên nhân hạ tầng.

## Thay đổi phục hồi

Retrieval text/image thực hiện thêm **đúng một lần đọc count** khi gặp
`ResponseHandlingException` có source là `httpx.ReadTimeout`.
Collection/filter/exact giữ nguyên.

- Mỗi attempt giữ timeout 5 giây; tổng phase có thể dài hơn một attempt.
  Không gọi đó là deadline HTTP hoặc latency SLA.
- Chỉ retry count read-only/idempotent; không retry query_points, encoder,
  ingestion, PostgreSQL, feedback hoặc reindex.
- ConnectTimeout, ConnectError, HTTP lỗi, validation/payload lỗi và lỗi khác
  giữ hành vi cũ; không fallback mock.
- Lần thứ hai còn lỗi vẫn theo đường 503 cũ. Encoder không chạy lại;
  DB/event persistence chỉ bắt đầu sau retrieval thành công.
- Completion log ghi `qdrant_count_retries=1`,
  `qdrant_count_retry_reason=read_timeout` khi đã retry, kể cả cuối cùng vẫn lỗi.
  Không log exception text, URL, query, ảnh hoặc credentials.
- Giữ model/index/config/dataset, filters, score/rank và response contract.
  Các kiểm tra payload/index cũ vẫn áp dụng.

Đây là sửa khả năng phục hồi trước count response timeout đã tái hiện,
**không khẳng định đã sửa độ trễ mạng/host/Qdrant bên dưới**. Giữ report lỗi;
không đổi baseline thành passed nhờ retry của sản phẩm.

## Phạm vi và provenance

Project/DB/volumes/collection test riêng đã giữ, cùng máy/cache. Ready hash
`0293c2dd…23da` khác ready050 của Chi/Khuê và collection lịch sử gây lỗi.
Không rebuild index, đổi ảnh/metadata hoặc sửa frozen artifacts.
Đã đối chiếu 86 file backend với checkout main.

Observer transport chỉ là entrypoint tạm ngoài Git trong project test, không
sửa source main. Helper ban đầu sai import path và dừng trước search được giữ
riêng, không gọi là lỗi sản phẩm hoặc semantic pass. Lượt sau đã sửa helper
có raw responses/logs và checksum input riêng.

## Kiểm chứng

- Unit: phục hồi một lỗi tạm; lỗi liên tục dừng ở hai attempts; không retry
  lỗi ngoài ReadTimeout; giữ filter/exact/versions, encoder chạy một lần,
  không leak retry marker sang request sau.
- HTTP loopback với qdrant-client thật: server fixture cố ý trả response chậm
  lần đầu; kiểm wrapper timeout và lần đọc thứ hai. Không gọi là benchmark
  hoặc lỗi tự nhiên mới.
- PostgreSQL: text/image phục hồi tạo đúng một event, không feedback; lỗi
  kéo dài giữ 503/không event; transaction/session trả về pool.
- Đã đạt **1361/1361 unit tests backend** trên checkout LF riêng, không skip,
  647,31 giây; gồm regression HTTP loopback. **8/8 PostgreSQL integration tests**
  đạt, không skip, 7,22 giây (hai ca phục hồi mới và sáu ca lỗi/persistence cũ).
- Lượt full unit ở checkout Windows ban đầu bị dừng khi gặp frozen raw hash
  mismatch ở queries.csv; xác nhận chỉ khác CRLF/LF với Git blob. Không sửa
  benchmark/checksum, không gọi lượt bị dừng là passed; lượt LF trên cùng bản
  sửa chạy trọn vẹn và đạt. 130 tests nhắm mục tiêu là tập có giao với full
  unit, không cộng thành một tổng coverage mới.
- Stack trên commit code `ecad6494cf0f5840748e0414117a19eda840ce2a`:
  **24/24 request ảnh có khoảng nghỉ trả HTTP 200**, không 5xx; ghép đủ 24
  request ID và audit 24 search events qua kết nối PostgreSQL mới READ ONLY.
- Sau đó **20/20 semantic E2E**, desktop/mobile, một worker, harness retries=0,
  không skip/flaky; 49,762 giây. CLIP/Qdrant/PostgreSQL thật, feedback dương/âm.
  Audit READ ONLY kiểm 26 events/10 receipts, đủ 8 UI receipts/4 UI âm;
  Qdrant 200 points, payload versions khớp. Không nhận toàn bộ events tích lũy
  trong DB là đã audit.
- Hai lượt runtime sau sửa **không có count timeout tự nhiên** và không cần
  dùng nhánh retry. Nhánh phục hồi được kiểm qua HTTP loopback và API/DB với
  lỗi fixture xác định; không gọi đó là một lần lỗi tự nhiên đã phục hồi.
- Đã đối chiếu 86 source files backend của container với checkout commit code;
  giữ nguyên 205 file input. Image kiểm được dựng bằng source overlay trên
  dependency image migrate đã có từ cùng Dockerfile/lockfile; `pip check` đạt.
  Không gọi đây là một lượt build sạch dependencies. Lượt build dependencies
  trước đó đã bị hủy để giảm tải máy, log được giữ riêng.
- Config E2E chỉ đổi đường dẫn import/test/output để không ghi đè output cũ;
  giữ assertions, viewport, timeout, một worker và retries=0.
- Đã stop đúng project và bỏ entrypoint/bind observer tạm, trả container về
  Uvicorn thông thường ở trạng thái stopped; giữ volumes/raw evidence.

[JSON tổng hợp và SHA-256 raw evidence](issue170-count-timeout-recovery.json)
phân biệt baseline lỗi, unit/PG fixtures và runtime sau sửa. Không suy local
thành CI/review hoặc phát hành mới.

Không sửa tag v1.0.0. Bản sửa cần PR vào develop và review retrieval của Chi,
diagnostics/persistence của Quỳnh Anh, kiểm chứng của Khuê.
