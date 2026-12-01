# #147 — Timing chi tiết retrieval để tích hợp diagnostics API

Phần embedding/search của Chi; Quỳnh Anh review/tích hợp API, Khuê tái lập
E2E/audit. Đây là instrumentation, chưa phải bản sửa nguyên nhân cold-start.

Bản tích hợp local trên #159 nhận commit Chi `830189e` vào base `0210600`:
[review và kiểm chứng API/DB sau ghép](../evidence/issue147-chi-integration.md).
Số đo trên nhánh riêng của Chi không thay phép đo cold E2E trên SHA mới sau push.

## Bật và đọc

Không cần biến môi trường hoặc dependency mới. Chạy backend bằng entrypoint sản
phẩm và cấu hình search service hiện có. Với POST `/api/v1/search/text` hoặc
`/api/v1/search/image` đi qua implementation được đo, logger `app.request` thêm:

- `retrieval_phases_ms`: tổng wall milliseconds cho mỗi phase, làm tròn 0,001 ms.
- `retrieval_phase_calls`: số lần phase thực sự chạy trong request.
- `retrieval_failed_phases`: các phase thoát bằng exception/cancellation; không
  chứa exception text, không tự kết luận nguyên nhân lỗi HTTP.

Các trường nằm trong cùng JSON `event=request.completed`, cùng `request_id`
với `X-Request-ID` của response. Không sửa HTTP body/header/status hoặc OpenAPI.
Logger request hiện có được cấu hình INFO; thu stdout/stderr của backend theo
project Compose thực tế. Lọc JSON theo `event` và `request_id`, đối chiếu thêm
`search_phases_ms`/`search_failed_phases` của diagnostics API #159 khi tích hợp.
Nếu UI abort trước response headers, lấy request ID từ backend và đối chiếu
thời điểm/nginx như lượt lỗi gốc; không khẳng định browser đã nhận header đó.

Ví dụ minh họa cấu trúc, **không phải phép đo**:

```json
{"event":"request.completed","request_id":"00000000-0000-4000-8000-000000000147","retrieval_phases_ms":{"adapter_lock_wait":0.01,"adapter_locked":10.0,"encoder_total":7.0,"text_preprocess":2.0,"text_forward":4.0,"text_postprocess":0.8,"qdrant_query":1.0},"retrieval_phase_calls":{"adapter_lock_wait":1,"adapter_locked":1,"encoder_total":1,"text_preprocess":1,"text_forward":1,"text_postprocess":1,"qdrant_query":1},"retrieval_failed_phases":[]}
```

Không có các trường này khi chưa đi qua phase nào: mock, health, lỗi validation
trước adapter, batch CLI và startup warmup không có HTTP context. Timing của
startup cần thu riêng từ lifecycle/container logs; không cộng vào request.

## Ranh giới đo

| Phase | Ranh giới |
|---|---|
| `adapter_lock_wait` | Thời gian gọi acquire của RLock hiện có trên adapter text hoặc image; hai adapter có lock riêng. |
| `adapter_locked` | Từ sau acquire đến ngay trước release: kiểm closed, gọi service, map lỗi; không gồm wait/release. |
| `image_decode` | decode/verify ảnh ở search service, chuyển RGB; độc lập phase image_validation tại API; không gồm multipart parser. |
| `collection_validate` | store.validate_collection: Qdrant get_collection + kiểm named vector/dimension/distance. |
| `encoder_total` | Gọi encode_query hiện có; gồm các phase encoder con và overhead; ảnh đã decode trước đó. |
| `text_preprocess` | Processor/tokenizer CLIP và chuyển inputs sang device; query trim/length validation ở trước span. |
| `text_forward` | get_text_features và chuyển features sang float. |
| `text_postprocess` | Kiểm shape/finite/norm, L2 normalize, CPU/list conversion. |
| `image_rgb_conversion` | RGB copies của batch trước processor; có thể lặp theo batch. |
| `image_preprocess` | Processor ảnh và chuyển inputs sang device. |
| `image_forward` | get_image_features và chuyển features sang float. |
| `image_postprocess` | Kiểm shape/finite/norm, L2 normalize, CPU/list conversion; đóng RGB copies ở finally ngoài span. |
| `query_vector_validate` | Kiểm vector query: list, dimension, finite và L2 norm. |
| `qdrant_count` | client.count theo filter, exact=True; không phải vector query. |
| `qdrant_query` | client.query_points hiện có, gồm transport/server/client parsing; không tách server CPU khỏi mạng. Không chạy nếu count=0. |
| `payload_validate` | Đối chiếu số points, payload/index versions, score/asset IDs và gom best hit theo asset. |
| `rank_and_build` | Sort score/asset ID, cutoff và dựng candidate DTO; không phải HTTP response/DB metadata. |

Span cha/con: API `retrieval` chứa lock wait + adapter_locked và overhead dependency.
`adapter_locked` chứa decode/collection/encoder/Qdrant/audit/ranking; `encoder_total`
chứa các encoder spans. **Không cộng tất cả phase thành tổng latency.** Các gaps
gồm scheduling, validation, cleanup và overhead không được đặt span. Các phase
lặp được cộng dồn kèm call count; không coi tổng/calls là từng mẫu percentile.
CPU wall time, không phải profiler GPU, không thêm CUDA synchronization.

## Bảo toàn hành vi và tích hợp #159

- Không đổi processor/model/revision, vector math, filters, exact query/cutoff,
  thứ tự/tie-break/dedup, index, timeout/retry hoặc số lần gọi Qdrant.
- Không sửa main/lifespan, warmup hay DB engine. Thay đổi adapter chỉ thay context
  lock bằng acquire/try/finally/release tương đương và bổ sung spans.
- ContextVar giữ đối tượng riêng mỗi request, truyền cùng reference vào AnyIO
  workers; reset khi hoàn tất/lỗi/cancellation. Không có accumulator chung host.
- Logger chỉ thêm ba trường cố định, không log query/ảnh/filename/vector/payload,
  URL/SQL/credentials hoặc exception text.
- `retrieval_failed_phases` đánh dấu boundary thoát bằng lỗi, có thể lồng nhau;
  không thay search_failed_phases hoặc outcome của API. Lỗi đã được xử lý trong
  phase có thể không xuất hiện ở danh sách failed của phase đó.
- Khi ghép request_logging.py với #159, giữ cả search_phases_ms và ba trường
  retrieval; giữ reset cả request_trace lẫn retrieval context trong finally.
- Không lấy CI/local tests trên nhánh develop này thay kiểm chứng SHA tích hợp.

## Kiểm chứng và bàn giao

Tests mới dùng encoder fixture và Qdrant trong bộ nhớ: bảo toàn results/vectors,
error mapping, lock release, boundaries/call counts, nested spans, cancellation,
privacy, thread context, request ID và cách ly concurrent requests.

Sau review/tích hợp, Quỳnh Anh chạy regression API/DB rồi gửi SHA mới. Khuê chạy
full #149, text-first/image-first sau restart riêng và persistence audit; giữ
snapshot/index 200, timeout 15 giây và retries=0, ghi startup→first-search gap.
Giữ lỗi cũ tại request `930a6852-49e2-4cec-b82c-a7ea219b418c`; chưa kết luận root
cause, chưa ghi nhận cold-start hoặc #147/#149 hoàn tất.
