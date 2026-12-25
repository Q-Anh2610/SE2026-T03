# Báo cáo demo thật snapshot 1.000 asset — Issue #251

## 1. Phạm vi

Trịnh Thị Thu Huyền (@TrinhHuyen05) thực hiện trên máy local với hỗ trợ
AI assistant. Các kết quả không thay review hoặc reproduction của người khác.

Một lệnh dựng PostgreSQL thật, native CLIP C5, API/UI thật và preview local
từ artifacts/cache được pin; chưa kết luận benchmark hoặc mở gate #205/#245.

## 2. Kết quả đã đối chiếu

| Phép kiểm | Kết quả |
|---|---|
| Fresh setup | demo_ready; 1.000 asset; sáu UI tests |
| DB | PostgreSQL 17.12; migration 0005; đủ 1.000 IDs/source pairs duy nhất |
| DB/reference | Không thiếu/thừa hoặc mismatch metadata/protected fields |
| Hai lượt ingestion | rerun_identical_except_updated_at=true; không tải asset qua mạng |
| API smoke | Catalog 1.000; text/image thật; detail và durable search events đạt |
| UI desktop/mobile | 6 passed; không skipped/flaky/unexpected failure |
| Gói index nguồn | Reverify đạt |
| Dừng fresh | demo_stopped; exit 0; hai child stopped; DB stopped, volume preserved |
| Resume | demo_ready; DB kiểm chỉ đọc; smoke và sáu UI tests đạt |
| Tests trước bổ sung capacity | 182 passed, exit 0 trên repo người thực hiện |
| Candidate capacity | 189 passed trên bản copy kiểm thử của AI assistant |
| Candidate đọc dung lượng thực tế | workspace_capacity_passed; không tạo output/bật services |
| Tests sau copy vào repo | 189 passed trong 6,12 giây; exit code 0 |
| Preflight sau copy vào repo | preflight_passed; workspace_capacity_passed; exit code 0 |

Candidate có thêm bảy cases. Lượt kiểm candidate đầu gặp temp Windows quá dài
và thiếu import path trong môi trường copy. Lượt kế dùng temp ngắn/PYTHONPATH
backend hiện có: 189 passed. Đây không phải CI hoặc full-stack candidate.

## 3. Evidence local

Tính từ D:\SE\SE2026-T03; các logs/receipts này ngoài Git:

- Fresh: work/issue251-setup-run-d91e4247a26b403fa3718858fdf15077/ready-summary.json.
- Dừng fresh: cùng thư mục, summary.json.
- Resume: work/issue251-setup-run-f510606f94e44b3998f4a276424bb619/ready-summary.json.
- Fresh UI: work/issue251-ui-e2e-00be731321b4490d8ee162ca9a78fbcb.
- Resume UI: work/issue251-ui-e2e-df4760b7940e4cf7981e9ad3c9c80fb5.
- Tests 182: work/issue251-pid-fix-tests-9d7ae571baa64221835b97a1fcd0500c.
- Config: work/issue251-auto-config-fix-db6aed66033c4b4fa5e5c0597aec0138.json.
- Tests 189 trên repo: work/issue251-final-tests-de0fd137f5b247229bd0ad728b0250ec.
- Preflight bổ sung: work/issue251-final-preflight-abd8144858e84e01a3e23b4c4a3caf1d.
  Trong thư mục này: preflight.json, preflight.stderr.log, exit-code.txt và config.json.

Preflight mới đã kiểm package 2.045 entries, Docker/Compose/Node/npm khả dụng,
các cổng 18871/18872/18873 còn trống và model offline probe text/ảnh đạt.
workspace_capacity_verified=true; required_bytes_estimate=1180068220;
free_bytes_at_check=103507513344.
Không tạo output, mở PostgreSQL/Qdrant hoặc bật services trong lượt preflight.
Dung lượng Docker VM chưa được phép kiểm này xác minh.

Source fingerprint của fresh/resume:

53d7218d1de0e1ff3826ef1eba8affbff9e779103347c3efd31189adcfeeef91

Run ID: 8399f25efa5a494e96780a40201a4813.
Ports PostgreSQL/backend/frontend: 18861/18862/18863.
Workspace: data/processed/issue251-demo-auto-5e7c45eaeb7049b99220a6ec3ccab13e.

Candidate evidence ngoài repo:

C:\Users\Admin\Documents\Codex\outputs\issue251\capacity-docs\results-retry.xml

C:\Users\Admin\Documents\Codex\outputs\issue251\capacity-docs\capacity-read-only-check.json

required_bytes_estimate=1180068220; free_bytes_at_check=103507570688.
Chỉ là dung lượng lúc kiểm trên filesystem output, không đo Docker VM/giữ chỗ.

## 4. Thay đổi và lỗi lịch sử

Đã có điều phối fresh/resume, guard ownership, ingestion #201, runtime copy
riêng, preview proxy, backend smoke và sáu tests UI thật. Dừng services liên kết
token/stop-file; giữ DB volume và evidence. Candidate thêm guard capacity.

Giữ lịch sử Docker chưa sẵn sàng, DB worker lỗi JSON do output Alembic,
và một lần readiness nhận sai PID launcher Windows. Không sửa failures cũ.
Fresh cuối đã chứng minh hai ingestion đồng nhất trừ updated_at và safe stop/resume.

[Contract](../../contracts/real-demo-setup-251.md) ·
[Guide](../../guides/real-demo-setup-251.md).

## 5. Giới hạn và công việc còn lại

Fresh/stop/resume thuộc fingerprint ở mục 3. Phần capacity bổ sung đã có
189 tests và preflight thực tế đạt sau khi copy vào repo, bằng chứng tại mục 3.
Chưa gán một full-stack READY mới cho mã nguồn bổ sung. Các lượt cũ được giữ
đúng phạm vi và fingerprint, không sửa owner/receipts để vượt guard resume.

Prerequisites/artifacts phải được chuẩn bị trước. Host check không thay kiểm
toàn bộ dependency lockfile hoặc tất cả versions; capacity không đo Docker VM/RAM.
Chưa kết luận chất lượng tiếng Việt/OOD, rate limit, tải đồng thời hoặc latency.

Chưa xác nhận reproduction của người khác, CI, approval hoặc merge.
Chuẩn bị PR/evidence nhỏ; không tự đóng #251 từ local READY.

## 6. Đề nghị review

- Vũ Nguyễn Quỳnh Anh (@Q-Anh2610): DB, ownership/cleanup.
- Lê Thị Linh Chi (@LLC536): model/index pins và C5.
- Đoàn Thị Minh Khuê (@doanminhkhue25): evidence, UI tests, phạm vi evaluation.
- Nguyễn Văn Duy (@nvndy27): UI/preview/proxy nếu cần.

## 7. Gói bằng chứng bàn giao

- File: issue251-evidence.zip.
- Kích thước: 93.193 bytes.
- SHA-256:
  37dd44ec46ed87dde0473bc1d3727253e10792a4c928a221e57a24ba78b36afe
- Thư mục local:
  work/issue251-handoff-8ecbec68505d415fb8dd42e0710e96a8/
- Summary trong ZIP:
  issue251-evidence/summary.json.

Đã kiểm bản copy, 30/30 checksum nội bộ, inventory và nội dung ZIP.
SHA-256 toàn ZIP khớp receipt; package exit code 0.

Gói tổng hợp bằng chứng fresh setup, dừng an toàn, resume,
DB/API/UI, 189 tests và preflight bổ sung.

Các lượt READY lịch sử giữ nguyên source fingerprint.
Phần bổ sung capacity được kiểm riêng bằng tests và preflight;
không gán kết quả full-stack cũ cho mã nguồn bổ sung.

Chưa xác nhận reproduction của thành viên khác, CI, approval hoặc merge.
Không mở evaluation gate hoặc kết luận quality/latency benchmark.

Bản báo cáo trong ZIP là bản trước khi bổ sung mục ghi nhận này.
Giữ nguyên ZIP và hash đã công bố; không cập nhật đè gói.
