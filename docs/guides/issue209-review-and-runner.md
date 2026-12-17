# C4 #209 - rà nhãn và bộ chạy có giới hạn

## Lượt đã thực hiện ngày17/12/2026

Chi đã giao preflight và một collector run;80/80 service observations thành công,
encodes CLIP80/E540 và audits bảo toàn đạt. Xem [report](../evaluation/issue209-ood-threshold-results.md)
và [evidence](../evidence/issue209-c4-run-20261217.md). Không có retry/download/rebuild;
authorization một lượt đã được sử dụng, không tự chạy lại từ gói evidence.

## Trạng thái (hồ sơ chuẩn bị trước run)


Phần chuẩn bị đầu tiên đã merge qua [PR #210](https://github.com/Q-Anh2610/SE2026-T03/pull/210),
develop `92e63068da19d3382ea4281ba16272792626d109`. Phần tiếp theo trên
`test/209-ood-validation-runner` bổ sung công cụ rà offline và orchestration.
Ngày 17/12/2026, Chi đã ghi nhận 40/40 câu qua trang rà, có hỗ trợ AI;
bản xuất được bảo toàn với SHA-256
`6422886edb16e91108ceff15f69acdf1565b32b5078862571aef88b87ff098cf`.
Phân bố: 16 ID, 16 OOD, 4 snapshot_missing, 4 ambiguous. Chi đã chốt bổ sung
dining set cho ID03, Desk V2 cho ID04 và quy ước ca chưa đủ bằng chứng tính
không phù hợp trong qrels này. Xem [quyết định nhãn](issue209-relevance-adjudication.md).
Giữ bản xuất ban đầu, thêm bản adjudicated riêng với provenance; không bắt rà lại
40 câu. Chi đã khóa protocol ngày 17/12; xem [xác nhận và external hash](../evidence/issue209-protocol-lock-20261217.md).
Chưa cấp quyền hoặc thực hiện preflight/model run; run_authorization vẫn null.
Xem [kế hoạch thực thi](issue209-run-plan.md).
Approval PR #210 không phải quyền chạy model hoặc chấp thuận tiêu chí ngưỡng.
Giữ nguyên draft đã merge.

Đọc [protocol/label policy C4](issue209-ood-threshold.md) trước khi rà. Công cụ
mới không tự sửa draft/W6, không truy cập Git và không đăng/sửa GitHub.

## Rà nhãn bằng trang offline

Exporter đọc manifest 200, ready.json và preview local đúng hashes của frozen
config; kiểm decode ảnh, ID/metadata/coverage. Trang HTML nhúng **bytes ảnh
gốc**, không tải mạng, không thay ảnh và không dùng model. Metadata hiển thị
đúng nguồn; các nhãn AI gợi ý được ẩn khi rà. Trang chứa dữ liệu/preview local,
giữ ngoài Git và không tự chia sẻ lên dịch vụ khác.

Từ repo root trong Git Bash, có thể tạo file HTML mới ở đường dẫn local:

```bash
backend/.venv/Scripts/python.exe -B scripts/prepare_issue209_review.py --output "C:/Users/lelin/Documents/Codex/2026-12-16/https-github-com-q-anh2610-se2026/outputs/issue209-human-review-new.html"
```

Exporter không ghi đè file. Mở HTML bằng trình duyệt local; không cần API,
server hoặc extension. Không coi AI kiểm kỹ thuật đủ hashes/decode là người
đã rà ngữ nghĩa. Làm lần lượt cho từng câu:

1. Nhập người rà thực tế. Đọc câu và rà đủ metadata/preview của 200 assets,
   chờ bộ đếm 200/200 preview; không chỉ xem các asset có tên trùng từ khóa.
2. Chọn `id`, `ood`, `snapshot_missing` hoặc `ambiguous` theo policy. Nếu ID,
   chọn mọi positive IDs đã xác minh; ba nhóm còn lại không có positive IDs.
   Mở “Metadata nguồn” khi cần đọc các thuộc tính/description/tags cụ thể.
3. Mở danh sách toàn bộ câu để kiểm gần trùng, cập nhật group ID và ghi lý do.
   Không đọc nhãn/điểm held-out để chỉnh ngưỡng hoặc qrels mới.
4. Chỉ tích xác nhận độ phủ/near duplicates khi đã rà thật, rồi bấm “Ghi nhận
   câu đã rà”. Khi đó mới ghi tên và thời gian. Checkbox là lời xác nhận thủ
   công, không phải bằng chứng hệ thống đã theo dõi bạn xem đủ từng ảnh.
5. “Xuất tiến độ JSONL” thường xuyên. Tiến độ lưu thêm trong localStorage của
   trình duyệt nhưng có thể bị chặn/xóa; file JSONL là bản bạn giữ để tiếp tục.
   Dùng “Khôi phục” để nhập đúng tập câu đã xuất. File có pending vẫn xuất được
   nhưng không qua gate để chạy model.

Nếu sửa nhãn, positive IDs, group, lý do hoặc tên người rà, câu hiện tại trở
lại pending và cần xác nhận lại. Không tự gán nhãn/reviewer bằng script. Không
ghi đè queries draft khi nhận JSONL; giữ file mới riêng để kiểm và khóa sau.

## Những điều kiện trước lượt chạy

`scripts/run_issue209_thresholds.py` có hai hành động tách biệt:

- `preflight`: kiểm protocol locked/external hash, nhãn/counts/candidates,
  ngân sách, tiêu chí và số ID/OOD tối thiểu trước runtime, frozen local inputs,
  cache inventory và versions packages. Không
  nạp model, mở Qdrant, copy storage hoặc query. Thư mục cache tồn tại chưa
  chứng minh inference readiness. Kiểm OS lock được dành cho lượt run thật.
- `run`: chỉ đi tiếp khi có cờ `--execute-approved-run`, protocol hash bên
  ngoài, source SHA đủ 40 ký tự do Chi cung cấp, output mới và các gate đạt.
  SHA người dùng cung cấp được ghi đúng nguồn; runner không tự xác minh Git.

Từ file nhãn đã rà, Chi chốt với phần phối hợp evaluation: final counts,
grid/criteria, hashes và ngân sách. Tạo protocol/queries **locked riêng**;
`run_authorization` ghi đúng `approved_by`, `approved_at`, `scope`, `budget`.
External protocol SHA-256 phải nằm trong thỏa thuận lượt chạy, không tự coi
hash vừa tính của một file bất kỳ là bằng chứng chấp thuận.

Với 40 queries như đề xuất, ngân sách mà runner hiện hỗ trợ:

```json
{
  "clip_service_calls": 40,
  "c3_service_calls": 40,
  "max_clip_query_encodes": 80,
  "max_e5_query_encodes": 40,
  "retries": 0,
  "extra_warmup_queries": 0,
  "rebuilds": 0,
  "model_or_dataset_downloads": 0,
  "device": "cpu",
  "torch_threads": 4,
  "torch_interop_threads": 4,
  "seed": 0
}
```

Ngân sách này đã được Chi chốt để khóa protocol ngày 17/12, **chưa được giao chạy**. Nếu final count thay đổi, mọi
counts/caps phải chốt lại trước khi nhìn scores. Budget JSON được so kiểu dữ
liệu chính xác; không nhận bool/float thay integer hoặc bỏ qua fields khác.
Tie-break hiện hỗ trợ đúng thứ tự của protocol đầu và 0 execution error để
chọn dùng; đổi policy cần sửa/kiểm code tương ứng trước lượt model.

## Runtime và bảo toàn reference

- Một process CPU, hai encoders nạp một lần, `local_files_only=True`, HF
  offline. Dùng process Python mới để cache root/offline có hiệu lực trước
  import transformers. Không warm-up hoặc chạy lại tự động.
- Tái sử dụng `CLIPTextSource.search_text` và factory C3. Hai profiles dùng
  clients/copies riêng; encoder CLIP được dùng tuần tự, không đồng thời.
  Không tự gộp raw CLIP từ một lượt RRF thành phép đo CLIP độc lập.
- Dùng frozen loader kiểm pins. Standalone CLIP kiểm candidate IDs/provenance
  trước query; C3 giữ gate của service gốc. Query encoder proxy đếm cả lần
  encode lỗi và không cho vượt caps.
- Dùng lại `copy_reference`/`storage_hashes` của #135, từ chối hot SQLite
  WAL/SHM/journal. Thêm OS lock tương thích Qdrant trên `.lock` có sẵn, mở
  read-only và giữ lock qua copy/run/audits; active writer làm run bị chặn.
  Không khởi tạo QdrantClient trên reference, không tạo/xóa lock của reference,
  không stop/reset containers/volumes/collections.
- CLIP-only copy, fusion CLIP copy và fusion E5 copy đều nằm trong output mới
  dưới `data/processed/issue209/`. Client chỉ mở private copies. Copies được
  giữ lại để audit; không tự dọn reference hoặc output.
- Sau lượt chạy/exception, kiểm hashes reference, source và locked inputs.
  Chỉ xuất `raw-results.json` cuối khi các audits đạt. Giữ nhật ký các attempt
  và kết quả đã có nếu một lỗi khiến lượt chạy dừng; không báo thiếu calls
  thành OOD rejection.

## Đầu ra và cách diễn giải

Output mới gồm exact bytes protocol/queries, preflight/cache/package inventory,
source hashes, `observations.jsonl` có attempt và kết quả, private copies,
`run-summary.json`; khi toàn lượt hợp lệ có `raw-results.json` để đưa vào
offline reporter đã merge. Không ghi đè output hoặc chạy resume ngầm.

`complete_with_errors` giữ lỗi dependency/input của mọi query và số calls
thực tế; exit code khác 0 và reporter chọn `insufficient_evidence` theo policy.
Config/score_type/ranking mismatch hoặc lỗi ngoài contract dừng ngay, giữ
attempt count và diagnostic code/type an toàn; không xuất raw cuối để dùng
nhầm khi reference/source/inputs bị thay.

Report offline vẫn cần đọc cùng run summary, audits, label provenance và
giới hạn validation nhỏ; chưa tự trở thành decision/config cho HTTP/A4/D3.
Lệnh model run thật chỉ được soạn sau khi có locked inputs, hash và ngân sách
được chốt. Không chạy model chỉ vì script đã có hoặc fixture pass.

## Kiểm fixture

```bash
backend/.venv/Scripts/python.exe -B -m pytest -c evaluation/pytest.ini evaluation/tests -q -p no:cacheprovider
backend/.venv/Scripts/python.exe -B -m pytest -c backend/pytest.ini backend/tests/unit/test_issue209_runner.py backend/tests/unit/test_issue209_result_adapter.py -q -p no:cacheprovider
```

Fixture tests kiểm packet/hash/XSS escaping, draft/approval/budget gates,
calls/encodes, dependency/input/mismatch, exclusive locks/cold copies,
before-after audits, output/partial attempts và wiring service factories.
Không dùng weights hoặc mở reference indexes thật. Xem evidence local của
nhánh tiếp theo; không cộng local tests thành CI/model-run evidence.
