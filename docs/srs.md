# SRS — Hệ thống 3D Asset Semantic Search

- Phiên bản: **0.2 — cập nhật bản nộp W8**, ngày 03/12/2026; bổ sung bàn giao evaluation ngày 05/12 tại [#174](https://github.com/Q-Anh2610/SE2026-T03/issues/174), kế thừa [#172](https://github.com/Q-Anh2610/SE2026-T03/issues/172).
- Source đối chiếu: develop `f0b9962e9288bb6762d96522fbfba8d9cb183d29`.
- Nguồn yêu cầu ban đầu: kế hoạch AI-04 v1.0 ngày 08/10/2026; SRS W1 được giữ trong lịch sử Git. Bản W8 bổ sung quyết định đã triển khai từ code, contract, ADR và bằng chứng, không coi các chi tiết này là trích từ PDF.
- Trạng thái: tài liệu đối chiếu hiện trạng, chờ review cho Issue #172; không xác nhận release `v1.0.0` hoặc nghiệm thu toàn M7. Số PR thực tế được bổ sung khi mở, không suy từ số Issue.

## 1. Mục đích và phạm vi

Ứng dụng web giúp tìm asset 3D bằng mô tả hoặc ảnh tham chiếu, dựa trên ảnh preview
và metadata. Người dùng xem kết quả xếp hạng, lọc thuộc tính, mở chi tiết và gửi
feedback phù hợp/không phù hợp. Nhóm vận hành ingestion theo batch, index có
phiên bản và evaluation tái lập. [ROADMAP](../ROADMAP.md) là kế hoạch tổng thể;
[kiến trúc](architecture/system-overview.md) giải thích implementation hiện có.

MVP đã có các đường code text/image search, asset list/detail, explanation,
feedback PostgreSQL, jobs/status và reindex có kiểm soát. Khả năng chạy thật
phụ thuộc cấu hình, metadata và index/model cache tương thích; route tồn tại
không tự chứng minh dependency đã sẵn sàng. Mặc định phát triển/Compose dùng
search mock và feedback RAM, **không phải semantic stack đã nạp dữ liệu**.

Ngoài phạm vi bản này: sinh mesh, huấn luyện model từ đầu, phân tích hình học,
viewer GLB tương tác, multi-view, tự sinh caption, tài khoản/role/SSO và tự động
activate index mới. Chi tiết asset hiện là preview 2D và metadata, không phải
trình xem mesh 3D. SigLIP 2 có mã/thử nghiệm riêng nhưng không là default API.

## 2. Thuật ngữ, tác nhân và quyền

| Thuật ngữ | Nghĩa trong hệ thống |
|---|---|
| Asset | Một đối tượng có `asset_id` ổn định, nguồn, metadata và preview nếu có |
| Candidate window | Tối đa 200 asset sau lọc/dedup dùng để phân trang search; không phải tổng toàn thư viện |
| Search event | Một request search thành công đã commit, gồm truy vấn, filters, IDs của trang kết quả và versions |
| Feedback | Boolean relevance của một asset thuộc đúng trang kết quả event; khác nhãn benchmark 0/1/2 |
| Snapshot / index version | Định danh dữ liệu và index; không đồng nhất với Git SHA của source hoặc ID event |
| p50/p95 | Phân vị latency với phạm vi đo, mẫu, máy và cold/warm được công bố |

| Tác nhân | Quyền / cách thao tác |
|---|---|
| Người tìm kiếm | Search, filters, detail, feedback công khai; không có bước đăng nhập |
| Người vận hành | Chạy CLI ingestion/indexing bằng quyền máy; GET jobs và POST reindex cần `X-Admin-Key` |
| Thành viên evaluation | Chạy runner trên inputs/model/index đúng pins; không tự thay runtime phục vụ |

Admin API dùng khóa local/nội bộ tối thiểu 32 ký tự, không phải hệ thống phân
quyền theo người dùng. Không cấu hình key trả 503; thiếu/sai key trả 403.
Không đưa key vào Git, URL hoặc bundle frontend. Ingestion chưa có HTTP upload
dataset tùy ý. Xem [jobs contract](contracts/jobs-status-w5.md).

## 3. Bối cảnh và dữ liệu

React/TypeScript gọi FastAPI qua HTTP; PostgreSQL giữ metadata và lịch sử nghiệp
vụ, Qdrant giữ vectors/payload cho retrieval. Preview/model cache/storage nằm
ngoài Git; đường dẫn local không được coi là URL công khai. API chỉ xuất URL
HTTP(S) hợp lệ; chưa có route phục vụ file preview/model local.

Dataset là Objaverse subset miền nội thất. Phân biệt sample setup 5 asset,
candidate benchmark `home-interior-clear-200-v3` gồm 200 asset và snapshot 354
asset của các lượt tích hợp trước. Không thay lẫn snapshot chỉ vì chạy được.
Mục tiêu kế hoạch mở rộng 1.000–3.000 asset chưa được xác nhận bởi các báo cáo
200/354 asset; không dùng mục tiêu đó như quy mô đã nghiệm thu.

Asset giữ source/source_id/source_url/author/license, name/description/tags,
category/formats/face_count, thumbnail/model path, checksum, ingestion status,
model/index version và timestamps. Trường thiếu giữ null hoặc mảng rỗng theo
schema; không suy license, số mặt hoặc vật liệu từ ảnh. Nguồn/license thiếu
không tự thành quyền phân phối. Xem [dataset sample/provenance](guides/dataset-sample-142.md).

## 4. Yêu cầu chức năng và quy tắc hiện hành

Giữ FR-01 đến FR-11 từ SRS W1 để truy vết; thêm FR-12 cho reindex đã triển khai.
Các tiêu chí dưới đây mô tả hành vi cần duy trì, không phải tự tích toàn bộ tests.

| ID | Yêu cầu / tiêu chí kiểm chứng | Nguồn implementation/contract |
|---|---|---|
| FR-01 | Text query trim 1–500 Unicode code points, nhận filters/page/limit; service trả asset duy nhất, score/rank/versions và event đã lưu | [Text contract](contracts/text-search-w3.md) |
| FR-02 | Upload JPEG/PNG decode được, file ≤5 MiB, mỗi chiều ≤4096 px; tìm preview tương tự, lưu hash tham chiếu ảnh và event | [Upload](contracts/image-upload-w4.md), [image API](guides/image-search-api.md) |
| FR-03 | Lọc category/license/format và khoảng face_count, AND trước chọn candidate/phân trang; không đoán metadata thiếu | [API v1](contracts/api-v1.md) |
| FR-04 | Hiển thị loading/empty/error, results và pagination; không coi request lỗi là kết quả mới thành công | [Frontend](../frontend/README.md) |
| FR-05 | List/detail đọc PostgreSQL; detail có preview, metadata/nguồn/license nếu có và trạng thái không tìm thấy; chưa có viewer GLB | [Asset API](guides/asset-api.md) |
| FR-06 | Explanation nêu tín hiệu retrieval thật; API service dùng cosine [-1,1], score không là xác suất/độ chính xác phần trăm | [Explanation](contracts/search-explanation-w5.md) |
| FR-07 | Lưu feedback true/false vào PostgreSQL sau kiểm event, asset và result snapshot; 201 chỉ sau commit; không báo lưu nếu DB lỗi | [Feedback](contracts/feedback-w4.md) |
| FR-08 | CLI batch chuẩn hóa, retry preview có giới hạn, checksum và upsert không trùng; lỗi một asset có report và rollback riêng | [Ingestion incremental](contracts/ingestion-incremental-w6.md) |
| FR-09 | Admin xem list/detail jobs PostgreSQL, lọc kind/status, thấy progress/result/error; GET 200 không có nghĩa job succeeded | [Jobs](contracts/jobs-status-w5.md) |
| FR-10 | Retrieval dùng index/model tương thích, trả versions thực; mapping metadata/index không hợp lệ phải báo lỗi, không fallback mock | [Bàn giao retrieval W8](guides/issue161-w8-retrieval-handoff.md) |
| FR-11 | Evaluation tái lập bằng frozen config, split/nhãn và provenance; tách quality/service latency/HTTP-UI và validation/test | [Tổng hợp W8 #167](evaluation/issue167-w8-evaluation-report.md), [runbook/demo](guides/evaluation-reproducibility-w8.md), [benchmark #128](evaluation/issue128-w6-test-benchmark.md), [performance #150](evaluation/issue150-w7-performance.md) |
| FR-12 | Admin yêu cầu reindex profile được phép bằng request_id; job/output riêng, không tự activate hoặc ghi đè reference index | [Reindex](contracts/reindex-w5.md) |

### Filters, phân trang và ranking

- `page` ≥1; `limit` 1–50, mặc định page=1/limit=12. JSON text không nhận bool,
  float hoặc chuỗi số thay integer. Asset list dùng query; image dùng multipart
  `filters` là **chuỗi JSON**, text dùng object `filters`.
- Category/license khớp chính xác sau trim, phân biệt hoa/thường; format là
  thành viên mảng formats. Cận face_count không âm, inclusive, min≤max.
  Field null/bỏ qua nghĩa không lọc; metadata thiếu không khớp điều kiện tương ứng.
- Service baseline lọc ở retrieval, gom mỗi asset bằng max score, sort score
  giảm rồi asset_id tăng trước cắt 200. API kiểm phòng vệ metadata PostgreSQL;
  candidate thiếu/mâu thuẫn không bị âm thầm bỏ để giả thành công.
- `total` search là số candidates trong cửa sổ ≤200, không phải tổng thư viện.
  `rank` **bắt đầu từ 1 trên mỗi trang**; total=0 thì pages=0; trang vượt phạm vi
  trả results rỗng/200. List asset độc lập sort asset_id ASC.

### Event, feedback và lỗi

- Trong service mode, mỗi request search thành công tạo event mới, kể cả empty,
  đổi trang hoặc retry. `query_id=search_event_id` là cùng UUID; lưu đúng IDs của
  **trang đã trả**, filters và model/index/config/dataset versions thực tế.
- Retrieval/mapping/response validation đi trước event commit. Validation hoặc
  retrieval thất bại không ghi event thành công; lỗi commit rollback và trả 500.
  Session được đóng theo request. Không nhận mock versions cho service thật.
- Image query lưu `sha256:<hex>` của bytes ảnh, không lưu một kho ảnh upload
  hoặc cung cấp URL tải lại ảnh. Text event lưu query text đã trim.
- Feedback yêu cầu JSON Boolean; event/asset tồn tại và asset thuộc result
  snapshot. Mỗi lần gửi hợp lệ tạo row mới, kể cả đổi lựa chọn/retry; **không có
  idempotency feedback**. Event cũ thiếu snapshot yêu cầu search lại.
- Frontend đọc runtime `/openapi.json` để chọn đúng feedback contract; không trộn
  event mock trong RAM với feedback PostgreSQL. Chọn feedback database riêng
  bằng `APP_FEEDBACK_SOURCE=database`, không tự đổi khi bật service search.
- API dùng envelope `error.code/message/details`, validation 400 thay 422.
  404 cho asset/event/job không có, 500 cho lỗi nội bộ/DB, 503 khi dependency
  search chưa sẵn sàng; admin có 403 và reindex resource bận có 409.
  Lỗi do nginx có thể không dùng envelope backend. [API v1](contracts/api-v1.md)
  là đầu mối error codes và bốn OpenAPI modes.

## 5. Yêu cầu phi chức năng và bằng chứng

| ID | Yêu cầu / hiện trạng | Bằng chứng và giới hạn |
|---|---|---|
| NFR-01 | Báo p50/p95 theo loại truy vấn, máy/cấu hình/phạm vi và cold/warm; không đặt SLA chưa thống nhất | #150: warm service text CLIP+E5/RRF p50/p95 1579.2682/1897.4766 ms (126 samples), image CLIP 254.4324/320.7342 ms (36). CPU/local Qdrant; không gồm HTTP/nginx/DB/UI. Đây là số đo của Khuê, không là phép đo mới của #172 |
| NFR-02 | Khai báo quy mô và dung lượng thực tế theo metadata/preview/vector/cache | 200/354 là snapshots đã có evidence, không là ngân sách byte. Chưa có ngân sách GB/GiB hoặc phép nghiệm thu storage toàn bộ bản release; cache/sample/index khác nhau không cộng thành một dataset |
| NFR-03 | Dựng theo README trên checkout/môi trường cô lập, ghi cache và mức cô lập | [Docker W7](guides/docker-clean-setup-w7.md), [smoke #146](evidence/issue146-integration-readiness.md); healthy/mock không chứng minh semantic retrieval |
| NFR-04 | Pin checkpoint/revision/preprocessing/dimension/snapshot/index/config; giữ raw hashes, seed và provenance để tái lập | [ADR](adr/0001-w6-retrieval-config.md), [freeze](guides/issue114-w6-freeze.md). Không normalize frozen artifacts để vượt gate |
| NFR-05 | Transaction và lỗi có thể truy vết; một asset hỏng không mất cả batch, DB lỗi không giả báo lưu | [Ingestion W6](contracts/ingestion-incremental-w6.md), [API/DB W5](guides/w5-api-integration.md); không có retry DB tự động hay transaction nguyên tử giữa PostgreSQL/Qdrant |
| NFR-06 | Validate bytes ảnh và quyền admin; không lộ secrets/SQL/raw exception trong response/logs | [Upload](contracts/image-upload-w4.md), [logging](contracts/request-logging-w6.md). File limit 5 MiB khác proxy body limit; admin key chưa thay auth công khai đầy đủ |
| NFR-07 | UI có loading/empty/error/retry, keyboard/focus và responsive cơ bản | [UI W6/W7](evidence/w6-search-navigation.md); bằng chứng viewport/screen reader có phạm vi, không tuyên bố chứng nhận WCAG toàn bộ. Client timeout 15 giây không là SLA backend |
| NFR-08 | Đánh giá trên query/qrels đã khóa, tách validation/test, text/image; công bố cỡ mẫu và giới hạn nhãn | #128: 42 text tiếng Anh +12 image similarity test trên candidate200. Không phải same-ID; chưa chứng minh chất lượng tiếng Việt hoặc SigLIP tốt hơn tương đương. Recall theo nhãn đã biết |

Cold #150 là fresh Python/model process (3 samples/type), không flush OS cache;
p95 với n=3 bằng max. Không suy throughput concurrent từ concurrency=1 hoặc
gắn latency RRF service cho API CLIP. Xem [phương pháp performance](guides/performance-w7.md).

## 6. Use cases

### UC-01 — Tìm kiếm asset bằng văn bản

- **Tác nhân/mục tiêu:** người tìm kiếm tìm asset theo mô tả; FR-01/03/04/06/10.
- **Tiền điều kiện:** dùng service mode, model/index tương thích và metadata DB;
  mock chỉ phục vụ phát triển. Không cần đăng nhập.
- **Kích hoạt:** gửi query cùng filters/page/limit.
- **Luồng chính:** (1) UI loading; (2) API trim/validate; (3) CLIP encode text;
  (4) retrieval lọc/dedup/sort/cắt tối đa 200; (5) API đối chiếu DB và chia trang;
  (6) commit event với IDs trang/versions; (7) trả 200, UI hiện kết quả/detail/feedback.
- **Thay thế:** empty hoặc page vượt phạm vi vẫn 200, event mới và mảng rỗng;
  đổi trang/retry là request và event mới. Không tự bật E5/RRF vào API.
- **Ngoại lệ:** query/filters/page sai →400; model/index/mapping chưa sẵn sàng
  →503, không fixture fallback; DB/commit lỗi →500, không trả success giả.
- **Hậu điều kiện/nghiệm thu:** response có cùng UUID query/event, rank từng
  trang từ 1, IDs duy nhất đúng filters và versions thực; event đã commit trước 200.

### UC-02 — Tìm kiếm asset bằng ảnh preview

- **Tác nhân/mục tiêu:** người tìm kiếm upload ảnh để tìm preview tương tự; FR-02/03/04/10.
- **Tiền điều kiện:** service image/CLIP/index và DB tương thích; người dùng có ảnh local.
- **Kích hoạt:** chọn file, xem preview rồi gửi multipart `image`, `filters`, page/limit.
- **Luồng chính:** (1) UI loading; (2) kiểm file JPEG/PNG bằng decode, ≤5 MiB,
  mỗi chiều ≤4096; (3) tạo hash tham chiếu và CLIP image embedding;
  (4) retrieval áp dụng cùng quy tắc lọc/xếp hạng; (5) mapping DB/chia trang;
  (6) commit image event và IDs trang/versions; (7) trả 200 và hiển thị kết quả.
- **Thay thế:** thay ảnh trước khi gửi dùng ảnh mới; empty/page vượt phạm vi
  có event hợp lệ. Không khẳng định tìm đúng cùng asset ID hoặc nhận dạng hình học.
- **Ngoại lệ:** thiếu file/form/filters sai hoặc ảnh hỏng/quá giới hạn →400
  với mã upload tương ứng; retrieval unavailable →503; DB →500.
- **Hậu điều kiện/nghiệm thu:** kết quả duy nhất đúng filters, event query_type=image
  giữ hash và versions; không tạo kho ảnh upload. Decode bytes không chỉ kiểm đuôi file.

### UC-03 — Lọc thuộc tính asset

- **Tác nhân/mục tiêu:** người tìm kiếm thu hẹp list hoặc search; FR-03/04.
- **Tiền điều kiện:** biết trường/value được hỗ trợ; search giữ query text/ảnh hiện hành.
- **Kích hoạt:** áp dụng hoặc xóa category/license/format/cận face_count.
- **Luồng chính:** (1) UI gửi đúng representation; (2) API validate;
  (3) DB list hoặc retrieval áp dụng AND trước phân trang;
  (4) search đối chiếu DB, ghi event mới; (5) UI hiện filters và trang kết quả.
- **Thay thế:** bỏ filter chạy lại với điều kiện còn lại; metadata null không
  khớp điều kiện tương ứng; không kết quả thì empty, không nới filter ngầm.
- **Ngoại lệ:** cận âm/min>max/filter sai →400; dịch vụ lỗi hiển thị error,
  không gọi dữ liệu cũ là kết quả mới. Casing khác như `Nội Thất`/`Nội thất`
  có thể khác kết quả vì exact match.
- **Hậu điều kiện/nghiệm thu:** đúng AND/null/casing và min/max inclusive;
  không chỉ lọc các thẻ đã tải trên UI. List không tạo search event.

### UC-04 — Gửi phản hồi độ phù hợp

- **Tác nhân/mục tiêu:** người tìm kiếm đánh giá một kết quả; FR-07.
- **Tiền điều kiện:** event search thật đã commit, asset thuộc đúng trang kết quả;
  feedback database được cấu hình, UI xác định đúng runtime contract.
- **Kích hoạt:** chọn Phù hợp hoặc Không phù hợp.
- **Luồng chính:** (1) UI gửi event/asset và relevance Boolean;
  (2) API kiểm và khóa đọc event/asset trong transaction;
  (3) kiểm result snapshot; (4) tạo feedback, validate response và commit;
  (5) trả 201/storage=postgresql/mock=false; (6) UI mới báo đã lưu.
- **Thay thế:** không feedback vẫn tiếp tục search; đổi đánh giá/gửi lại tạo
  row mới. Retry sau mất response có thể trùng feedback, không tự dedup.
- **Ngoại lệ:** payload sai →400; event/asset thiếu →404; asset không thuộc event
  hoặc event cũ thiếu snapshot →400; DB lỗi →500, UI chưa báo lưu thành công.
- **Hậu điều kiện/nghiệm thu:** feedback true/false truy vết được tới query,
  asset và versions qua event; kiểm bằng kết nối DB mới khi nghiệm thu persistence.

### UC-05 — Xem danh sách và chi tiết asset

- **Tác nhân/tiền điều kiện:** người tìm kiếm; PostgreSQL sẵn sàng; FR-05.
- **Luồng:** list có filters/page → chọn ID từ list/search → GET detail → UI
  hiện preview, metadata/nguồn/license; Back trở lại trạng thái tìm kiếm.
- **Ngoại lệ/hậu điều kiện:** ID không tồn tại →404/không tìm thấy, DB →500;
  thiếu URL/ảnh/metadata có placeholder, không suy giá trị giả. Không hiển thị mesh 3D.
- **Nghiệm thu:** cùng asset ID giữa search/detail; source URL an toàn;
  loading/not-found/error khác nhau; điều hướng theo [bằng chứng UI](evidence/w6-search-navigation.md).

### UC-06 — Xem jobs và yêu cầu reindex quản trị

- **Tác nhân/tiền điều kiện:** người vận hành có admin key; FR-09/12.
  Reindex mặc định tắt, cần inputs/cache/output và profile `clip-candidate200-v1`.
- **Luồng:** (1) đọc jobs có filters/page; (2) xác nhận reindex với UUID request_id;
  (3) commit queued rồi trả 202/job_id/status_url; (4) worker nền chạy runner và
  xác minh output; (5) UI theo dõi queued/running/succeeded/failed qua GET job.
- **Thay thế:** cùng request_id →200/reused=true/job cũ kể cả failed; request ID
  khác khi resource bận →409; muốn operation mới sau terminal dùng UUID mới.
- **Ngoại lệ:** thiếu key cấu hình →503, sai key →403, input sai →400,
  reindex unavailable →503, commit request lỗi →500. Sau 202, operation có thể
  failed trong GET 200; crash/lỗi ghi terminal có thể giữ queued/running.
- **Hậu điều kiện/nghiệm thu:** chỉ sau kiểm manifest/count/search và commit mới
  báo succeeded; progress null là chưa đo, không là 0%. Output index UUID riêng,
  không activate, không cập nhật searchable hay đồng bộ payload tự động.
  Chưa có HTTP retry/cancel/resume hoặc auto-recovery worker.

## 7. Ma trận truy vết và bằng chứng

| Phạm vi | FR / UC | Nguồn kiểm chứng đã công bố (không là lượt chạy mới #172) |
|---|---|---|
| Text/image, filters, event | FR-01/02/03/04/10; UC-01/02/03 | [#161 demo HTTP](guides/issue161-search-demo.md), [E2E #149](guides/e2e-search-w7.md) |
| Detail/UI | FR-05; UC-05 | [Asset verification](guides/asset-api-verification.md), [UI W6/W7](evidence/w6-search-navigation.md) |
| Explanation | FR-06; UC-01/02 | [Contract](contracts/search-explanation-w5.md), [W5 integration](guides/w5-api-integration.md) |
| Feedback | FR-07; UC-04 | [API guide](guides/feedback-api.md), [UI âm/DB audit](evidence/issue149-negative-feedback-ui.md) |
| Ingestion | FR-08 | [Batch validation](guides/ingestion-batch-validation.md), [incremental W6](contracts/ingestion-incremental-w6.md) |
| Jobs/reindex | FR-09/12; UC-06 | [Jobs guide](guides/jobs-status-api.md), [reindex guide](guides/reindex-api.md), [diagnostics](guides/job-failure-diagnostics-w6.md) |
| Evaluation/tái lập | FR-11; NFR-01/03/04/08 | [Tổng hợp W8](evaluation/issue167-w8-evaluation-report.md), [tái lập/demo](guides/evaluation-reproducibility-w8.md), [quality #128](evaluation/issue128-w6-test-benchmark.md), [performance #150](evaluation/issue150-w7-performance.md), [readiness #146](release/w7-integration-readiness.md) |

## 8. Quyết định đã chốt, giới hạn và phần cần đối chiếu W8

| Nội dung từng để mở ở W1 | Hiện trạng W8 |
|---|---|
| Miền dữ liệu / model | Nội thất; HTTP baseline CLIP. Frozen evaluation text CLIP+E5/RRF k20, weights 1/1. Không gọi fusion là default API |
| Retrieval / filters / event / feedback | Cửa sổ 200, limit≤50, rank mỗi trang; AND/null/casing và append-only feedback theo mục 4 |
| Upload / API | JPEG/PNG, 5 MiB, 4096 px; API và bốn OpenAPI modes tại [API v1](contracts/api-v1.md). Đây là quyết định triển khai, không phải thông số từ PDF |
| Latency / storage / quy mô | Có số đo đúng phạm vi; chưa có SLA, ngân sách GB/GiB hoặc nghiệm thu 1.000–3.000 asset |
| Tái lập local | Missing cache/input/index là gate môi trường, không tự là bug sản phẩm. Giữ [giới hạn local #146](evidence/issue146-integration-readiness.md), không sửa raw pins |
| Báo cáo cuối / release | [#167 đã bàn giao](evaluation/issue167-w8-evaluation-report.md) qua PR #176, merge `d8947c0`; [runbook](guides/evaluation-reproducibility-w8.md) tách metric offline, service và HTTP/UI. Raw W6 text dùng 38 query positive cho Recall, đủ 42 cho nDCG/Hit; không gán số đo lịch sử cho lượt mới. Candidate #169, main #170 và release #174 vẫn là các bước riêng |

## 9. Bàn giao tài liệu #172

Bản này và [kiến trúc](architecture/system-overview.md) cập nhật trực tiếp yêu
cầu/luồng, liên kết code/contract/evidence; không thêm tính năng hoặc đổi schema.
[Báo cáo rà soát #172](evidence/issue172-srs-architecture-review.md) ghi kiểm tra
local và phần review còn chờ. Duy review UI, Huyền review ingestion khi liên quan,
Chi review model/index và Khuê review phạm vi số đo; không ghi họ đã xác nhận
nếu chưa có review thực tế. PR vào develop cần checks và reviewer khác tác giả.
Không tự đóng #172 hoặc đánh dấu M7/release hoàn thành từ tài liệu này.
