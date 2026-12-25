# Contract thiết lập demo thật bằng một lệnh — Issue #251

## 1. Mục tiêu và trạng thái

Trịnh Thị Thu Huyền (@TrinhHuyen05) triển khai và chạy demo local
home-interior-1000-v1 với sự hỗ trợ của AI assistant.

Đường chạy fresh, dừng an toàn và resume đã đạt trên máy tác giả:
PostgreSQL thật, CLIP C5 thật, 1.000 asset và tests giao diện desktop/mobile.
Bằng chứng giữ nguyên fingerprint mã nguồn của từng lượt.

Bổ sung kiểm dung lượng workspace đã được kiểm riêng bằng fixtures,
189 tests trên repo và preflight thực tế, đều exit code 0.
Chưa gán kết quả full-stack cũ cho mã nguồn đã bổ sung.
Reproduction của thành viên khác, CI, approval và merge chưa được xác nhận.

[Guide](../guides/real-demo-setup-251.md) ·
[Báo cáo](../reports/issue251/real-demo-setup.md).

## 2. Phạm vi và prerequisites

- Windows PowerShell, Python 3.13; Node >= 22.12 và npm.
- Docker Desktop Linux containers, Compose có up --wait; image postgres:17 sẵn local.
- Dependencies Python theo requirements và frontend/node_modules được cài trước.
- Chrome được cài để chạy Playwright channel chrome.
- Snapshot ZIP, gói index và model cache được cung cấp sẵn, đúng pins.
- Dùng index bàn giao #218, không encode lại 1.000 asset mặc định.
- Loopback và tài nguyên demo riêng, giữ profile dev/test hiện có.

Một lệnh điều phối sau khi có prerequisites/artifacts; không bao gồm cài tool,
tải weights hoặc thay đổi baseline DB/index.

## 3. Các lệnh đã triển khai

Từ root repo, config local đã điền:

~~~powershell
& .\backend\.venv\Scripts\python.exe scripts/setup_real_demo.py --config $configPath --preflight
& .\backend\.venv\Scripts\python.exe scripts/setup_real_demo.py --config $configPath
~~~

Sau khi dừng hoàn chỉnh, cùng config/mã nguồn/artifacts:

~~~powershell
& .\backend\.venv\Scripts\python.exe scripts/setup_real_demo.py --config $configPath --resume
~~~

Config mẫu: [real-demo-setup-251.example.json](../configs/real-demo-setup-251.example.json).
Output mới dưới data/processed, không chồng lấn inputs; ba cổng khác nhau, còn trống.

## 4. Reference pins

| Thành phần | Giá trị |
|---|---|
| Snapshot | home-interior-1000-v1; 1.000 asset |
| Snapshot ZIP SHA-256 | 909ca80fadfb6082ec09515f26fc267ee0cbc263fc72d940e77ff32b075d02ad |
| assets.json SHA-256 | 7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73 |
| Candidate IDs SHA-256 | 8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64 |
| CLIP manifest SHA-256 | 8f14d72383ca0d390664be93d5d2ef19c31cb74749ec9b6b63636c96e30120cd |
| Index CHECKSUMS.sha256 SHA-256 | dc0a442a0f8656d30eed6c157a6f52b6cf5ebe104323fc2289fd2f125a17d0de |
| Model | openai/clip-vit-base-patch32 |
| Revision | 3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268 |
| Preprocessing | clip-slow-processor-rgb-l2-v1 |
| Vector | 512 dimensions; Cosine |
| Collection | issue218_home_interior_1000_clip_v1 |
| Index version | issue218-home-interior-1000-v1-clip-v1 |

## 5. Preflight

Kiểm config/path/output, pinned hashes và 2.045 entries của gói index;
Docker Linux/Compose/Node/npm khả dụng; ba cổng IPv4 loopback;
model cache offline đúng revision và probe vector text/ảnh tổng hợp.

Bản bổ sung ước lượng dung lượng filesystem chứa output:
hai lần tổng kích thước giải nén snapshot, một bản gói index,
một bản CLIP runtime storage và 1 GiB dự phòng build/logs.
Thiếu dung lượng hoặc không đọc được thì blocked, không nạp model.
Không extract, tạo output, mở DB/Qdrant hoặc bật services trong preflight.

Dung lượng là phép đọc tại thời điểm kiểm, không giữ chỗ hoặc đo Docker VM.
Dung lượng Docker Desktop virtual disk/volume được chuẩn bị riêng.
Host check kiểm tool khả dụng, không thay xác minh toàn bộ dependency lockfile
hoặc tất cả phiên bản hỗ trợ. Preflight passed chưa có nghĩa demo_ready.

## 6. Chuẩn bị và nạp dữ liệu

Tái sử dụng validator/extractor #201: 1.041 checksum files cấp gói snapshot,
1.000 metadata/IDs và 1.000 preview. Copy index vào workspace riêng,
reverify bản gốc/bản sao. CLIP runtime storage là một bản riêng ngoài root manifest.

PostgreSQL có project/container/volume và secret local theo run ID.
Kiểm Docker target, image ID, labels, mounts, port và ownership trước thao tác.
Migration revision 0005; ingestion offline hai lượt; so đủ 1.000 metadata,
IDs/source pairs, protected fields và tính nhất quán trừ updated_at.
Giữ các attempt lỗi/partial để điều tra; không ghi đè evidence.

## 7. Điều kiện READY

- Native C5 và DB có đủ 1.000 metadata khớp reference.
- API mock=false, đúng model/index/config/snapshot versions.
- Catalog đủ 1.000 IDs; text/image query thật; detail và durable search events đạt.
- Frontend API thật; 1.000 preview local theo mapping/checksum.
- Sáu tests UI desktop/mobile đạt, không skip/flaky/unexpected failure.
- Gói index nguồn và bản reference riêng được reverify.

READY có phạm vi demo local, không kết luận chất lượng tiếng Việt,
OOD, rate limit, tải đồng thời, latency hoặc gate benchmark #205/#245.

## 8. Dừng và resume

Giữ terminal controller mở; Ctrl+C yêu cầu dừng services của run.
Chỉ dừng PostgreSQL sau khi xác nhận backend/frontend kết thúc.
Giữ volume; không tự xóa tài nguyên hoặc đụng baseline.

Resume đòi hỏi run hoàn chỉnh, đúng ownership/config/source fingerprint,
receipts và artifacts. Kiểm DB READ ONLY, repeatable read; không lặp migration/
ingestion; sau đó chạy lại model checks, services, smoke và UI.

Windows venv có PID launcher khác server. Dùng token/receipt/stop-file liên kết
đúng run; không dùng PID launcher làm bằng chứng duy nhất. Cleanup chưa xác nhận
không được báo dừng an toàn.

## 9. Evidence và mã kết thúc

ready-summary.json lưu READY lịch sử; summary.json phản ánh trạng thái sau dừng/lỗi.
Exit 0 của tests/preflight không có nghĩa stack đang READY.
Controller dừng an toàn trả 0; blocked trả 2; lỗi trả 1.

Logs, XML, traces, screenshots, ZIP, weights, runtime PID/token và secrets
nằm ngoài Git. Chỉ đưa báo cáo/evidence nhỏ đã rà vào PR.
Không sửa hashes/receipts lịch sử để khớp lượt mới.

## 10. Phần còn lại

Tests/preflight bản bổ sung đã đạt sau khi copy vào repo; tiếp tục chuẩn bị PR và evidence nhỏ.
Cần reproduction của thành viên khác, CI và review thực tế trước khi kết luận bàn giao.

Vũ Nguyễn Quỳnh Anh (@Q-Anh2610) rà DB/ownership; Lê Thị Linh Chi (@LLC536) rà
index/runtime; Đoàn Thị Minh Khuê (@doanminhkhue25) rà evidence/evaluation;
Nguyễn Văn Duy (@nvndy27) rà tác động UI khi cần.

Chưa tự tick CI/approval/merge hoặc đóng #251.
