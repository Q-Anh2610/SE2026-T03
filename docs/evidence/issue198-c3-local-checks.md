# C3 #198 - kiểm chứng local ngày 14/12/2026

## Source và phạm vi

Lê Thị Linh Chi (@LLC536) thực hiện C3; Codex hỗ trợ code, fixture tests và tài
liệu. User đã fast-forward `develop` tới `6550813` rồi tạo nhánh
`feat/198-text-rrf-service`; bằng chứng là output Git do user cung cấp. Kiểm chứng
dưới đây chạy trên diff local, chưa commit. Không gán SHA base cho code mới.
Codex không chạy Git hoặc ghi GitHub.

Tái sử dụng fusion/RRF và source audits #91, frozen loader #114. C3 bổ sung
factory, source binding theo artifact, lock toàn request và post-audit hai nguồn.
[Interface/runbook](../guides/issue198-text-rrf-service.md) ghi cách dùng và output.

## Fixture tests

Từ repo root, lệnh thực tế (PowerShell của công cụ):

```powershell
& 'C:\Users\lelin\SE2026-T03\backend\.venv\Scripts\python.exe' -B -m pytest -c backend/pytest.ini backend/tests/unit/test_frozen_text_search.py backend/tests/unit/test_experimental_text_search.py backend/tests/unit/test_issue114_frozen_config.py backend/tests/unit/test_rrf.py -q -p no:cacheprovider --basetemp 'C:\Users\lelin\Documents\Codex\2026-12-14\https-github-com-q-anh2610-se2026-2\work\pytest-c3-a'
```

Kết quả: **188 passed in 176.41s (0:02:56)**, exit 0, một suite gồm bốn file.
Đây là pytest tests, không phải model/service benchmark calls hoặc CI.

Coverage trực tiếp của C3 và tests tái sử dụng:

- K=20/weights 1/1/window/limits/cutoff=200, tái sử dụng đúng output inner fusion.
- Filters truyền tới hai nguồn, unique assets, duplicate và tie toán học.
- Empty hợp lệ có hai sources/versions; source lỗi không trả partial/fallback.
- Source model/revision/index/config/snapshot/manifest/collection/vector/corpus
  pins bị thay đều bị từ chối trước query; candidate/config mismatch bị từ chối.
- Sai provenance/filter/rank/score/order trong source output; input validation;
  payload/vector/manifest drift và exact cosine RAM transitions có kiểm soát.
- CLIP drift trong lúc E5 chạy bị post-audit từ chối; lỗi không giữ lock khiến
  request sau bị kẹt. Hai threads dùng cùng service cho bốn requests fixture.
- Guard các API ghi Qdrant trong test concurrent; input/manifest/corpus files của
  fixture giữ nguyên bytes. Factory tái sử dụng encoder/client được cung cấp.
- Version C3 gắn frozen artifact và inner fusion version; hash artifact thay đổi
  làm version service thay đổi. Các hash giả chỉ nằm trong fixture có nhãn rõ.

Encoder là fixtures, Qdrant là memory/storage tạm trong workspace test. Tests tạo
index fixture riêng để biết đáp án, không rebuild hoặc mở reference index thật.
Không có DB/persistence trong call graph của factory/service C3; không nối HTTP,
ghi search events hoặc thay đổi schema/API/UI/default. Đây là rà source, không
phải kiểm chứng PostgreSQL/HTTP end-to-end.

## Kiểm byte pins không nạp model

Lệnh từ repo root:

```bash
backend/.venv/Scripts/python.exe -B scripts/verify_issue114_frozen_config.py --repo . --expected-sha256 1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5 --local-inputs
```

Kết quả exit 0: `status=frozen_config_verified`,
`config_version=w6-clip-e5-rrf-k20-candidate200-v1`,
`artifact_sha256=1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5`,
`local_inputs_verified=true`, `models_loaded=false`, `live_qdrant_verified=false`,
`benchmark_executed=false`, `test_authorized=false`.

Local manifests/source/ready/corpus bytes khớp các bindings của frozen artifact.
Chỉ kiểm sự hiện diện thư mục cache E5 đúng revision
`614241f622f53c4eeff9890bdc4f31cfecc418b3`: có trong Hugging Face hub mặc định,
không có tại hub `data/models/huggingface` của repo. Chưa kiểm đầy đủ weights,
tokenizer/symlink integrity hoặc inference readiness. Không suy cache/index E5
sẵn sàng từ kết quả byte checker hoặc từ sự hiện diện thư mục.

## Giới hạn và phần chờ

Không chạy model thật, smoke, benchmark, HTTP/DB/E2E hoặc kích hoạt RRF. Không mở
reference stores bằng QdrantClient, không sửa frozen config/raw reports hoặc tải
model/dataset. Guard fixture và byte checker không được diễn giải thành audit
live reference vectors hoặc hashes toàn reference storage trước/sau model run.

Evidence latency/tài nguyên chỉ dẫn lại W7 #150 cùng điều kiện đo trong runbook;
chưa có chênh lệch C3 so CLIP-only trên cùng protocol. Wrapper mới thêm audits
và serialization nên không nhận số W7 làm latency C3/HTTP hoặc SLA.

Quỳnh Anh chưa xác nhận tiếp nhận interface tại mốc ghi. Chưa có PR/CI/review/
approval/merge C3 được xác minh. Checklist các bước đó để mở. User tự thực hiện
Git/GitHub; C3 không tự đóng Issue, merge, tạo tag/release hoặc đổi default.
