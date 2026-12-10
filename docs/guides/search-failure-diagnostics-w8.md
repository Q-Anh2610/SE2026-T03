# API diagnostics cho SEARCH_UNAVAILABLE — Issue #170

## Phạm vi và phối hợp

Quan sát main `393c54e` ở #170 có HTTP 503 tại `qdrant_count`; log cũ chưa ghi
nhóm exception nên chưa xác minh nguyên nhân. Bổ sung này do Quỳnh Anh phụ
trách API/core logging, không thay phần retrieval/Qdrant/encoder của Chi.
Không thay timeout 5 s, retry, ranking, API response, OpenAPI, DB schema hoặc
thời điểm tạo event. Đây là **bổ sung chẩn đoán**, không phải bằng chứng 503 đã
được sửa hoặc không còn chặn phát hành.

## Trường log mới

Khi API bắt lỗi retrieval hoặc adapter chưa sẵn sàng, `request.completed`
trong logger `app.request` có thêm trường chỉ ở log:

```json
{
  "search_failure": {
    "category": "timeout",
    "phase": "qdrant_count"
  }
}
```

Ví dụ trên minh họa schema từ lỗi được tiêm trong tests, **không gán nhóm
timeout cho request lỗi gốc của #170**. Dùng `request_id` có sẵn để ghép với
`X-Request-ID`; status/error_code/stage cùng timing fields vẫn giữ contract cũ.

| category (allowlist cố định) | Ý nghĩa |
|---|---|
| timeout | Có exception HTTPX timeout hoặc built-in TimeoutError trong chuỗi lỗi |
| transport | Có HTTPX TransportError khác timeout hoặc ConnectionError |
| response_validation | Có Pydantic ValidationError, JSONDecodeError hoặc HTTPX DecodingError |
| remote_http_error | Có HTTPX HTTPStatusError hoặc Qdrant UnexpectedResponse |
| service_not_ready | API chưa có adapter; không kết luận nguyên nhân bootstrap |
| unclassified | Không tìm được nhóm allowlist trong giới hạn duyệt |

Phase lấy từ failed spans đã có của Chi: chọn span bên trong đầu tiên thuộc
allowlist `retrieval_timing.PHASES`, bỏ hai span adapter lock; nếu không có span
thì `unknown`. Không suy timeout từ số milliseconds hoặc server HTTP 200.
Một nhóm lỗi không tự chứng minh nguyên nhân sâu hơn như tải RAM/CPU, mạng,
server, scheduler hay khả năng tái hiện.

## Cách giữ privacy và context

- API/core đọc exception `__cause__`/`__context__`, kể cả context còn giữ sau
  `raise ... from None`. Với đúng Qdrant `ResponseHandlingException`, đọc thêm
  `.source`; không yêu cầu Chi đổi adapter hoặc exception mapping hiện có.
- Duyệt tối đa 16 exception objects, chặn cycle; không gọi `str`, `repr`,
  `errors()` hoặc serialize exception. Không đọc `.source` trên class tùy ý.
- Chỉ lưu hai chuỗi enum group/phase vào RequestTrace, không giữ exception
  object. Không ghi URL, exception text/class name động, credentials, query,
  ảnh, filename, response payload hoặc headers.
- Chỉ bật trong request POST `/api/v1/search/text` và `/api/v1/search/image`;
  không thêm vào response. Context được reset theo middleware hiện có.
- HTTP mapping giữ nguyên: `SearchUnavailable` trả 503/SEARCH_UNAVAILABLE;
  exception ngoài contract adapter vẫn trả 500/INTERNAL_ERROR. Việc phân loại
  timeout không biến một lỗi 500 ngoài contract thành 503.
- Validation request 400 không đi vào helper retrieval; lỗi metadata/DB sau
  retrieval vẫn theo diagnostics/timing hiện có, không tự gán qdrant_count.

## Bàn giao Chi và Khuê

1. Chi giữ quyền sửa `backend/app/search/`, embedding/Qdrant và điều tra raw
   transport/response. Bổ sung này không sửa `search/`, `embedding/`,
   `text_search_runtime.py` hoặc `image_search_runtime.py`; dùng các spans và
   chuỗi exception hiện có. Nếu thay đổi cách bọc lỗi, đối chiếu compatibility
   với tests của helper API trước khi tích hợp.
2. Sau tích hợp đúng SHA, Khuê kiểm stack riêng cùng inputs/bindings, giữ
   timeout/retries/assertions, theo [runbook E2E](e2e-search-w7.md). Khi có lỗi,
   lấy X-Request-ID, record request.completed và group/phase để đối chiếu raw
   backend/Qdrant, ghi số lần thử và điều kiện tải tài nguyên thực tế.
3. Không dùng tests tiêm lỗi thay xác nhận root cause hay lượt semantic E2E
   thật; không tăng timeout/retry, xóa lỗi cũ hoặc tự chấp thuận phát hành.
4. Nếu patch được tích hợp qua develop và release PR, công bố SHA main mới
   rồi kiểm lại phần bị ảnh hưởng tại #170. #170/#174 và tag/release tiếp tục
   giữ gate mở đến khi owner quyết định theo bằng chứng.

Kiểm chứng API/core hiện có tại [report #170](../evidence/issue170-api-diagnostics.md).
