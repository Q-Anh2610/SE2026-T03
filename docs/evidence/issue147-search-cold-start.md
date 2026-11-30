# Issue #147 — chẩn đoán cold-start text/ảnh W7

Ngày đo: 29/11/2026. Liên quan [#149](https://github.com/Q-Anh2610/SE2026-T03/issues/149),
[Draft PR #156](https://github.com/Q-Anh2610/SE2026-T03/pull/156).
Owner chẩn đoán/review backend: **Vũ Nguyễn Quỳnh Anh (@Q-Anh2610)**;
**Lê Thị Linh Chi (@LLC536)** phối hợp encoder/inference,
**Nguyễn Văn Duy (@nvndy27)** phối hợp UI/client,
**Đoàn Thị Minh Khuê (@doanminhkhue25)** tái lập Docker/E2E và công bố bản sửa.
Phân công phối hợp không phải xác nhận các owner đã tiếp nhận/approve.

## Trạng thái tích hợp

- Lỗi proxy riêng #157 đã được Duy kiểm chứng runtime và Approve; PR #158 đã
  merge vào `develop` tại `8af9670ec0ae17ebe1a9fc217476d1c1c396334f`.
- Nhánh `fix/147-image-cold-start` tạo trong checkout riêng từ commit trên.
  Mọi lượt sau sửa được đo trước commit công bố, trên working tree chưa commit;
  không gán SHA tương lai cho phép đo. Hash source trong summary ghi đúng bytes
  đã chạy. Trạng thái công bố, CI và review theo PR của nhánh này, tách biệt với
  kết quả kiểm chứng local bên dưới.
- #149/M6 chưa nghiệm thu; PR #156 tiếp tục Draft tới khi xử lý/tích hợp blocker.

## Dữ liệu và môi trường

- Windows; AMD Ryzen 7 5800HS, 8 cores/16 logical processors.
- Docker Linux engine, RAM quan sát 3.595 GiB; `OMP_NUM_THREADS=4`,
  `MKL_NUM_THREADS=4`; wrapper quan sát Torch intra-op 4, inter-op 16.
- Host unit tests dùng Python 3.13.15 và môi trường backend có sẵn.
- Backend image `issue148-clean-backend:latest`; source app mount chỉ đọc từ
  checkout riêng. Frontend production nginx, PostgreSQL và Qdrant thật.
- Dùng lại DB/collection test riêng của #149, 200 assets/previews có checksum;
  không rebuild/upsert index, thay model, config, schema hay dependencies.
- CLIP `openai/clip-vit-base-patch32`, revision
  `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`, cache offline; snapshot
  `home-interior-clear-200-v3`, source SHA-256
  `9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd`.
- Query image SHA-256
  `703ab241bbc1800eb70ee9a08898954be0090655383e3a9263b3da840ca37358`.
- Harness lấy từ commit `dd714aa739173740cd14eff780ae2582737356d5` của #149;
  chỉ sửa absolute imports và đường dẫn report. Giữ assertions, timeout UI
  15.000 ms, `retries=0`, không mock/intercept/skip/xfail. Hai viewport 1280/390px.

## Repro và các giả thuyết đã kiểm

1. Khởi động backend process mới trên source `8af9670`; đợi bootstrap/health.
2. Chạy suite qua UI/nginx, bắt đầu bằng text và sau đó ảnh pin.
3. Baseline: 14/16 đạt; cả request text đầu và ảnh đầu bị `net::ERR_ABORTED`.
   Backend vẫn ghi 200 sau 15.310,404 ms và 25.374,265 ms.
4. Wrapper tạm đo encoder/Qdrant/persistence: inference ảnh đầu 22.341,248 ms,
   toàn HTTP 23.106,687 ms; inference text đầu 10.716,414 ms. Wrapper chỉ phục vụ
   chẩn đoán, không nằm trong diff sản phẩm hoặc lượt E2E xác nhận cuối.
5. Thử warmup encoder trong bootstrap: suite một lượt đạt 16/16, nhưng khi
   restart và dùng ảnh làm request tìm kiếm đầu tiên vẫn thất bại (19.800,126 ms).
   Không dùng lượt 16/16 đó để kết luận đã sửa ổn định.
6. Đo bổ sung: warmup và request ảnh cùng native thread ID 28, chưa có bằng
   chứng cần thêm executor/pool riêng. Upload verify 155,103 ms; tạo DB
   engine/driver lần đầu 3.298,487 ms; inference sau warmup 1.241,851 ms trong
   lượt profile thứ ba. First HTTP 5.606,936 ms; lượt sau 865,443 ms.

Quan sát cho thấy nhiều khoản khởi tạo đầu còn ở đường request: inference CPU
đầu và DB dialect/driver. Profile có nhiều major page faults ở inference đầu
(2.519 ở lượt ảnh chưa warmup); chưa phân rã/chứng minh toàn bộ delay là CPU,
I/O hay một cơ chế cache của hệ điều hành. Không khẳng định tần suất trên máy khác.

## Bản sửa

- [Text runtime](../../backend/app/services/text_search_runtime.py) chạy một
  encode text cố định sau khi kiểm manifest/encoder, trước khi trả adapter.
- [Image runtime](../../backend/app/services/image_search_runtime.py) chạy một
  encode ảnh RGB 224×224, đóng ảnh trong `finally`, trước khi trả adapter.
  Hai bước không query/upsert index, không ghi search event/feedback. Lỗi warmup
  dùng đường bootstrap hiện có: đóng client, không công bố service, search 503.
- [Lifespan](../../backend/app/main.py) tạo DB engine/dialect/driver khi có
  search service dựng thành công, trước khi phục vụ HTTP. Chưa mở connection,
  không query/seed/migrate. Giữ engine được inject sẵn; mock và search chưa sẵn
  sàng giữ lazy engine. Lỗi driver/config chỉ log tên loại lỗi, giữ liveness và
  đường xử lý lỗi DB hiện có.
- [Regression warmup](../../backend/tests/unit/test_search_runtime_warmup.py)
  và [regression DB lifecycle](../../backend/tests/unit/test_search_database_bootstrap.py)
  kiểm thứ tự khởi tạo, cleanup, lỗi không công bố service, không ghi index,
  không kết nối DB ở constructor, mock/liveness và không log chi tiết riêng.
- [README backend](../../backend/README.md) nêu startup có thể lâu hơn. Không
  tăng timeout/retry hoặc đổi client để che request chậm.

## Kiểm chứng

| Lượt | Source | Kết quả | Giới hạn |
|---|---|---|---|
| baseline01 | `8af9670`, chưa sửa | 14 passed / 2 failed, 92,198 s | Text đầu và ảnh đầu bị hủy; audit 18 events + 6 receipts |
| profile01 | Base + wrapper đo | 0 passed / 2 failed | Chẩn đoán; không tính là E2E xác nhận |
| after01 | Chỉ warmup encoder | 16 passed / 0 failed, 148,070 s | Audit 22 events + 6 receipts; chưa đủ đóng lỗi |
| after02 | Chỉ warmup, process mới, ảnh-first | 0 passed / 1 failed | HTTP ảnh đầu 19.800,126 ms; giữ nguyên lỗi/trace |
| profile02 | Warmup + đo thread | 1 passed | Cùng thread; HTTP đầu 13.761,092 ms; không tính là xác nhận cuối |
| profile03 | Warmup + đo upload/engine | 1 passed | HTTP đầu 5.606,936 ms; engine init 3.298,487 ms |
| Unit trọng tâm | Warmup + DB engine lifecycle | **52 passed**, 8,68 s | Mock encoder/engine có nhãn unit; không thay test thật |
| Backend unit toàn bộ | Bản sửa hiện tại | **1.283 passed**, 455,51 s | Không bỏ/xfail tests |
| after03 — E2E cuối | Warmup + DB engine lifecycle, entrypoint sản phẩm | **16 passed / 0 failed**, 54,6 s | First text 2.562,329 ms; first image 2.339,273 ms; audit 22 events + 6 receipts |
| after04 — process mới, ảnh-first | Cùng bản sửa, entrypoint sản phẩm | **1 passed / 0 failed**, 11,9 s | First image 5.978,562 ms; trang tiếp 354,141 ms; giữ timeout/retry |

Audit dùng helper #149, kết nối PostgreSQL mới trong transaction READ ONLY và
đọc Qdrant; không suy ra persistence chỉ từ UI. Trong suite, 6 receipts gồm
**4 UI `relevance=true` + 2 direct API `relevance=false`**. Không coi là E2E nút
**Không phù hợp**. Tổng số hàng DB là cộng dồn các lượt; đối chiếu từng event/receipt.
Ca after04 chỉ tìm ảnh/phân trang, không có feedback: auditor full-suite từ chối
đúng guard yêu cầu receipts, nên không gán trạng thái `persistence_verified` cho
ca này. Kiểm định riêng dùng kết nối PostgreSQL mới READ ONLY để đối chiếu hai
image events, query/hash/versions/result IDs và asset tồn tại; không kiểm receipts.

Lệnh tương đương tại checkout owner (Python dùng venv backend có sẵn;
harness/runtime đầu vào giữ ngoài Git):

```powershell
# Từ checkout riêng data/runtime/issue147/checkout:
rtk proxy ../../../../backend/.venv/Scripts/python.exe -B -m pytest backend/tests/unit -q -p no:cacheprovider
# Các runner bên dưới chạy từ gốc repository owner chứa data/runtime/issue147:
rtk proxy powershell -NoProfile -File data/runtime/issue147/start-after.ps1
rtk proxy powershell -NoProfile -File data/runtime/issue147/run-after.ps1 -RunLabel after03
rtk proxy powershell -NoProfile -File data/runtime/issue147/run-image-first.ps1 -RunLabel after04
rtk proxy powershell -NoProfile -File data/runtime/issue147/run-audit.ps1 -RunLabel after03
rtk proxy powershell -NoProfile -File data/runtime/issue147/run-audit.ps1 -RunLabel after04 -EventsOnly
```

## Giới hạn và bàn giao

- Các lượt cold ở đây là backend process mới; không xóa global/host filesystem
  cache hay dùng shared index. Tải nền không được khóa; đây không phải benchmark
  chọn model hoặc cam kết latency trên mọi máy/ảnh.
- Lượt after03 có backend unit tests chạy song song trên host. Các timings là
  quan sát, không phải so sánh hiệu năng đã kiểm soát tải. Lượt after04 chạy sau
  khi unit tests hoàn tất. Backend dùng `python -m uvicorn app.main:app`, không
  dùng wrapper chẩn đoán trong hai lượt xác nhận cuối.
- Chuyển khởi tạo khỏi request làm startup lâu hơn; cần owner review lifecycle,
  cách xử lý bootstrap lỗi và kiểm chứng độc lập trên source được công bố.
- Giữ nguyên evidence thất bại, kết quả lịch sử và checksum. Raw reports,
  screenshots, traces, env, cache/models và dữ liệu runtime không đưa vào Git.
- Chờ Quỳnh Anh review backend; Chi review encoder/preprocessing; Duy kiểm UI
  text/ảnh sau restart. Chưa Approve/merge hay đánh dấu #147/#149/M6 hoàn thành.

Số liệu và hashes: [summary JSON](issue147/cold-start-verification.json).
Source working bytes ở summary được ghi khi đo trước commit công bố;
`working_tree_dirty=true` mô tả thời điểm đo. Raw artifacts và helper đo nằm ngoài
Git. Mẫu từng lượt giữ tách biệt để không che lần warmup-only thất bại.
