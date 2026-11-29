# #147 — Phần API/DB trong chẩn đoán request đầu

Phối hợp theo [comment bàn giao của Khuê](https://github.com/Q-Anh2610/SE2026-T03/issues/147#issuecomment-7254560432).
Quỳnh Anh phụ trách lifespan/readiness và API/DB; Khuê đang đo cold/warm,
encoder/Qdrant/CPU/memory trên checkout `fix/147-image-cold-start`.
Đã ghép diagnostics #159 với bản sửa warm-up/lifecycle tại PR #160, commit
`20f16f01007fa90fd93543ca59bd4175505fde16`. Không dùng lượt cache nóng đạt để đóng lỗi cold.

Bổ sung timing retrieval của Chi từ `830189ec16559332dd9f2148eb6af7bf97a42e3d`
đã được ghép local trên source #159 `0210600`. Cùng log request có thêm
`retrieval_phases_ms`, `retrieval_phase_calls`, `retrieval_failed_phases`;
xem [ranh giới từng phase](retrieval-phase-timing-147.md) và
[bằng chứng tích hợp](../evidence/issue147-chi-integration.md).

## Phạm vi thay đổi của nhánh API

Phần diagnostics bổ sung timing tại biên API/DB vào log request #137.
Bản tích hợp nhận main/lifespan và bootstrap text/image từ Khuê: inference cố định
chuyển sang startup, engine/driver dựng khi có search service sẵn sàng.
Không sửa encoder/preprocessing/retrieval, Docker, UI timeout 15 giây,
retry/assertions hoặc harness #149. Không tải weights/data, tạo search event giả
hoặc đổi model/index/frozen config. HTTP body, headers, status và OpenAPI không đổi.

Các trường mới chỉ có trong JSON `event=request.completed` khi luồng service
đã đi qua ít nhất một phase:

- `search_phases_ms`: object phase → tổng wall milliseconds của phase trong
  request, làm tròn 0,001 ms. Tên phase là allowlist hằng, không nhận từ input.
- `search_failed_phases`: tên phase thoát bằng exception/cancellation; không
  có exception text/SQL/query/ảnh, không tự kết luận lỗi bắt nguồn ở đâu.
- Dùng X-Request-ID như cũ để nối log tổng, log lỗi và quan sát UI/nginx.
  Không thêm phase vào response body hoặc trả timing nội bộ cho người dùng.

| Phase | Ranh giới chính xác |
|---|---|
| image_validation | Đọc file và verify/decode JPEG/PNG sau parse filters; gồm chờ worker Pillow, không gồm multipart parser trước dependency |
| retrieval | Dependency retrieval từ kiểm adapter đến validate candidate DTO; gồm lock/wait, encoder, Qdrant/audits theo adapter hiện có |
| db_engine | Chờ lock và lấy/tạo SQLAlchemy Engine; **không phải** thời gian kết nối PostgreSQL |
| metadata | Đọc ORM assets, đối chiếu IDs/filters; truy vấn đầu có thể gồm checkout/connect/pre-ping và deserialize ORM |
| response_build | Mapping/validation và thử serialize response trước persistence; không phải toàn bộ network serialization |
| event_commit | add/flush ngầm/commit search event; không gồm rollback sau lỗi hoặc session close |

Đây là spans tại API boundary; các spans retrieval chi tiết của Chi nằm bên
trong `retrieval`, không cộng hai bộ với nhau như latency toàn phần. Parser, validation DTO, chờ
thread scheduling, chuẩn bị event, rollback/cleanup và gửi response có thể ở
ngoài spans. `duration_ms` tổng của logger #137 còn gồm cleanup/background theo
contract cũ, khác timing UI và không đo bootstrap/startup.

Ví dụ **minh họa cấu trúc**, không phải kết quả đo:

```json
{"event":"request.completed","request_id":"00000000-0000-4000-8000-000000000147","status":500,"duration_ms":21.0,"search_phases_ms":{"retrieval":10.0,"db_engine":0.1,"metadata":3.0,"response_build":1.0,"event_commit":4.0},"search_failed_phases":["event_commit"]}
```

Route khác và mock không tự có các trường này. Context reset theo request;
dependency sync ở AnyIO worker dùng cùng trace reference. Helper không tạo log
ngoài request và không đo toàn tiến trình bằng biến global.

## Kết quả rà lifespan/readiness hiện có

- Lifespan await lần lượt build text và image service qua threadpool trước yield.
  Bootstrap không diễn ra lại theo mỗi HTTP request.
- Bootstrap kiểm manifest/hash/collection/count/encoder compatibility; lỗi giữ
  adapter=None và search trả 503, trong khi health vẫn liveness 200 theo contract.
- Bootstrap chạy forward text `warmup` và ảnh RGB 224×224 trước khi trả adapter;
  ảnh được đóng trong finally. Lỗi inference đi qua cleanup/bootstrap lỗi cũ.
- Text/image builders hiện mỗi bên gọi load_encoder riêng. Đây là quan sát code,
  không phải chứng minh hai instance gây timeout. Không đổi cơ chế chia sẻ model.
- DB Engine/driver được tạo tại startup khi có search service sẵn sàng. Engine
  inject sẵn được giữ; mock hoặc search bootstrap thất bại vẫn tạo lười.
  Constructor chưa mở connection; metadata query đầu vẫn có thể gồm connect.
  Metadata/commit sau retrieval; health không kiểm DB hoặc model. Lỗi khởi tạo
  engine không làm mất liveness và request còn đường xử lý lỗi DB hiện có.
- `db_engine` chỉ đo lấy engine/lock hoặc retry tạo engine trong request,
  không đo phần khởi tạo đã chuyển sang lifespan. Không so phase này trực tiếp
  với thời gian startup hoặc diễn giải thiếu span là startup miễn phí.
- Event vẫn phải commit trước 200, lỗi rollback và đóng session như #136/#138.
  Không bỏ persistence hoặc trả 200 sớm để giảm thời gian đo.

## Cách sử dụng cùng lượt đo Khuê

1. Dùng source đã tích hợp cả #159 và #160; review/lượt đo trước tích hợp chỉ áp
   dụng cho source lịch sử. Scripts/harness vẫn do Khuê phụ trách.
2. Dùng đúng commit/input/model/index/container/threads và timeout của repro,
   khởi động process mới. Không tự tăng timeout, retry hoặc đổi candidate window.
3. Ghi X-Request-ID của request text/image đầu và các lượt sau; tìm cùng ID trong
   log `request.completed`, so phase API với `duration_ms` tổng và số đo encoder
   của Khuê. Không đưa query text/ảnh/DB URL hoặc admin key vào report công khai.
4. Retrieval lớn: phối hợp Chi/Khuê xem lock wait/first inference/store audit;
   metadata lớn: kiểm connection/checkout/query; commit lớn: kiểm flush/commit.
   Chênh giữa tổng và spans cần kiểm scheduling/parser/cleanup, không tự quy cho DB.
5. Nếu UI hủy trước server xong, request có thể vẫn hoàn tất và lưu event;
   log response 200 không chứng minh browser đã nhận kết quả. Giữ dấu vết
   nginx 499/client aborted và thời điểm UTC/monotonic của từng lớp.
6. Chỉ sửa nguyên nhân khi có repro và regression phù hợp. Khuê chạy lại cold
   process + full #149 sau bản sửa được review; giữ #147/#149 mở trước bước đó.

Nhánh này chưa có bộ candidate 200/cache đầu vào giống repro của Khuê trên máy
local; tests dùng fixtures có nhãn rõ, không nhận bộ 354 cũ làm cùng benchmark.
Không lấy kết quả tests để khẳng định lỗi cold-start thật đã được sửa.

Bằng chứng: [issue147-api-db-diagnostics.md](../evidence/issue147-api-db-diagnostics.md).
Review và kiểm chứng sau ghép: [issue147-integrated-review.md](../evidence/issue147-integrated-review.md).
