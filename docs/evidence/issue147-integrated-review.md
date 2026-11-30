# #147 — Review và tích hợp warm-up/lifecycle với diagnostics

> Báo cáo lịch sử của lần ghép #160 vào diagnostics tại `0210600`.
> Lần tiếp nhận timing chi tiết của Chi được ghi riêng tại
> [issue147-chi-integration.md](issue147-chi-integration.md); không thay kết quả cũ.

Ngày: 29/11/2026. Nhánh local `fix/147-api-cold-start`.

## Source và phạm vi

- Diagnostics [PR #159](https://github.com/Q-Anh2610/SE2026-T03/pull/159):
  `d3884e47eb6abbc75184e47f976de4c550c417fa`.
- Bản sửa của Khuê [PR #160](https://github.com/Q-Anh2610/SE2026-T03/pull/160):
  `20f16f01007fa90fd93543ca59bd4175505fde16`.
- Nhận bằng cherry-pick --no-commit, không conflict; chưa commit/push hoặc
  formal Approve trên GitHub. Không gán SHA tương lai cho phép đo local.
- Ba file runtime main.py, text_search_runtime.py, image_search_runtime.py
  giữ nguyên nội dung từ `20f16f0`; diagnostics #159 tiếp tục ở API/core/DB/services.

## Review backend/lifecycle

Qua đọc code và các regression tests, chưa thấy blocker trong phạm vi này:

| Điểm rà | Kết quả |
|---|---|
| Thứ tự | Lifespan await bootstrap text/image, warm-up xong trước khi nhận HTTP |
| Engine | Có service sẵn sàng mới tạo engine/dialect/driver; constructor không connect/query/seed/migrate |
| Injection | Giữ engine inject sẵn, không dựng thêm engine trong request nếu startup đã có |
| Đường lỗi | Engine build lỗi chỉ log loại exception; giữ liveness và request retry/error path hiện có |
| Cleanup | Client đóng khi warm-up lỗi; ảnh đóng trong finally; service/engine dispose khi shutdown |
| Contract | Không đổi response/OpenAPI, schema, model/preprocessing/index hoặc dependencies |
| Diagnostics | Context chỉ tồn tại trong request; không tạo trace/event giả cho warm-up |

Health vẫn là liveness, không cam kết PostgreSQL reachable hoặc encoder/model
sẵn sàng chỉ bằng HTTP 200. Engine startup chưa mở connection nên request đầu
vẫn có thể chịu connect/pre-ping. `db_engine` span không bao gồm thời gian đã
chuyển sang lifespan. Startup dài hơn là tradeoff được README ghi rõ.

Chi đã [review code embedding/search tại `20f16f0`](https://github.com/Q-Anh2610/SE2026-T03/pull/160#issuecomment-7255589449),
chưa yêu cầu sửa encoder; comment nêu rõ chưa tự chạy unit/model/cold E2E và chưa
thay formal Approve. Ghi chú CRLF/LF của source hashes lịch sử cần Khuê bổ sung;
không sửa hash/timing lịch sử để khớp checkout khác.

## Điều chỉnh khi ghép

- Cập nhật guide/README mô tả warm-up và engine startup đã tích hợp; báo cáo 167
  tests trước ghép được giữ là lịch sử.
- Tests parser cũ yêu cầu engine None cả ở service mode. Thay bằng kiểm engine
  dựng ở startup đúng một lần, body lỗi 400 không connect hoặc dùng Session.
- Test lỗi engine diagnostics mô phỏng lỗi ở cả factory startup và request,
  tránh phụ thuộc có/không có cấu hình DB trong môi trường chạy tests.
- Thêm hai ca PostgreSQL thật (text/image) cho engine tạo qua factory startup,
  không inject engine: chưa connect khi startup/health; request mở connection,
  ghi event đúng một lần và tạo đầy đủ phase logs; pool không giữ connection.

## Kiểm chứng local

Chạy từ backend với TEST_DATABASE_URL trỏ PostgreSQL test_* riêng:

```powershell
python -m pytest tests/unit tests/integration/test_api_commit_recovery.py tests/integration/test_text_search_stack.py tests/integration/test_image_search_stack.py tests/integration/test_feedback_stack.py tests/integration/test_search_events.py tests/integration/test_text_search_bootstrap.py -q --tb=short --junitxml=../data/processed/issue147/pytest-integrated.xml
```

Launcher tạm ngoài Git tạo PostgreSQL 17 bằng container UUID/cổng localhost
ngẫu nhiên, DB test_* và schema UUID, rồi dọn chính container đó. Môi trường
pytest chỉ nhận TEST_DATABASE_URL; không truyền POSTGRES_* dùng để dựng container.
Không thay .env, DB/index chung hoặc các project Docker môn học khác.

Lượt rộng đầu đã dừng vì launcher còn truyền POSTGRES_* làm thay đổi giả định
DB của unit tests; đã dọn container và chạy lại trên môi trường tách biệt.
Không coi output dở dang là kết quả unit hoàn tất. Hai điều chỉnh tests nêu trên
được giữ để tests kiểm đúng contract startup dù máy có cấu hình DB hay không.

Nhóm kiểm tra tiếp theo trên code đã điều chỉnh: **34 passed**, 0 skip/lỗi;
gồm parser, warm-up, DB bootstrap, diagnostics và 5 ca PostgreSQL commit/startup.
JUnit 19,222 giây, timestamp `2026-11-29T19:24:41.735390+07:00`;
report ignored `data/processed/issue147/pytest-integrated-followup.xml`, SHA-256
`34d23ac5895738a20d63e8d314d3d9d0a29d9c0a6237717374734037ab88e032`.
Lượt follow-up này trước khi tách POSTGRES_*; tests đã mock lỗi startup/request
và ca PG truyền URL test schema rõ ràng. Không gán kết quả cho model thật.

Lượt rộng trên nhánh local: **1.321 passed / 8 failed / 0 skipped**, tổng 1.329
tests, console 346,36 giây. Cả 8 lỗi thuộc hai file test_issue114_frozen_config.py
và test_issue91_query_artifact.py, báo raw hash/byte count của queries.csv;
không phải lỗi nhóm API/DB/warm-up. Không ghi lượt này là toàn suite đạt.

Đã xác minh queries.csv local có 74 CRLF (7.925 bytes), còn blob Git có LF
(7.851 bytes); thay CRLF bằng LF cho bytes so sánh khớp chính xác. Không sửa file
dataset, sidecar hash hoặc frozen config trong repo đang làm việc.

Tạo worktree detached tạm từ `d3884e4` với core.autocrlf=false, overlay đủ 14
file tích hợp, giữ queries.csv đúng bytes Git; chạy lại **toàn bộ hai file test
bị ảnh hưởng: 77 passed / 0 failed / 0 skipped**, console 10,96 giây. Worktree
tạm được dọn sau kiểm chứng. Đây là xác nhận riêng hai nhóm trên checkout LF,
không gán thành một lượt full suite 1.329/1.329 trên checkout chính.

| Report ignored trong data/processed/issue147 | JUnit seconds | SHA-256 |
|---|---|---|
| pytest-integrated.xml | 346,151 | 8f054906b4a836bed5252b8a2a2dda308b2c575f4f1dc02efd633333b0d1b055 |
| pytest-integrated-lf-pins.xml | 10,891 | bf78a69a5fb14f8e490703b7e34c497b07f66b0ccf3307d2b661062fd0886b8b |

Lượt rộng timestamp `2026-11-29T19:28:43.371529+07:00`; lượt LF
`2026-11-29T19:35:08.530495+07:00`. Không cộng số tests giữa các lượt vì có trùng.
Các containers PostgreSQL test đã dọn (cleanup exit 0). Python syntax/JSON,
liên kết tài liệu local và git diff --check đạt. CI chưa được xác nhận cho source
tích hợp chưa push này.

## Bàn giao còn chờ

1. Người dùng commit/push thay đổi và gửi SHA từ git rev-parse HEAD cho Khuê.
2. Khuê chạy full #149 và text-first/image-first sau restart trên đúng SHA mới,
   giữ 200 assets, snapshot/index pin, timeout 15 giây và retries=0; lưu phase
   logs/X-Request-ID, timings và audit PostgreSQL READ ONLY/Qdrant.
3. Duy kiểm UI sau restart theo source tích hợp; review/CI/merge được cập nhật
   riêng theo thực tế. Không dùng số đo cũ của #160 thay cold E2E của SHA mới.

Chưa chạy cold E2E/model thật trong lần tích hợp local này. Không tuyên bố latency
hay SLA mới; giữ #147/#149 mở đến khi đủ bằng chứng và review. Việc tích hợp patch
không tự merge/đóng #160; nhóm cần thống nhất một đường đưa source vào develop.
