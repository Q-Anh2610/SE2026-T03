# Kịch bản latency và E2E K3 — Issue #205

Dự thảo cho `home-interior-1000-v1`. Chạy kiểm fixture được ngay. Quality,
latency và browser E2E thật chờ audit tích hợp #224 hoàn tất và đầu vào #205
được khóa. [Protocol và trạng thái bàn giao](../evaluation/issue205-candidate1000-protocol.md).

[Cấu hình đo dự thảo](../../evaluation/configs/issue205-candidate1000.draft.json)
và `latency-order.csv` được chuẩn bị offline. Lịch CLIP dự kiến có 20 query
text chọn từ validation W8 và 20 query ảnh similarity W8, sắp xếp theo
SHA-256 của UTF-8 `205:<query_id>` trong từng modality. Năm query đầu dùng
cho cold và warm-up. Pha warm chạy cả 20 query qua năm lượt tuần tự. Các
query này phục vụ đo thời gian riêng với bộ quality K3. Trước khóa, kiểm
bytes ảnh theo SHA-256 trong lịch và giữ attribution của nguồn W8.

## Cấu hình C5 CLIP đã khóa ngày 21/12/2026

[Manifest cấu hình đo](../../evaluation/configs/issue205-c5-clip-measurement.locked.json) pin source PR #234, Qdrant, PostgreSQL, qrels, lịch latency và biên bản HTTP. Hai route trả HTTP 200 với `mock=false`, đúng versions và ID thuộc snapshot. PostgreSQL đã commit hai search event. [Bàn giao của Chi](https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7898866533)

Quality text Anh–Việt đã có dữ liệu theo split và cấu hình runner. Sau khi khởi động lại đúng stack source đã pin và kiểm các hash, chạy validation trước lượt test. Latency đã có lịch 220 request và 20 ảnh đối chiếu checksum. Trước khi tính latency cần kiểm cơ chế restart riêng từng mẫu cold theo protocol. E2E còn thiếu fixture candidate1000 và xác nhận UI/proxy desktop/mobile. Chưa chạy benchmark thật.

## Kết quả kiểm stack trước lượt đo ngày 21/12/2026

- [PostgreSQL 17.12 và Qdrant C5](../evidence/issue205-runtime-preflight-20261221.json) đã được kiểm trên bản sao riêng. PostgreSQL restore thành công, revision `0005`, giao dịch chỉ đọc thấy 1.000 ID khớp snapshot. API tài sản trả HTTP 200 với `mock=false` cho danh sách đủ 1.000 asset và ba mẫu chi tiết, qua kiểm ASGI trên kết nối chỉ đọc. Hai bản sao Qdrant CLIP/E5 mỗi collection có 1.000 point và khớp hash payload/vector từ #218.
- Bootstrap API text và ảnh từ chối manifest `issue218-index-manifest-v1`. Loader text nhận `clip-text-index-manifest-v1` hoặc đi qua nhánh `image-index-manifest-v1`; loader ảnh yêu cầu `image-index-manifest-v1`. Cần Chi (#218) cung cấp binding C5 được API hỗ trợ để kiểm sentinel `mock=false`, versions và ID trên cùng origin. Kiểm lại kết nối DB qua cùng origin sẽ dùng để đo.
- Đã tách bốn JSONL quality theo split và ngôn ngữ từ [manifest khóa](../../data/benchmark/issue205/quality-inputs.lock.json). Lịch latency có 220 request dự kiến và 20/20 ảnh W8 khớp checksum. Endpoint đo, fixture E2E runtime và cấu hình đo cuối chờ binding. Chưa gửi request đo.

## Kiểm binding một lần trước khi đo

- Ghi source SHA, sạch hay dirty, máy/OS/CPU/RAM, Docker images, Node/
  Playwright, Python và dependency versions của runner. Ghi cache model,
  cách warm-up và phiên bản preprocessing, cùng hash gói data và candidate
  list đã tiếp nhận.
- Đối chiếu DB test, revision, collection/manifest Qdrant, versions model/
  index/config của các nguồn và biên bản Huyền. Xác minh tập ID của manifest,
  DB và các collection phục vụ trùng nhau. Giữ hash candidate list theo
  thứ tự công bố ở #199. Đối chiếu trên stack test cô lập với DB và index
  dùng cho candidate200.
- Chốt endpoint/profile, timeout client, filters, limit, page, order của
  request, điều kiện hợp lệ và unique output path. Kiểm health/OpenAPI
  qua origin chạy UI. Một search sentinel hợp lệ phải trả `mock=false`,
  đúng versions đã nhận và chỉ có ID thuộc snapshot. Ghi sentinel như
  kiểm setup. Khởi động lại app riêng cho từng mẫu cold.
- Thiếu bàn giao hoặc lệch binding thì ghi blocker kèm bằng chứng, owner
  và artifact cần bổ sung. Fixture tests vẫn được phép chạy offline.

## Latency qua HTTP

Đo từng profile và modality riêng qua cùng origin của stack test. Timer
monotonic tính từ khi gửi request đến khi nhận hết response body. Phạm vi
gồm upload multipart với ảnh, HTTP qua proxy, retrieval, metadata và lưu
search event. Browser rendering nếu cần là một phép đo riêng. Dùng
[`measure_call` và `summarize`](../../evaluation/performance.py) để ghi raw và
tính thống kê, giữ validation response ngoài timer.

| Pha | Kịch bản dự thảo | Bằng chứng |
| --- | --- | --- |
| Cold app | Mỗi profile/modal có 5 lần khởi động app mới. Dùng cùng DB/index/cache đã bàn giao. Chờ health, gửi đúng request đầu tiên trong danh sách cold đã chốt và không pre-warm bằng search. | Tách thời gian start→health, startup warm-up nếu có và latency request đầu. Ghi cả 5 mẫu. Nearest-rank p95 của 5 mẫu bằng max. |
| Warm-up | 5 request đại diện mỗi profile/modal, 1 client tuần tự. Khóa query IDs, thứ tự, payload ảnh và timeout trước lượt chạy. | Lưu mẫu warm-up với nhãn riêng. Lỗi warm-up hoặc sai binding cần xử lý trước lượt đo. |
| Warm measured | Đề xuất 20 query hợp lệ × 5 lượt tuần tự mỗi profile/modal, mục tiêu 100 lần thử. Thứ tự được khóa bằng seed 205. Giữ page 1, limit 12, filters rỗng ở phép đo chính. Nếu đo filters, mở phép đo riêng với payload cố định. | Raw có ID/phase/pass, HTTP status, latency, versions, result count và search event ID hoặc error category. Client retries = 0. Ghi retry phía service nếu có quan sát. |
| Tổng hợp | Tính p50/p95 nearest-rank trên response đúng contract, ghi số lần thử, số thành công/lỗi/timeout và số empty hợp lệ. Tính throughput từ successes / toàn wall window của pha warm. | Giữ latency từng ca lỗi trong raw và ghi mẫu số theo pha. Báo cold/warm riêng và mô tả giới hạn máy/cache. |

Bản nháp 5/5/100 là ngân sách **đề xuất trước chạy**. Nếu số query hợp lệ hoặc
tài nguyên khác dự kiến, chốt lại ngân sách và sample IDs trước khi đo. Để
so với W7, ghi rõ khác biệt giữa đo service và đo HTTP. Runner
[`run_issue150_performance.py`](../../scripts/run_issue150_performance.py)
gắn với cấu hình W6 đã khóa. Tái sử dụng phương pháp tổng hợp của
[#150](performance-w7.md) cho K3.

## E2E trên desktop và mobile

Dùng Test Plan #203 và [stack spec #149](../../frontend/tests/stack/search.spec.ts)
làm mẫu assertions. Trước chạy, tạo đầu vào E2E riêng từ manifest/preview
mapping và versions đã bàn giao. Chọn ID có trong manifest, filter thực
sự phân biệt được giữa các asset và case zero-result có bằng chứng. Preview
fixture từ chính asset được phép dùng để kiểm đường upload, audit và UI.
Quality ảnh dùng tập query riêng theo protocol.

| Ca | Thao tác | Kết quả phải kiểm |
| --- | --- | --- |
| E2E-01 Binding và danh sách | Qua origin UI, tải health/OpenAPI, list asset, đi đầu/cuối và mở detail. | List không filter có 1.000 asset, IDs duy nhất và thuộc gói #199. Detail khớp metadata DB. |
| E2E-02 Text và filters | Tìm text hợp lệ, áp filter, chuyển trang rồi mở detail/back. | HTTP 200, đúng profile/versions, IDs thuộc snapshot, khớp filter và không trùng qua trang. Dùng cửa sổ search của contract đang chạy. Contract hiện tại giới hạn 200 candidate. |
| E2E-03 Ảnh và upload | Tìm từ preview fixture đã kiểm checksum, áp filter và chuyển trang. | HTTP 200, đúng profile ảnh/versions, multipart payload hợp lệ, trang và detail nhất quán với response. |
| E2E-04 Empty và validation | Tìm với filter có tổ hợp rỗng đã kiểm, gửi ảnh hỏng và giá trị page/limit sai. | Empty hợp lệ trả 200 theo contract và UI hiển thị trạng thái rỗng. Input sai trả 400 và UI hiển thị lỗi. Tách hai nhóm kết quả. |
| E2E-05 Feedback và audit | Gửi Phù hợp/Không phù hợp cho hit text và ảnh. Thử gửi ID ngoài trang trả về bằng API trên stack test. | Feedback hợp lệ trả 201, storage PostgreSQL. Audit bằng kết nối đọc mới đối chiếu search event, ID của trang trả về, versions và feedback receipts. Gửi ID ngoài trang bị từ chối theo contract. |
| E2E-06 Dependency/error | Kiểm 503 và request ID trong kịch bản fixture hoặc môi trường test được cô lập cho ca lỗi. | UI hiển thị lỗi dependency thay vì empty thành công. Evidence ghi phase/status/request ID và phạm vi fixture. |

Khi stack thật sẵn sàng, dùng một worker và retries=0. Ghi case ID, browser/
viewport, source SHA, versions, command và exit code. Lưu report Playwright,
HTTP receipts, audit PostgreSQL/Qdrant chỉ đọc và trace lỗi trong thư mục
run riêng. Diff/report dùng IDs, counts và hashes phục vụ đối chiếu. Giữ
credentials, preview bulk và storage ngoài Git.

[`prepare_w7_e2e.py`](../../scripts/prepare_w7_e2e.py) chuẩn bị đúng candidate200
và tạo dữ liệu/index thử nghiệm. K3 dùng đầu vào đã được bàn giao. Chỉ định
cách bind E2E vào DB/index thật sau khi nhận contract receipt. Kiểm OpenAPI
runtime theo [API contract](../contracts/api-v1.md), rồi dùng
[E2E #149](e2e-search-w7.md) làm mẫu run/bằng chứng.

## Kiểm thử có thể chạy trước bàn giao

~~~powershell
rtk proxy backend/.venv/Scripts/python.exe -B -m pytest -c evaluation/pytest.ini evaluation/tests/test_issue205_label_coverage.py evaluation/tests/test_performance.py evaluation/tests/test_ranking_metrics.py -q -p no:cacheprovider
~~~

Các ca này xác minh đếm nhãn, tổng hợp latency và công thức ranking bằng
fixture. Run receipt thật sau này cần thêm hash query/split/qrels, lỗi,
thời lượng, input/output hashes và phạm vi model/cache.
