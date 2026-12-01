# W8: quyết định thí nghiệm và giới hạn retrieval - #161

Tổng hợp kết quả W6/W7 và bổ sung smoke/demo ngày 01/12/2026; không chạy benchmark hoặc chọn lại cấu hình.
[Inventory source/model/index](../guides/issue161-w8-retrieval-handoff.md).

## Quyết định từ validation

[ADR W6](../adr/0001-w6-retrieval-config.md) chọn **text evaluation CLIP + E5,
RRF k=20, weights 1/1**. Primary binary nDCG@10 được nhóm chốt sau khi xem grid
W5; không mô tả như tiêu chí đặt trước thí nghiệm. Không có equivalence epsilon,
ngưỡng improvement hoặc latency budget định lượng đã khóa.

Validation: `home-interior-text-v2`, 28 query tiếng Anh, snapshot
`home-interior-clear-200-v3`, 200 candidates, filters `{}`, windows/cutoff 200.
Positive relevance >=1, binary gain. Recall macro trên 21 query có positive;
Hit/nDCG trên 28, gồm 7 no-positive query ở 0.

| Phương án | Recall@5 | Recall@10 | Hit@10 | Binary nDCG@10 |
|---|---:|---:|---:|---:|
| CLIP-only | 0.32947 | 0.49300 | 0.75000 | 0.46982 |
| E5-only | 0.16651 | 0.35016 | 0.67857 | 0.36223 |
| RRF k=10 | 0.35006 | 0.56414 | 0.75000 | 0.52589 |
| RRF k=20 (chọn) | 0.35848 | 0.55620 | 0.75000 | 0.53126 |
| RRF k=60 | 0.31933 | 0.53809 | 0.75000 | 0.52149 |

k20 tăng nDCG@10 khoảng 0.00537, giảm Recall@10 khoảng 0.00794 so với k10.
Nhóm chấp nhận đánh đổi; không kết luận ý nghĩa thống kê hoặc tối ưu ngoài tập đo.
CLIP-only vẫn là baseline HTTP/UI. E5-only không được chọn; SigLIP 2 ảnh chưa có
phép so quality/latency tương đương đủ để thay CLIP. Image evaluation giữ CLIP.

Nguồn: [report validation #91](issue91-e5-rrf-validation-20261114.md),
[raw grid evidence](../evidence/issue91-e5-rrf-validation-20261114.json),
[đối chiếu archive #105](../evidence/issue105-archive-metrics-review-20261116.json).

## Held-out: chỉ báo cáo kết quả sau khóa

[Report #128](issue128-w6-test-benchmark.md) và
[raw report hoàn chỉnh](../../evaluation/results/issue128-w6-20261119-rerun1/report.json)
ghi 42/42 text và 12/12 image query thành công. Thư mục `rerun1` là lượt hoàn chỉnh;
không dùng kết quả partial hoặc cộng các lượt thành tổng mới.

| Split / pipeline | Mẫu số | Binary nDCG@10 | Recall@5 | Recall@10 | Hit@10 |
|---|---|---:|---:|---:|---:|
| Text test, CLIP+E5/RRF k20 | 42 cho nDCG/Hit; 38 positive cho Recall | 0.668253 | 0.342925 | 0.579803 | 0.880952 |
| Image similarity test, CLIP | 12 | 0.664639 | 0.484568 | 0.593526 | N/A |

Text test có 4 query không positive; giữ Hit/nDCG bằng 0. Image không có same-ID
query nên không gán Hit@K cùng-ID. Các số text fusion này không phải quality của
API CLIP baseline. Không so test score với validation để tuyên bố improvement,
không dùng held-out chọn query demo, expected IDs, tolerance, model hoặc k.

## Latency: giữ đúng boundary và máy

| Evidence | Điều kiện | Kết quả / giới hạn |
|---|---|---|
| W5 validation, run k20 | CPU Windows 11 build 26200; Python 3.13.7; Intel64 Family 6 Model 140 Stepping 2; Torch threads 4/4; 5 warmup/mode + 10 lần/query | p50/p95 CLIP 425.22/597.57 ms, E5 388.80/488.27 ms, fusion 911.91/1217.07 ms; service wall time, không gồm model load/index build, không phải HTTP |
| W6 held-out #128 | CPU AMD64 Windows 11 build 26200; Python 3.13.15; torch 2.8.0, transformers 4.57.1, qdrant-client 1.15.1; offline, Qdrant bản sao; 1 lần/query, 0 warmup | Text p50/p95 1573.75/2270.06 ms (42 mẫu); image 216.88/8163.30 ms (12 mẫu). Nearest-rank, p95 ảnh là max; service call gồm encode/audits/Qdrant/fusion, ảnh gồm read/decode |
| Runtime #159 tại `2cd0e5a` | Khuê, Windows/Ryzen 7 5800HS, Docker Linux, CLIP CPU 4 threads; ba backend process riêng; UI 15s, retries=0 | Full 16/16, text-first 1/1, image-first 1/1; request đầu full text/image 2132.551/3329.254 ms; riêng text/image 8425.472/4563.322 ms |

Không gộp các protocol/máy hoặc suy service latency thành HTTP/UI latency. Không
kiểm soát tải nền/cache toàn host trong các lượt runtime; startup/warmup là phần
riêng. Peak RAM/CPU utilization/cache footprint chưa có phép so tương đương.

[Bằng chứng runtime của Khuê](https://github.com/Q-Anh2610/SE2026-T03/pull/159#issuecomment-7257804476)
gồm 28/28 search HTTP 200 có timing API/retrieval, 26 response UI nối request ID,
full audit 22 events + 6 receipts; mỗi ca riêng 2 events, không receipts. Index 200
points giữ nguyên fingerprint. Full feedback có 4 UI true + 2 API false; direct
API false không thay bằng chứng nút Không phù hợp trên UI.

[Chi review source/evidence](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7258268126):
lock wait 0.010-0.100 ms trong bốn request đầu chưa trội; image-first có Qdrant
query 2786.462 ms > forward 1056.165 ms. Text-first có metadata 5936.301 ms và
event_commit 961.170 ms; metadata không đồng nghĩa riêng SQL. Spans lồng nhau,
không cộng mọi phase thành tổng. Chưa thấy bằng chứng cần đổi encoder/index.
Đây là review evidence của Chi, không phải Chi chạy runtime/DB của Khuê.

[Quỳnh Anh đã tiếp nhận](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7275685643)
và chấp nhận phần API/DB trong phạm vi các lượt đó, chọn #159 làm đường tích hợp.
Giữ lỗi lịch sử `0210600` (UI abort/nginx 499), không áp timing mới ngược để kết
luận root cause hoặc coi cold-start đã ổn định/đạt SLA. Tại snapshot 01/12, #147/#149 đã đóng và #159/#164 đã merge; việc nghiệm thu không xóa phạm vi/giới hạn của phép đo cũ.

## Bổ sung: xác nhận UI của Duy trên cùng candidate

[Comment Duy tại #159](https://github.com/Q-Anh2610/SE2026-T03/pull/159#issuecomment-7278034570)
ghi đúng SHA `2cd0e5aa88330c2b5d3c4f0ceb4460556f075d9e`, Fedora 45,
Podman rootless 6.2.0 / Docker Compose CLI 5.6.1, Python backend 3.13.18,
Chrome 157.0.8103.78; stack test riêng CLIP 200 assets, timeout UI 15s, retries=0.

| Lượt Duy kiểm | Startup tới Application startup complete | Request UI desktop đầu | Backend duration |
|---|---:|---:|---:|
| Text-first sau restart riêng | 7.592 s | HTTP 200, 454 ms | 404.138 ms |
| Image-first sau restart riêng | 5.905 s | HTTP 200, 468 ms | 416.119 ms |

Desktop 1280px/mobile 390px: text/image hiển thị 12 kết quả, trang 2 HTTP 200;
Phù hợp trả POST 201, storage=postgresql, mock=false, relevance=true (4 UI receipts).
Duy không ghi page errors/failed search requests trong các lượt đạt. Lỗi proxy
upstream IP cũ ở vòng trước không tái diễn sau làm mới frontend proxy trong lượt
xác nhận; không biến quan sát này thành sửa lỗi cold-start chung.

Đây là evidence UI của Duy, khác máy và lượt của Khuê; không cộng thành suite mới
hoặc coi là Chi tự chạy. Backend duration, UI time và startup có boundary khác
nhau; không so để tuyên bố model nhanh hơn hoặc SLA. Comment chỉ có bằng chứng
UI Phù hợp tại thời điểm comment. [PR #164](https://github.com/Q-Anh2610/SE2026-T03/pull/164) sau đó bổ sung Không phù hợp: Khuê 4/4 ca âm và full 20/20, Duy độc lập 4/4; audit full 26 UI events + 10 receipts (4 UI true, 4 UI false, 2 API false). Runtime các lượt này pin 2cd0e5a, harness có provenance riêng; không gán thành Chi tự chạy hoặc phép đo trên merge commit. #159/#164 nay đã merge, gate source của Chi được đáp ứng.

## Tái lập W7 và những điều chưa chứng minh

[Rebuild của Chi](../evidence/issue135-w7-rebuild-20261126.md): CLIP/E5 đều 200/200,
0 failed/skipped, vector max delta 0.0 tại tolerance 1e-6 đã định trước, persisted
reopen và service smoke đạt; 310 fixture regression passed trên checkout thật.
Lượt đo có base `bff65ac`, dirty=true, không gán commit triển khai sau cho lượt đó.
[Khuê tái lập độc lập](https://github.com/Q-Anh2610/SE2026-T03/pull/144#issuecomment-7200920608)
và [review mapping PASS](https://github.com/Q-Anh2610/SE2026-T03/pull/144#issuecomment-7222502276).
Delta độc lập khoảng 5.029e-7 (CLIP) / 1.527e-7 (E5), trong 1e-6; không thay tolerance.
Issue #135 đóng, #144 merged; các trường pending/authorization trong raw report
vẫn là trạng thái lịch sử, không sửa để trông như được duyệt.

Giới hạn cần trình bày trong demo:

- Miền nội thất 200 assets, nhãn relevance theo tập đã biết; chưa đại diện toàn bộ
  thư viện 3D hoặc chứng minh chất lượng tiếng Việt. Tên E5 multilingual không thay benchmark.
- CLIP so tín hiệu preview; không phân tích mesh/hình học và không suy license,
  định dạng hoặc số mặt từ ảnh. Filters dựa metadata có sẵn; thiếu trường có thể bị loại.
- Không có score threshold; query ngoài miền vẫn có thể trả kết quả xếp hạng.
  Empty state do filters không có match không phải khả năng tự phát hiện query ngoài miền.
- Truncate text 77 tokens; crop/RGB/stored pixels làm mất một phần chi tiết ảnh.
  Demo ảnh trong index chỉ minh họa luồng, không chứng minh tìm được ảnh chưa thấy.
- W7 vector/reopen audit không chứng minh relevance hoặc ranking tuyệt đối trên
  mọi máy. Review mapping không tự cho phép benchmark binding/runtime activation.
- Demo HTTP W8 mới đã đạt trên `281f50b`, xem phần dưới và [trạng thái](../evidence/issue161-w8-status.md); browser UI và release được ghi nhận riêng.

## Smoke/demo mới của Chi trên develop tích hợp

Ngày 01/12/2026, source `281f50b56f556a1feb0e5340793878740644e493`, dirty=false
theo output Git người dùng. [Evidence](../evidence/issue161-demo-20261201.json)
phân biệt 390 regression (encoder fixture, PostgreSQL test thật, 0 failed/skipped)
với lượt model CLIP CPU offline thật qua HTTP. Không cộng 390 với 301 cũ thành suite mới.

| Ca demo HTTP | Kết quả | Backend wall ms | Client wall ms |
|---|---|---:|---:|
| Prompt tự viết `a blue chair with wooden legs for a reading corner` | 200, mock=false, 6/200 kết quả, nguồn clip_text_to_preview | 95.680 | 97.412 |
| Preview indexed đã ghi license/hash | 200, mock=false, 6/200 kết quả, nguồn clip_image_to_preview | 312.031 | 313.079 |
| Category sentinel vắng trong source | 200, results=[], total=0 | 55.220 | 55.776 |

Startup tới hai adapter ready: 12.509 s, gồm fixed warmup; không gọi startup là
latency request. Các số trên là ba quan sát tuần tự sau readiness, không phải
benchmark/p50/p95, không so trực tiếp với các máy/protocol ở bảng latency cũ.
Ảnh cùng input index chỉ kiểm luồng; empty do filter không chứng minh nhận biết
query ngoài miền. Không dùng ranking quan sát làm expected IDs hoặc tune model.

HTTP regression dùng helper hiện có: pagination/filters/detail/versions, invalid
input, thiếu collection 503, lỗi ghi event 500 rồi recovery 200. Có 15 committed
events trong schema test, trong đó ba ca demo được audit qua kết nối mới READ ONLY.
Fingerprint hai index copy và 207 file reference giữ nguyên. Không có browser UI,
full E2E, cold-first restart hoặc benchmark mới trong lượt này. Binding demo mới
đã version hóa và còn chờ reviewer của phần bàn giao; #150/#165 của Khuê theo dõi riêng.
