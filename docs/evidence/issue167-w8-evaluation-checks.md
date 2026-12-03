# Bằng chứng kiểm chứng local — #167

Ngày 03/12/2026, Đoàn Thị Minh Khuê (Codex hỗ trợ). Nhánh
`docs/167-evaluation-handoff`, base/HEAD
`f0b9962e9288bb6762d96522fbfba8d9cb183d29`, working tree dirty vì thay đổi #167.
Python 3.13.15 từ venv backend đã có, gọi executable tuyệt đối từ worktree
riêng. Bảng dùng đường dẫn venv tương đối tương đương để người nhận chạy từ
repo root; không yêu cầu bố trí đường dẫn cá nhân giống máy tác giả.

## Lệnh và kết quả đã quan sát

Mọi lệnh Python dưới chạy với `$env:PYTHONUTF8 = '1'`. Tiền tố chung:
`rtk proxy backend/.venv/Scripts/python.exe -B`.

| Lệnh sau tiền tố | Exit | Kết quả / giới hạn |
|---|---:|---|
| `-m evaluation --help` | 0 | Có benchmark/metrics/write-results; chưa gọi API |
| `-m evaluation metrics --input evaluation/examples/metrics-fixture.json --k 2` | 0 | Hai query tự tạo: Recall 0.75, Hit 1, binary nDCG 0.622038473168458; không chạy model |
| `scripts/verify_issue114_frozen_config.py --repo . --expected-sha256 1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5` | 0 | `frozen_config_verified`, k20, windows/cutoff200, models_loaded=false, benchmark_executed=false |
| Lệnh verifier trên thêm `--local-inputs` | 2 | `blocked`: thiếu `data/processed/issue89/clip-preflight-76d5d2c095b6/index-manifest.json`. Chưa kiểm weights/live Qdrant; nhận đúng handoff trước rerun |
| `-m pytest -c backend/pytest.ini evaluation/tests backend/tests/unit/test_issue114_frozen_config.py backend/tests/unit/test_rrf.py -q -p no:cacheprovider` | 0 | **141 passed in 17.64s**, fixtures; không là benchmark chất lượng model |
| `scripts/verify_issue167_evaluation_archives.py --repo . --output docs/evidence/issue167-w8-archive-audit.json` | 0 | [Audit JSON](issue167-w8-archive-audit.json): metric/raw/report/qrels 54 query W6 khớp, raw/report W7 khớp 178 calls/8 PIDs; 66 protected files giữ raw bytes |

Kiểm tra tài liệu bằng script PowerShell tạm ngoài repo: **111 liên kết nội bộ
tồn tại**, code fences/whitespace đạt trên sáu Markdown mới/sửa. SHA-256
auditor khớp evidence. `rtk proxy git diff --check` exit 0; diff protected
tracked artifacts bằng 0. VS Code Problems không báo lỗi ở auditor, fixture
và ba Markdown mới. Các kiểm tra này không render tài liệu hoặc chạy CI.

Lần gọi help đầu tiên không bật UTF-8 exit 1 (`UnicodeEncodeError`, stdout
CP1252 không ghi được tiếng Việt). Bật `PYTHONUTF8=1` đã chạy lại đạt; không sửa
CLI hoặc artifacts để xử lý cấu hình terminal. Lệnh Python qua sandbox ban đầu
bị chặn quyền truy cập interpreter nền; các kết quả ở bảng được chạy bằng
venv hiện có sau khi được phép thực thi ngoài sandbox.

Auditor dùng raw đã commit, không tải dữ liệu/model, không gọi retrieval/HTTP,
không mở storage gốc hay bản sao. [Source auditor](../../scripts/verify_issue167_evaluation_archives.py)
và SHA-256 của chính script được ghi trong JSON để truy vết. So sánh số học có
tolerance 1e-12; nearest-rank và mẫu số theo protocol từng lượt. Bảo toàn
storages đọc từ evidence lịch sử #150, chưa phải audit local mới. Frozen
checker `test_authorized=false` không kiểm approval GitHub.

## Bảo toàn và giới hạn

Không sửa config/model/index, query/qrels/split, corpus, raw complete/partial,
provenance hoặc code retrieval. Fixture mới dùng IDs tự tạo và ghi rõ mục đích;
auditor chỉ thêm công cụ đối chiếu archive offline. Không đổi API/schema/index/
dependencies. Local checkout chính và các inputs untracked của người dùng
được giữ nguyên; mọi thay đổi #167 nằm trong worktree riêng.

Chưa chạy model benchmark, service readiness/live storage audit, Docker, HTTP,
Playwright hoặc CI mới. Thiếu local inputs là blocker cho các bước phụ thuộc;
phần tổng hợp/số học không phụ thuộc model đã được kiểm. Giữ riêng giới hạn
source SHA của #128, dirty/source hashes của #150 và byte policy trong
[báo cáo](../evaluation/issue167-w8-evaluation-report.md).

## Review và bàn giao

- [x] Tổng hợp kết quả, nguồn và giới hạn; thêm runbook/demo dùng entrypoints thật.
- [x] Kiểm metric fixture, regression, tracked freeze và archive offline.
- [ ] Rerun có model: chưa thực hiện; chỉ cần khi có mục đích riêng và đủ handoff.
- [ ] Chi review metric/model/index; Quỳnh Anh review phạm vi #167.
- [x] Commit triển khai `e2392e38fccab128bc63ffcacf47334a688975f6`, đã push
  `docs/167-evaluation-handoff` và mở [PR #176](https://github.com/Q-Anh2610/SE2026-T03/pull/176)
  vào develop ngày 03/12/2026; giữ danh tính Git hiện có.
- [ ] CI trên HEAD mới nhất, approval và merge #167: theo dõi riêng trên PR.

Các kết quả local ở trên được đo trước commit triển khai; phần công bố này
không ghi ngược HEAD vào audit JSON hoặc nhận thành lượt benchmark mới.

Đã phản hồi theo phạm vi Khuê tại [PR #175](https://github.com/Q-Anh2610/SE2026-T03/pull/175#issuecomment-7369949970):
SRS/kiến trúc dùng đúng số #128/#150; sau công bố #167 cần thêm liên kết báo
cáo/runbook và cập nhật câu còn chờ. Comment đó không phải formal approval
hoặc xác nhận #167 đã nghiệm thu. Gates candidate/main #169/#170 còn riêng.
