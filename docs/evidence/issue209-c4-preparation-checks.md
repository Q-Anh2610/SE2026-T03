# C4 #209 - bằng chứng chuẩn bị local, 16/12/2026

## Trạng thái

Source nền theo output Git của Chi: develop fast-forward `fd999b2..8984fa1`,
sau đó tạo `test/209-ood-threshold-evaluation`. Các thay đổi dưới đây là local,
chưa commit/PR/CI/review/merge tại thời điểm kiểm. Trợ lý không chạy Git trong
repo thật; các bước Git do Chi thực hiện và cung cấp output. Có một lần gọi
`git status` nhầm trong thư mục chat không phải repo ở đầu phiên, đã báo lại;
không có thay đổi Git từ lần gọi đó.

Issue #209 đã đọc qua GitHub API ngày 16/12, open, 0 comments tại lúc đối
chiếu. Acceptance criteria chính là issue thật. Không mở lại C3 hoặc chạy
lại suite C3 chỉ vì chuyển chat.

## Thay đổi

- `evaluation/ood_threshold.py`: kiểm nhãn/lock/hashes; adapter serialize
  `SourceRanking`/`FusionSearchResult`; policy query-level top1; baseline,
  operating points, mẫu số/lỗi, retrieval quality giữ mọi query ID và decision.
- `scripts/evaluate_issue209_thresholds.py`: báo cáo offline với protocol hash
  bên ngoài, raw/query bindings và output mới; không có model entrypoint.
- `evaluation/tests/test_ood_threshold.py`: 44 fixtures số học, biên, empty,
  lỗi, mismatch, nhãn, lock, coverage, baseline, decision và CLI offline.
- `backend/tests/unit/test_issue209_result_adapter.py`: 11 fixtures kiểu
  kết quả thật, score/provenance/config/pins/filters/C3 recipe. Không model.
- Protocol JSON và 40 queries JSONL **draft**; nhãn thật và reviewer null.
- Guide C4, mục dẫn ở evaluation README và `.gitattributes` cho bytes LF.

Không sửa retrieval service, W6 artifact/raw reports/reference indexes,
HTTP/UI/schema/DB/default, dependencies hoặc lockfiles. Evaluation là vùng
phối hợp với Khuê; chưa có xác nhận review của Khuê cho protocol/nhãn/criteria.

## Kiểm tra và kết quả

Các lệnh chạy từ repo root bằng Python backend venv, `-B`, cache pytest tắt,
`--basetemp` riêng trong `work/` của workspace chat. Dưới đây ghi command
phần kiểm chính; basetemp chỉ quyết định nơi ghi fixtures tạm.

```bash
backend/.venv/Scripts/python.exe -B -m pytest -c evaluation/pytest.ini evaluation/tests -q -p no:cacheprovider
backend/.venv/Scripts/python.exe -B -m pytest -c backend/pytest.ini backend/tests/unit/test_issue209_result_adapter.py -q -p no:cacheprovider
backend/.venv/Scripts/python.exe -B scripts/verify_issue114_frozen_config.py --repo . --expected-sha256 1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5 --local-inputs
backend/.venv/Scripts/python.exe -B scripts/evaluate_issue209_thresholds.py --help
```

| Kiểm tra cuối | Kết quả quan sát |
|---|---|
| Evaluation regression | **116 passed in 18.91s**, gồm 44 tests C4; không cộng lại 44 vào tổng 116. |
| Backend adapter C4 | **11 passed in 15.06s**. |
| W6 byte checker | `frozen_config_verified`, `local_inputs_verified=true`, `models_loaded=false`, `live_qdrant_verified=false`, `benchmark_executed=false`. |
| Syntax/import/help | AST parse bốn file Python mới đạt; CLI `--help` đạt. |
| Query/protocol | 40 drafts; raw-byte query hash trong protocol khớp. |
| Trùng lịch sử | 0 trùng chuỗi text sau casefold/chuẩn hóa khoảng trắng. Chỉ so chuỗi, không đọc positive/điểm held-out để chọn ngưỡng. |
| Semantic near duplicates | Chưa người rà; không suy từ exact-dedup. |
| Frozen artifact | Hash giữ `1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5`. |
| Local links/bytes | Links local trong guide tồn tại; files hash/source mới dùng LF. |

Trong quá trình thêm fixture lock có một lượt collection lỗi dấu ngoặc trong
test; đã sửa và chạy lại toàn evaluation suite đạt như bảng. Không dùng kết
quả lượt lỗi hoặc lượt chạy trước sửa để tuyên bố pass cuối.

Không chạy model, benchmark, HTTP/DB/E2E hoặc đo latency mới. Không kiểm cache
weights/tokenizer đầy đủ hay inference readiness. Byte checker không thay
readiness audit. Không mở Qdrant reference hoặc copy storage trong phần này;
vì vậy chưa có reference tree audit của một lượt inference.

## Phần còn thiếu để làm tiếp

1. Chi/Khuê rà nhãn/provenance/near duplicates/positive IDs thực tế theo
   [guide](../guides/issue209-ood-threshold.md); lưu đúng tên người rà.
2. Chốt counts/grid/error budgets/selection criteria và ngân sách đề xuất
   80 service calls (80 CLIP + 40 E5 query encodes), 0 retry/warm-up/download/
   rebuild; CPU tuần tự. Các con số này **chưa được người dùng chấp thuận**.
3. Tạo locked inputs riêng và external protocol hash theo thỏa thuận. Hoàn
   thiện collector orchestration dùng service có sẵn, kiểm fixture số calls/
   errors và preflight cache/private-copy plan trước lượt model được giao.
4. Chạy đúng ngân sách đã chốt, giữ raw evidence và source/reference audits;
   report/decision và bàn giao A4 chỉ theo kết quả thật. Không bật threshold.
5. Git diff/commit/PR do Chi thực hiện; CI/review/checklist/merge theo bằng
   chứng mới. Không đánh dấu C4 hoàn tất hoặc đóng issue từ các fixtures này.
