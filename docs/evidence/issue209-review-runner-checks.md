# C4 #209 - công cụ rà nhãn và runner, kiểm local 16/12/2026

## Source và trạng thái

Theo output Git do Chi cung cấp: develop đã fast-forward tới merge #210
`92e63068da19d3382ea4281ba16272792626d109`, sau đó tạo nhánh mới
`test/209-ood-validation-runner`. Working tree trước khi tạo nhánh sạch.
Trợ lý không chạy Git hoặc helper gọi Git trong lượt này.

Các thay đổi của lượt này là local/chưa commit tại lúc kiểm. PR #210 đã merge
phần chuẩn bị trước; review/CI/merge của các thay đổi mới vẫn là bước riêng.
Không dùng approval #210 để xác nhận nhãn hoặc cấp quyền chạy model.

## Thay đổi và phạm vi

- `evaluation/ood_review.py`, `evaluation/ood_review.html` và
  `scripts/prepare_issue209_review.py`: xuất trang rà offline từ đúng bytes
  metadata/ready/previews đã pin. Trang nhúng ảnh gốc, không network/model;
  nhãn AI gợi ý được ẩn, reviewer/timestamp chỉ ghi khi người dùng xác nhận.
  Hỗ trợ chọn positives, group, lý do, xác nhận coverage, lưu/khôi phục/xuất
  tiến độ. Checkbox là lời xác nhận của người rà, không chứng minh tự động
  việc đã xem từng asset.
- `evaluation/ood_run.py`, `scripts/run_issue209_thresholds.py`: gate locked
  protocol/external hash/nhãn/ngân sách; preflight byte/cache/packages; đếm
  attempts/encodes; dùng service CLIP/C3 hiện có, private cold copies và OS
  locks; ghi partial evidence và audits trước/sau. Chỉ xuất raw cuối sau audit.
- Hai file fixture tests, guide mới, dẫn hướng README và khai báo LF.

Không sửa W6 artifact, draft protocol/queries đã merge, retrieval service,
raw reports, API/UI/default, schema, dependencies hoặc indexes tham chiếu.
Không tải model/dataset, rebuild hoặc khởi tạo Qdrant trên reference thật.

## Lệnh kiểm cuối

Chạy từ repo root bằng backend venv, `-B`, pytest cache tắt. Các lượt tests
dùng `--basetemp` riêng trong `work/` của workspace chat; phần lệnh kiểm chính:

```bash
backend/.venv/Scripts/python.exe -B -m pytest -c evaluation/pytest.ini evaluation/tests -q -p no:cacheprovider
backend/.venv/Scripts/python.exe -B -m pytest -c backend/pytest.ini backend/tests/unit/test_issue209_runner.py backend/tests/unit/test_issue209_result_adapter.py -q -p no:cacheprovider
backend/.venv/Scripts/python.exe -B scripts/prepare_issue209_review.py --repo "C:/Users/lelin/SE2026-T03" --output "C:/Users/lelin/Documents/Codex/2026-12-16/https-github-com-q-anh2610-se2026/outputs/issue209-review.html"
backend/.venv/Scripts/python.exe -B scripts/run_issue209_thresholds.py --help
```

| Kiểm tra | Kết quả thật |
|---|---|
| Evaluation regression sau sửa menu ID | **127 passed in 15.09s**; gồm 11 tests mới và 116 tests trước. Không cộng lại các nhóm giao nhau. |
| Backend C4 runner + adapter | **22 passed in 15.50s**; 11 tests runner mới + 11 adapter đã có. |
| Human review exporter trên inputs local thật | Ghi HTML đủ **40 queries, 200 assets**; không sửa query labels. HTML/preview là output local ngoài Git. |
| Syntax/import | AST Python mới đạt; JavaScript inline parse bằng Node `vm.Script` đạt; CLI help đạt. |
| Local links/LF | Links tương đối trong guide tồn tại; source/template mới dùng LF. |
| Frozen W6 | SHA-256 vẫn `1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5`. |
| Draft queries/protocol trước | Query hash vẫn khớp protocol draft; riêng draft giữ label/reviewer chưa xác nhận. Bản rà mới được ghi riêng bên dưới. |
| Model/benchmark | **Không chạy**. Tests dùng synthetic values/caches/storage placeholders và injected factories. |

Fixture runner kiểm calls/encodes 1 lần mỗi query/profile, không retry/warm-up;
dependency_error và invalid_input; config/score_type mismatch dừng; attempted
call vẫn được ghi khi kết quả sai; giới hạn output; từ chối active OS lock và
hot SQLite; reference hashes trước/sau; không xuất raw cuối nếu reference đổi;
wiring constructors CLIP/E5 với local_files_only và clients chỉ vào private
copies. Các fixtures storage được tạo riêng trong basetemp, không phải các
indexes tham chiếu của nhóm.

## Giới hạn kiểm UI và bằng chứng còn thiếu

Công cụ trình duyệt từ chối mở URL `file://` theo policy. Không dùng route
khác để vượt giới hạn này. Chưa kiểm visual render hoặc click flow trên trình
duyệt thật; chỉ có fixture/exporter và JS syntax checks. Người dùng mở HTML
local để kiểm hiển thị và thực hiện review; không coi exporter/hash/decode
hoặc kiểm AI là xác nhận con người đã rà ngữ nghĩa.

Trong lúc rà, Chi gửi screenshot menu thiếu lựa chọn ID. Đã tìm ra thẻ mở
option ID bị viết nhầm thành thẻ đóng trong template; đã sửa template và cả
hai HTML outputs hiện có, giữ nguyên packet dữ liệu/hash. Bổ sung test parse
HTML bắt buộc đủ 5 options: pending/ID/OOD/snapshot_missing/ambiguous. Toàn
evaluation suite sau sửa đạt 127 tests như bảng. Screenshot trước sửa là
bằng chứng lỗi UI. Sau sửa, Chi đã dùng lựa chọn ID và ghi nhận đến 40/40;
không còn yêu cầu xác nhận reload cũ. Đây là bằng chứng thao tác do người dùng
cung cấp, không phải trợ lý đã trực tiếp kiểm render trình duyệt.

Đã có nhãn adjudicated và protocol locked ngày17/12; chưa preflight vì chưa có
run authorization. Xem [xác nhận khóa](issue209-protocol-lock-20261217.md).
Chưa chứng minh model cache/inference readiness hiện tại. Chưa có CI/review
cho nhánh mới, model raw results, report hoặc quyết định threshold thực tế.

## Tiếp tục

1. Đã có bản rà 40/40: hash `6422886edb16e91108ceff15f69acdf1565b32b5078862571aef88b87ff098cf`,
   16 ID/16 OOD/4 snapshot_missing/4 ambiguous. Chi rà với hỗ trợ AI;
   kiểm cấu trúc đạt không chứng minh review độc lập. Ngày 17/12 đã chốt
   ca bổ sung; xem [quyết định nhãn](../guides/issue209-relevance-adjudication.md).
   Không yêu cầu rà lại từ đầu.
2. Chi đã chốt counts/grid/criteria/budget/resources/private-copy/output plan
   và khóa protocol. Giữ run_authorization=null; chưa chạy preflight/model.
3. Khi được giao run riêng, lập authorized protocol/agreement/source SHA thật
   theo [kế hoạch](../guides/issue209-run-plan.md), không mở rộng calls khi lỗi.
4. Git diff/commit/PR do Chi thực hiện; giữ issue #209 mở đến khi đủ report,
   decision và bàn giao theo acceptance criteria thật. Không bật A4/D3/UI.
