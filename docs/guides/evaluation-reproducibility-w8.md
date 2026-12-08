# Tái lập và demo evaluation W8 — #167

[Báo cáo tổng hợp](../evaluation/issue167-w8-evaluation-report.md) dẫn các lượt
complete và giới hạn. Hướng dẫn này dùng entrypoints có trong repo, chia ba
luồng theo mục đích; output của luồng này không thay kết luận của luồng khác.

| Mục đích | Entry point | Cần gì / kết quả |
|---|---|---|
| Metric offline, không inference | [CLI](../../evaluation/README.md), [archive auditor](../../scripts/verify_issue167_evaluation_archives.py) | Python/Git/RTK, fixture hoặc raw tracked; tính số học, không HTTP/model/storage |
| Quality/performance service | [Runner #128](../../scripts/run_issue128_w6_benchmark.py), [runner #150](../../scripts/run_issue150_performance.py) | Dependencies, cache CLIP/E5 và inputs/reference storage đúng #114; gọi service thật trên bản sao riêng |
| HTTP/UI và persistence | [Runbook E2E #149](e2e-search-w7.md), [API/setup](api-reproducibility-w7.md), [Docker](docker-clean-setup-w7.md) | DB/Qdrant server/stack riêng, CLIP runtime manifests, Playwright; kiểm hành vi và durable persistence |

## 1. Chuẩn bị checkout và Python

Từ repo root, dùng nhánh nhiệm vụ sạch cho lượt mới; không đổi nhánh hoặc
stash thay đổi của người khác. Lưu commit/dirty status và package versions
thực tế. [Backend README](../../backend/README.md) và
[evaluation README](../../evaluation/README.md) hướng dẫn tạo venv Python 3.13
và cài requirements đã khóa; nếu venv đã có thì dùng lại, không tạo đè.
Các lệnh dưới dùng Windows PowerShell và RTK theo quy ước dự án; máy khác dùng
executable venv tương ứng, không gán môi trường người chạy cũ cho máy mới.

```powershell
rtk proxy git status --short --branch
rtk proxy git rev-parse HEAD
$env:PYTHONUTF8 = '1'
rtk proxy backend/.venv/Scripts/python.exe --version
rtk proxy backend/.venv/Scripts/python.exe -m pip list --format=json
```

UTF-8 cần cho CLI/help tiếng Việt khi stdout Windows dùng CP1252. Đây là cấu
hình terminal, không phải sửa artifact hoặc pin benchmark. Không lưu `.env`,
tokens, model cache hay package dump lớn vào Git.

## 2. Demo offline có thể chạy ngay

[Fixture](../../evaluation/examples/metrics-fixture.json) gồm hai query và IDs
tự tạo để kiểm phép tính; `model_executed=false`, không phải Objaverse hoặc
điểm chất lượng retrieval. Chạy từ repo root:

```powershell
rtk proxy backend/.venv/Scripts/python.exe -B -m evaluation --help
rtk proxy backend/.venv/Scripts/python.exe -B -m evaluation metrics --input evaluation/examples/metrics-fixture.json --k 2
rtk proxy backend/.venv/Scripts/python.exe -B -m pytest -c backend/pytest.ini evaluation/tests backend/tests/unit/test_issue114_frozen_config.py backend/tests/unit/test_rrf.py -q -p no:cacheprovider
```

Kỳ vọng exit 0; Recall@2=0.75, Hit@2=1, binary nDCG@2=0.622038473168458.
Query 1 có Recall 1/2, query 2 có 1/1; lấy trung bình 0.75. Kết quả regression
đã chạy cho #167 là 141 passed; đây là fixture tests, không chứng minh model
retrieval đạt chất lượng hoặc máy nhận có cache/index đúng.

CLI `metrics` cần JSON object có mảng `records` ở top level, mỗi record gồm
`query_id`, `relevant_asset_ids`, `retrieved_asset_ids`. CLI từ chối query không
có positive. Raw #128 chia `text.records`/`image.records` và có policy mẫu số
khác; dùng auditor sau để đối chiếu archive, không tự bỏ no-positive query.

```powershell
$auditName = [guid]::NewGuid().ToString('N')
rtk proxy backend/.venv/Scripts/python.exe -B scripts/verify_issue167_evaluation_archives.py --repo . --output "data/runtime/issue167/archive-$auditName.json"
```

Auditor chỉ dùng thư viện chuẩn và `rtk proxy git ls-files/rev-parse/status`:
kiểm 54 query W6 với qrels/raw/report, tính lại Recall/nDCG/Hit theo mẫu số,
nearest-rank latency, accounting 178 calls/8 PIDs và throughput W7. Kiểm raw
bytes trước/sau của tracked config/results/benchmark/manifests/protocols;
không mở Qdrant hoặc nạp model. Assertions là checks của auditor, không chạy
Python `-O/-OO`; output đã tồn tại bị từ chối exit 2. Assertion không đạt phải
giữ lỗi và đối chiếu nguồn, không sửa archive để vượt check. Output mới ở
vùng ignored; [audit #167](../evidence/issue167-w8-archive-audit.json) là bằng
chứng lần đã chạy, không là đường dẫn để ghi đè.

## 3. Gate cho model/service: input nào phải nhận

Kiểm tracked pins trước, chưa cần cache/index:

```powershell
rtk proxy backend/.venv/Scripts/python.exe -B scripts/verify_issue114_frozen_config.py --repo . --expected-sha256 1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5
rtk proxy backend/.venv/Scripts/python.exe -B scripts/verify_issue114_frozen_config.py --repo . --expected-sha256 1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5 --local-inputs
```

Lệnh đầu kỳ vọng `frozen_config_verified`, `models_loaded=false`,
`benchmark_executed=false`. Lệnh thứ hai chỉ kiểm local input bytes, không
kiểm weights hoặc live Qdrant. `test_authorized=false` là CLI chưa xác thực
approval GitHub; không cấp hoặc thu hồi quyền bằng trường này. Worktree #167
hiện exit 2 tại `missing_dependency:data/processed/issue89/clip-preflight-76d5d2c095b6/index-manifest.json`.
Phải nhận gói đúng pins trước khi đi tiếp, không tạo manifest rỗng.

| Nhóm đầu vào | Cần nhận/kiểm | Nguồn/handoff |
|---|---|---|
| Dataset tracked | 200 IDs, source manifest, text query/qrels/split, image query/qrels/source hashes | [Frozen artifact](../../evaluation/configs/issue114-w6-retrieval.frozen.json), [benchmark metadata](../../data/benchmark/README.md); sample 5 và snapshot354 không thay candidate200 |
| Local manifests và E5 corpus | CLIP #89 index manifest; E5 index/corpus manifests và corpus JSONL đúng root/hash | [Freeze runbook](issue114-w6-freeze.md), [#128 prerequisites](../evaluation/issue128-w6-test-benchmark.md), [#161 bảng binding](issue161-w8-retrieval-handoff.md); E5 corpus SHA-256 `66efd87e34447c23b4171e13ac77d78a9c193519141d0dd6a31985c01e65b4f5` |
| Ảnh | 200 candidate previews theo checksum/ID/order; source query images đúng hashes (W6 test dùng 12) | [Image benchmark manifest](../../data/benchmark/image_benchmark_v1.yaml), [source list](../../data/benchmark/image_query_sources_v1.csv); ảnh local không nằm trong Git |
| Model cache | CLIP revision `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`; E5 revision `614241f622f53c4eeff9890bdc4f31cfecc418b3` cùng processor/tokenizer | Cache offline do owner retrieval bàn giao; không tự tải weights hoặc dùng checkpoint mới |
| Reference Qdrant | Hai storage CLIP/E5 theo manifests, collection/vector config, 200 IDs/payload/fingerprint; không có hot SQLite sidecar | [#150 preservation](performance-w7.md), [handoff #114](issue114-w6-freeze.md); phối hợp Chi, inputs/provenance phối hợp Huyền |

Ghi receipt nhận gói: người cung cấp, ngày, source commit, snapshot, đường dẫn
local, SHA-256 archive và từng manifest/corpus/ảnh, storage fingerprint/count,
model revisions và verifier output. Chưa nhận thì ghi missing, không điền
giá trị suy đoán hoặc coi link attachment là đã kiểm local. Hash raw bao gồm
EOL; theo [`.gitattributes`](../../.gitattributes). Khi đối chiếu source
Windows CRLF với Git LF, chỉ chuẩn hóa bản đọc trong bộ nhớ và ghi riêng so
nội dung với raw-hash match. Không normalize file/pin/raw lịch sử.

## 4. Chạy service khi gate đạt và cần phép đo mới

#167 không cần chạy lại model để tổng hợp kết quả đã có. Nếu nhóm cần một lượt
mới, chốt mục đích trước, nhận đủ inputs và dùng implementation/config đã khóa.
Kiểm `--help` của [runner #128](../../scripts/run_issue128_w6_benchmark.py) để
chạy quality test đúng giao thức; không dùng validation runner #91 cho test.
Không tune theo held-out, không truyền dataset JSONL tự tạo vào config W6.

Hiệu năng dùng protocol #150 đã khóa; ví dụ chọn output mới:

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$performanceName = [guid]::NewGuid().ToString('N')
rtk proxy backend/.venv/Scripts/python.exe -B scripts/run_issue150_performance.py --output "evaluation/results/issue150-rerun-$performanceName" --work-root "data/runtime/issue150/work-$performanceName" --acknowledge-frozen-benchmark
```

Đây là lệnh có model, chỉ chạy sau gate. Không cần API/Docker/PostgreSQL.
Runner sao chép reference storage, audit bản sao trước query, giữ hashes gốc
trước/sau; không mở storage gốc bằng client, rebuild/upsert/delete shared index.
Giữ report partial nếu lỗi; không xóa để lấy lại cùng tên output. Exit 0 complete,
1 partial, 2 blocked; chỉ báo kết quả đã ghi thực tế. Cờ acknowledge ghi nhận
ý định người chạy, không tự xác thực review/handoff GitHub.

Đọc [protocol và biên timer](performance-w7.md) trước khi giải thích cold/warm,
model-load/runtime-setup/first-result, nearest-rank p50/p95, errors và throughput.
Lưu HEAD/dirty/source hashes, máy/OS/Python/packages/threads/seed, command/input
hashes/versions, raw samples và preservation. Không gán commit công bố cho
source chưa commit lúc đo; không gộp lượt partial hoặc máy/protocol khác.

## 5. HTTP/UI dùng setup riêng

[Docker setup](docker-clean-setup-w7.md), [API reproducibility](api-reproducibility-w7.md)
và [E2E #149](e2e-search-w7.md) là entrypoints cho luồng UI → nginx → API → DB/
Qdrant server. Cần DB test rỗng riêng, handoff #87/candidate200, CLIP cache,
runtime manifests do preparation tạo và `suite-input.json`; không dùng hai
Qdrant local storages benchmark làm server volume. Đặt service modes và
feedback database đúng hướng dẫn; mock/healthy không xác nhận semantic runtime.

Tại `frontend/`, sau setup và kiểm inputs, chạy `rtk proxy npm.cmd run test:stack`;
bốn ca UI âm dùng thêm `-- --grep 'UI negative feedback'`. Giữ report/trace của
lượt cũ trước rerun vì Playwright có thể thay output. Theo runbook, audit
PostgreSQL từ connection mới và Qdrant IDs/versions; HTTP 201 riêng không thay
durable persistence. Lưu source, runtime/harness, manifests, receipts và raw
đã loại secrets. Không suy SLA từ timeout UI 15 giây, thời gian suite hoặc ba
HTTP requests demo #161. #167 chưa chạy lại luồng này trên checkout mới.

## 6. Kịch bản trình bày của Khuê (5–7 phút)

1. Mở [báo cáo](../evaluation/issue167-w8-evaluation-report.md), chỉ bảng nguồn:
   W5 validation để chọn config, W6 held-out quality, W7 service performance,
   HTTP/UI evidence riêng; API baseline vẫn CLIP.
2. Mở fixture, chỉ `model_executed=false`, chạy lệnh metric ở mục 2; giải thích
   Recall 0.75 và binary nDCG 0.622038. Đây là demo phép tính, không tìm kiếm thật.
3. Mở [audit](../evidence/issue167-w8-archive-audit.json) và raw W6: Recall text
   38 query có positive, nDCG/Hit đủ 42; ảnh 12 similarity không same-ID. Chỉ
   ra bốn no-positive và giữ nguyên nhãn/split.
4. Mở [report W7](../../evaluation/results/issue150-w7-20261201-run2/report.json):
   p50/p95 warm, throughput tuần tự; cold n=3 có p95=max, không HTTP/UI/SLA.
5. Chạy verifier tracked pins; nếu local gate bị chặn, trình bày receipt/missing
   dependency và bước nhận inputs thay vì diễn semantic live chưa sẵn sàng.
   Muốn demo live thì chuẩn bị trước theo mục 3–5 và ghi bằng chứng lượt mới.
6. Kết thúc bằng phần giới hạn: tiếng Anh/candidate200/preview similarity,
   chưa chứng minh tiếng Việt/SigLIP/scale/SLA; Chi/Quỳnh Anh review và gates
   #169/#170 là các bước riêng. Dẫn [kết quả lệnh](../evidence/issue167-w8-evaluation-checks.md).
