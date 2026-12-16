# C4 #209 — adjudication, protocol lock và kiểm local 17/12/2026

## Trạng thái và phạm vi

Chi đã rà40/40 câu với hỗ trợ AI; không phải review độc lập hoặc hệ thống
chứng minh tự động đã xem đủ200 ảnh mỗi câu. Trong chat ngày17/12, Chi chốt
các ca liên quan và protocol scope/grid/criteria/ngân sách/kế hoạch; **chưa cấp
quyền chạy Git/preflight/model**. Nhánh cuối do Chi cung cấp là
`test/209-ood-validation-runner`; trợ lý không chạy Git để tự xác minh trạng thái.
Mọi thay đổi ở lượt này là local; chưa có source commit/PR/CI mới được kiểm.

## Nhãn và protocol

- 40 records: 16 ID,16 OOD,4 snapshot_missing,4 ambiguous. IDs/text/groups/labels
  và mọi trường review gốc giữ nguyên. Candidate vẫn200.
- Thêm đúng2 positives: dining set `objaverse_6eab2a2fc38c437f843076d8155a69b3`
  cho ID03 (9→10); Desk V2 `objaverse_38d678aadc264313835f8e0baad7a574`
  cho ID04 (12→13). Không xóa positive nào.
- Năm câu có adjudication riêng ghi xác nhận thật, quyết định cuối và tập
  positive trước thay đổi; không sửa reviewer/timestamp/coverage của lượt rà gốc.
  Năm cặp còn thiếu bằng chứng được tính0 theo policy Chi chọn, không khẳng định
  chắc chắn thuộc tính vắng mặt. Xem [quyết định nhãn](../guides/issue209-relevance-adjudication.md).
- Qrels raw-byte SHA-256:
  `4e7d5766fa14ed77cfccd2cbe6c2785e6ad64696f79c18b13fc10bb3ec3e43a8`.
- Protocol raw-byte SHA-256:
  `1591a07ee6d79be33654e921c324edcd03bda7da8092b495ea2cf2af3ff6af5b`.
  Xem [xác nhận khóa và external hash](issue209-protocol-lock-20261217.md).
  `status=locked`, `run_authorization=null`. Khóa protocol không cấp quyền chạy.
- Kiểm schema/counts/candidate IDs, positive uniqueness, original review
  preservation, exact additions và hash bindings đạt. Profiles/grid/criteria/
  budget/tie-break khớp bản đề xuất Chi đã chốt. Hai grids31/21 điểm giữ nguyên.

## Sửa gate trước runtime

`evaluation/ood_threshold.py` bổ sung validator tiêu chí dùng chung cho lock
gate và reporter. Gate từ chối tiêu chí thiếu/sai kiểu/ngoài miền và số ID/OOD
thấp hơn minimum đã đăng ký **trước budget/cache/backend runtime**. Trước sửa,
thiếu mẫu tối thiểu chỉ được phát hiện lúc reporter, có thể lãng phí lượt model.
Thêm13 fixture cases cho các trường hợp này; không đổi thuật toán retrieval,
metric/signal/grid hoặc tiêu chí đã chốt.

## Kiểm tra thực hiện

Chạy từ repo root bằng backend venv, `-B`, pytest cache tắt và basetemp riêng
trong workspace chat. Basetemp chứa synthetic stores/cache, không là index thật.

```bash
backend/.venv/Scripts/python.exe -B -m pytest -c evaluation/pytest.ini evaluation/tests -q -p no:cacheprovider
backend/.venv/Scripts/python.exe -B -m pytest -c backend/pytest.ini backend/tests/unit/test_issue209_runner.py backend/tests/unit/test_issue209_result_adapter.py -q -p no:cacheprovider
backend/.venv/Scripts/python.exe -B scripts/run_issue209_thresholds.py --help
backend/.venv/Scripts/python.exe -B scripts/evaluate_issue209_thresholds.py --help
```

| Kiểm | Kết quả thật |
|---|---|
| Evaluation regression | **140 passed in22.52s**; tăng13 cases so127 trong bàn giao. |
| Backend runner+adapter | **22 passed in40.33s**; synthetic/injected factories. |
| CLI help | Hai CLI đạt; không gọi action preflight/run/reporter thật. |
| Locked-input guard bằng bytes | Gọi trực tiếp check_lock với protocol locked, authorization null; từ chối đúng `protocol_not_locked_or_run_not_authorized`. Không nạp transformers/Qdrant. |
| Qrels/protocol/hashes | Raw bytes khớp bản user-facing; nhãn/counts/additions/provenance đạt. |
| Syntax và tài liệu | Python AST đạt; link local và LF của file mới/sửa đạt. `.gitattributes` giữ bytes cũ, thêm policy LF cho artifacts mới. |
| Bảo toàn inputs | Candidate/draft queries/draft protocol/W6 khớp hashes trước. Không đổi models/corpus/index/default/API/schema/dependencies. |
| Model/preflight/benchmark | **Không chạy**; chưa có runtime readiness/raw/report/decision. |

Đây là local fixture checks, không là CI/approval review/merge hoặc chất lượng
retrieval thực tế. Dữ liệu draft đã merge được giữ nguyên; bản rà/adjudicated/
locked mới được tách riêng. Không commit HTML nhúng preview, bản export gốc,
output checks riêng máy hoặc private storage/model cache.

## Phần còn lại

[Kế hoạch chạy](../guides/issue209-run-plan.md) đã chuẩn bị. Chi tự làm Git khi
yêu cầu tiếp tục, một lệnh mỗi lần; source SHA40 ký tự phải lấy từ output thật.
Chỉ tạo run_authorization/authorized protocol/hash agreement khi được giao riêng.
Sau đó mới preflight, một lượt collector đúng budget, reporter offline, report
trade-off/decision/bàn giao A4/D3. Không bật default hoặc ghi hoàn tất #209 ở đây.

Public API của GitHub chưa đọc lại được do DNS môi trường; không tuyên bố
đã xác minh trạng thái/checklist issue hoặc PR mới trên GitHub trong lượt này.
