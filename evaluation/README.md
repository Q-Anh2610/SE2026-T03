# Evaluation CLI

[Báo cáo tổng hợp W8 — #167](../docs/evaluation/issue167-w8-evaluation-report.md)
và [runbook tái lập/demo](../docs/guides/evaluation-reproducibility-w8.md) phân
biệt metric offline, benchmark service và kiểm chứng HTTP/UI; ghi rõ inputs
còn thiếu thay vì coi clone repo là đã sẵn sàng chạy model.

Đo hiệu năng W7 trên cấu hình đã khóa: [runbook #150](../docs/guides/performance-w7.md).
Runner dùng service CLIP/E5/RRF và image hiện có, tách cold/warm, p50/p95 và
throughput tuần tự; không thay adapter CLI hoặc default API.

CLI điều phối benchmark và gọi Search API của sản phẩm qua `ProductSearch` seam;
không có thuật toán retrieval riêng trong `evaluation/`. Adapter HTTP mặc định
gọi `POST /api/v1/search/text`.

## Cài đặt và chạy

CLI dùng thư viện chuẩn; pytest lấy từ môi trường phát triển backend. Từ gốc
repository trên Windows PowerShell, tạo môi trường Python 3.13 và cài dependencies
một lần (nếu `backend/.venv` đã có, bỏ qua lệnh tạo):

```powershell
py -3.13 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
```

Không chạy lại lệnh tạo venv nếu `backend/.venv` đã tồn tại.

Tất cả ví dụ dưới đây chạy từ gốc repository và gọi thẳng Python trong venv để
không phụ thuộc interpreter mặc định của terminal:

```powershell
backend\.venv\Scripts\python.exe -m evaluation --help
backend\.venv\Scripts\python.exe -m evaluation benchmark --config example.json --output evaluation/results/benchmark.json
backend\.venv\Scripts\python.exe -m evaluation metrics --input evaluation/results/benchmark.json --k 10
backend\.venv\Scripts\python.exe -m evaluation metrics --input evaluation/results/benchmark.json --k 10 --output evaluation/results/metrics.json
backend\.venv\Scripts\python.exe -m evaluation write-results --input evaluation/results/benchmark.json --output evaluation/results/copy.json
```

Với Linux/macOS, tạo venv bằng `python3.13 -m venv backend/.venv`, cài cùng
requirements và thay executable trong các ví dụ bằng `backend/.venv/bin/python`.

Để chạy benchmark, cần Search API của sản phẩm đang chạy tại URL cấu hình. Có
thể bật backend theo [backend README](../backend/README.md); lệnh Uvicorn cần chạy
trong terminal riêng từ `backend/`:

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

## Config và dataset

Config mẫu [example.json](configs/example.json) được chọn bằng `--config example.json`;
CLI tìm tên config trong `evaluation/configs/`. Có thể truyền đường dẫn config
JSON đầy đủ. Các trường gồm `version`, `dataset_path`, `search_api_url`, `limit`,
`filters`, `seed` và `timeout_seconds`. `dataset_path` tương đối với gốc repo;
`search_api_url` là endpoint text search sản phẩm. Ví dụ config mẫu gọi
`http://127.0.0.1:8000/api/v1/search/text` và dùng
`data/benchmark/queries.jsonl`.

Dataset là JSONL, mỗi dòng một query và tập asset liên quan đã gán nhãn:

```json
{"query_id":"q-001","query":"wooden chair","relevant_asset_ids":["asset-123"]}
```

`benchmark` ghi JSON vào `evaluation/results/` theo mặc định; có thể chỉ định
đường dẫn bằng `--output`. Lỗi config/dataset/API in thông báo ngắn và trả mã
thoát khác 0. Config và dataset mẫu không tạo nhãn chuẩn giả; người dùng cần
cung cấp dữ liệu benchmark thật trước khi chạy.

## Lệnh

- `benchmark`: chạy queries qua adapter sản phẩm, ghi JSON vào `results/`.
- `metrics`: tính Recall@5, Recall@10, nDCG@10 và Hit@5/10 từ kết quả benchmark. Có thể lặp lại `--k` để chạy các cutoff khác.
- `write-results`: đọc và ghi lại object JSON kết quả.

### Demo offline không cần API/model

[Fixture số học](examples/metrics-fixture.json) có hai query/IDs tự tạo, không
phải kết quả Objaverse hoặc quality benchmark. Từ repo root trên PowerShell:

```powershell
$env:PYTHONUTF8 = '1'
rtk proxy backend/.venv/Scripts/python.exe -B -m evaluation metrics --input evaluation/examples/metrics-fixture.json --k 2
```

Kỳ vọng Recall@2=0.75, Hit@2=1, binary nDCG@2=0.622038473168458.
Input `metrics` là object JSON có `records` ở top level. CLI tổng quát từ
chối query không có positive. Runner W6 #128 có policy riêng: Recall text dùng
38 positive queries, nDCG/Hit dùng đủ 42 (4 no-positive tính 0); raw chia
`text.records`/`image.records`, không truyền thẳng vào CLI này. Đối chiếu raw
W6/W7 bằng [archive auditor #167](../scripts/verify_issue167_evaluation_archives.py)
theo [runbook](../docs/guides/evaluation-reproducibility-w8.md).

Config `example.json` là template HTTP, tham chiếu dataset JSONL người chạy
phải cung cấp; repo không có sẵn `data/benchmark/queries.jsonl`. Không đổi
qrels/split đã khóa hoặc tạo nhãn giả để biến template thành benchmark W6.

### Metric ranking

Mặc định, lệnh `metrics` tính các cutoff theo phạm vi benchmark:

- Recall@5 và Recall@10: tỷ lệ asset liên quan xuất hiện trong top K.
- Hit@5 và Hit@10: tỷ lệ query có ít nhất một asset liên quan trong top K.
- nDCG@10: đánh giá chất lượng thứ hạng, trong đó asset liên quan ở vị trí cao hơn được điểm cao hơn.

Có thể truyền một hoặc nhiều cutoff tùy ý bằng cách lặp `--k`, ví dụ:

```powershell
python -m evaluation metrics --input evaluation/results/sample-run.json --k 5 --k 10
```

Kết quả gồm `macro_average` và điểm `per_query`. Các metric dùng trường `query_id`, `relevant_asset_ids` và `retrieved_asset_ids`; dữ liệu thiếu hoặc sai kiểu sẽ trả lỗi và mã thoát khác 0. CLI chỉ báo cáo metric, chưa đặt ngưỡng chất lượng.

## Kiểm thử

Từ gốc repo, sau khi cài `requirements-dev.txt`, chạy evaluation tests:

```powershell
backend\.venv\Scripts\python.exe -m pytest -c evaluation/pytest.ini evaluation/tests
```

CI chạy cùng bộ evaluation regression tests trong job backend và xác minh SHA-256
của config W6 đã đóng băng. Các bước này chỉ dùng fixtures nhỏ, không khởi tạo
Search API và không tải model hoặc dataset benchmark.

Chạy lại riêng các bước evaluation từ gốc repository trên PowerShell:

```powershell
backend\.venv\Scripts\python.exe -m pytest -c evaluation/pytest.ini evaluation/tests
Get-FileHash evaluation/configs/issue114-w6-retrieval.frozen.json -Algorithm SHA256
```

Đối chiếu giá trị hash với `evaluation/configs/issue114-w6-retrieval.frozen.sha256`.
Trong CI, bước xác minh dùng `sha256sum --check`; nếu thất bại, kiểm tra thay đổi
ở config đóng băng và hash mong đợi. Không cập nhật hash chỉ để làm CI xanh.

Chạy backend tests riêng (từ thư mục `backend/`):

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Kết quả benchmark lưu config, seed, thời gian chạy, Python/platform/machine,
versions API trả về và các ID truy xuất theo thứ tự. Kết quả trong `results/`
nên nhỏ, có provenance; không lưu model, index hoặc bulk data ở đây. Query và
nhãn chuẩn thuộc `data/benchmark/`, báo cáo diễn giải thuộc `docs/evaluation/`.

## Runner E5/RRF thử nghiệm W5 — #91

`scripts/run_e5_rrf_validation.py` điều phối trực tiếp service CLIP/E5/RRF đã
merge qua PR #107, tái sử dụng metric W3 có xử lý no-positive query. Config
mặc định giữ `pending` và từ chối chạy trước khi canonical query artifact/hash
được xác nhận. Xem [guide runner](../docs/guides/e5-rrf-validation-runner-91.md).
Runner không thay adapter/metric CLI tổng quát hoặc bật fusion API mặc định.


Phần [đính chính query artifact #91](../docs/evaluation/query-artifact-erratum-91.md)
ghi blob/raw-byte policy, các hashes được bảo toàn và giới hạn provenance
baseline lịch sử. Review/merge erratum trước khi tạo config confirmed; không
chạy lại entrypoint baseline cũ để sửa report/provenance lịch sử.

## C4 - chuẩn bị đánh giá ngưỡng text (#209)

Xem [protocol, dữ liệu dự thảo và policy offline](../docs/guides/issue209-ood-threshold.md).
Draft đã merge được giữ nguyên. Chi đã ghi nhận 40/40 câu và chốt các ca
bổ sung ngày 17/12/2026; xem [quyết định nhãn](../docs/guides/issue209-relevance-adjudication.md).
Protocol đã khóa theo [xác nhận ngày17/12](../docs/evidence/issue209-protocol-lock-20261217.md),
run_authorization vẫn null. [Kế hoạch thực thi](../docs/guides/issue209-run-plan.md)
đã chuẩn bị; chưa được giao chạy preflight/model. Fixture pass không là
bằng chứng threshold hoạt động trên model thật.

Phần tiếp theo: [công cụ rà nhãn offline và bộ chạy có giới hạn](../docs/guides/issue209-review-and-runner.md).
Exporter đọc preview local; runner vẫn chặn khi chưa có nhãn, protocol locked và ngân sách được chốt.


## Kết quả C4 #209 — một lượt ngày17/12/2026

Xem [report](../docs/evaluation/issue209-ood-threshold-results.md),
[machine decision](results/issue209-c4-v1/decision.json) và
[handoff A4/D3](../docs/guides/issue209-threshold-handoff.md).
40 queries ×2 profiles đã thực thi; CLIP0.26 đạt criteria trên validation,
không có top1 RRF threshold đạt. Raw/replay artifact được mô tả trong manifest;
bulk raw, journal, private copies và weights không commit. Không bật HTTP/UI/default.
Các đoạn chuẩn bị trước đó là hồ sơ lịch sử, không phủ nhận lượt đã được giao sau này.
