# C4 #209 — kế hoạch thực thi sau khóa protocol

## Lượt đã thực hiện theo giao việc của Chi

Ngày17/12/2026: source d25629a30e77043b256526e16481f12748a2be73, cùng tree merge PR214,
đã preflight đạt và chạy một lượt đúng ngân sách. Xem [report](../evaluation/issue209-ood-threshold-results.md)
và [evidence](../evidence/issue209-c4-run-20261217.md). Kế hoạch/bản locked dưới đây được giữ
làm lịch sử; lượt mới cần giao việc riêng, không tự sử dụng lại authorization đã tiêu thụ.

## Hồ sơ kế hoạch trước lượt chạy


Ngày 17/12/2026, Chi đã khóa nhãn/scope/profiles/grid/criteria/ngân sách và
kế hoạch. Xem [xác nhận cùng external hash](../evidence/issue209-protocol-lock-20261217.md),
[protocol locked](../../evaluation/configs/issue209-ood-threshold.locked.json),
[qrels](../../data/benchmark/issue209-queries.reviewed.jsonl) và
[policy nhãn](issue209-relevance-adjudication.md).
**Chưa cấp quyền chạy Git, preflight hoặc model.** run_authorization vẫn null.

1. Khi Chi yêu cầu tiếp tục Git, hướng dẫn đúng một lệnh mỗi lần và chờ output;
   Chi tự thao tác. Kiểm diff/nhánh/checks, commit; lấy source SHA40 ký tự thật.
2. Khi Chi giao run cụ thể, tạo authorized protocol riêng từ nội dung đã khóa,
   ghi authorization thật và external hash trong agreement mới. Không tự cấp
   quyền từ việc khóa protocol hoặc merge PR. Không sửa lịch sử locked hiện tại.
3. Output mới đề xuất `data/processed/issue209/c4-validation-20261217-01`;
   nếu tồn tại thì chốt tên mới. Cache root theo agreement; mặc định CLI là
   thư mục `.cache/huggingface/hub` của tài khoản chạy, không tải bổ sung.
4. Preflight đọc bytes/pins/packages/cache inventory, không nạp model/mở Qdrant/
   copy storage/query. Chỉ dùng authorized protocol/hash được giao. Nếu blocked,
   ghi nguyên nhân; không tải/rebuild hoặc mở rộng ngân sách.
5. Run một process CPU, torch_threads4/interop4/seed0, encoders nạp một lần,
   HF offline/local_files_only. Đúng40 CLIP+40 C3 attempts, tối đa80 CLIP+40 E5
   encodes; retries/warmups/downloads/rebuilds0. Không query lại theo grid.
6. Giữ OS locks có sẵn, từ chối active writer/hot SQLite; tạo ba private cold
   copies clip_only/fusion_clip/fusion_e5 dưới output mới. Không mở Qdrant trên
   reference. Hash source/inputs/reference trước/sau; giữ partial journal và
   summary khi lỗi. Không retry/resume hoặc dọn reference/copies ngầm.
7. Chỉ raw hợp lệ sau audits mới đưa vào offline reporter. Báo mọi ID trong
   mẫu số quality, errors/empty riêng và snapshot_missing/ambiguous riêng.
   Báo năm cặp thiếu bằng chứng nếu xuất hiện top10; không đổi qrels theo score.
8. Viết trade-off report và decision dùng/bỏ/thiếu bằng chứng; Chi tự đăng
   GitHub. Chưa bật HTTP/UI/default/A4/D3 hoặc hoàn tất #209 từ fixture pass.

Các lệnh dưới đây là dạng chuẩn bị, chưa được giao chạy; biến phải được điền
từ agreement thật. Chạy từ repo root trong Git Bash sau khi có đủ đầu vào:

```bash
backend/.venv/Scripts/python.exe -B scripts/run_issue209_thresholds.py preflight --protocol "$AUTHORIZED_PROTOCOL" --expected-protocol-sha256 "$EXTERNAL_PROTOCOL_SHA256" --queries data/benchmark/issue209-queries.reviewed.jsonl --cache-root "$CACHE_ROOT"
```

Sau khi preflight đạt và được giao run:

```bash
backend/.venv/Scripts/python.exe -B scripts/run_issue209_thresholds.py run --protocol "$AUTHORIZED_PROTOCOL" --expected-protocol-sha256 "$EXTERNAL_PROTOCOL_SHA256" --queries data/benchmark/issue209-queries.reviewed.jsonl --cache-root "$CACHE_ROOT" --output data/processed/issue209/c4-validation-20261217-01 --source-sha "$SOURCE_SHA" --execute-approved-run
```

Sau raw hợp lệ:

```bash
backend/.venv/Scripts/python.exe -B scripts/evaluate_issue209_thresholds.py --protocol "$AUTHORIZED_PROTOCOL" --expected-protocol-sha256 "$EXTERNAL_PROTOCOL_SHA256" --queries data/benchmark/issue209-queries.reviewed.jsonl --candidates data/manifests/objaverse_200.json --observations data/processed/issue209/c4-validation-20261217-01/raw-results.json --output data/processed/issue209/c4-validation-20261217-01/tradeoff-report.json
```

Budget/criteria/policy chi tiết trong protocol và [guide runner](issue209-review-and-runner.md).
Chưa có cam kết thời gian chạy; preflight/cache inventory không là inference readiness.
