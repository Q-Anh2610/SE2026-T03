# C4 #209 — xác nhận khóa protocol, chưa cấp quyền chạy

Ngày 17/12/2026 (Asia/Saigon), Lê Thị Linh Chi (@LLC536) đã xác nhận trong chat:
“Chốt protocol này; chưa cấp quyền chạy”. Xác nhận áp dụng cho 40 câu đã chốt,
candidate200/tiếng Anh/validation/filters rỗng, profiles/grids/criteria/tie-break,
ngân sách CPU và kế hoạch private-copy/output đã trình bày. Chưa chạy Git.

- Protocol locked: `evaluation/configs/issue209-ood-threshold.locked.json`.
- External protocol SHA-256: `1591a07ee6d79be33654e921c324edcd03bda7da8092b495ea2cf2af3ff6af5b`.
- Qrels: `data/benchmark/issue209-queries.reviewed.jsonl`.
- Qrels SHA-256: `4e7d5766fa14ed77cfccd2cbe6c2785e6ad64696f79c18b13fc10bb3ec3e43a8`.
- Candidate SHA-256: `9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd`.
- W6 SHA-256: `1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5`.

`protocol_approval` ghi người/ngày/phạm vi khóa thật. `run_authorization=null`.
Tên file “locked” chỉ là khóa protocol; không phải approval inference. Gate
check_lock/preflight/run vẫn phải từ chối vì chưa có run authorization.
Không điền approved_by/approved_at trong run_authorization từ xác nhận này.

Khi Chi giao lượt chạy cụ thể, tạo bản authorized riêng, giữ evaluation fields
đã khóa, ghi authorization thật cùng source SHA40 ký tự do Chi cung cấp,
output mới/cache/budget và external hash của bản authorized trong agreement mới.
Không sửa file locked này để thay thế lịch sử hoặc tự coi hash mới là approval.

Giới hạn nhãn: năm cặp thiếu bằng chứng được tính0 theo policy Chi chọn;
đọc [quyết định nhãn](../guides/issue209-relevance-adjudication.md).
Run plan ở [guide](../guides/issue209-run-plan.md). Chưa có kết quả model,
report trade-off hoặc quyết định dùng threshold; chưa hoàn tất C4.
