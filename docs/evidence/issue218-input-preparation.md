# C5 #218 — bằng chứng chuẩn bị inputs ngày 18/12/2026

Lê Thị Linh Chi tự chạy các lệnh dưới đây trong Git Bash UCRT64 và gửi output.
Codex đọc source/artifacts, chuẩn bị code/tài liệu; không tự chạy Git hoặc model.

## Source và kiểm thử

- Source bắt đầu: `dd9ee916e7f757d076e8d3c741d3776a054ee0af`.
- Nhánh: `feat/218-snapshot1000-index`.
- Commit chuẩn bị: `6fad23868df67ab2988c42c67ea5142bf8578260`,
  `feat(search): prepare snapshot1000 inputs for C5`.
- `git diff --cached --check`: không output lỗi trước commit.
- Sau commit, `git status --short --branch` sạch, ahead1 so với `origin/develop`.
- Tests `test_issue218_inputs.py` + `ingestion/test_metadata_corpus.py`:
  **33 passed in 1.49s**. Đây là fixtures và kiểm recipe; không là CI/inference.

## Xuất bộ inputs

```bash
backend/.venv/Scripts/python.exe -B scripts/prepare_issue218_inputs.py --package-root "C:/Users/lelin/Documents/Codex/2026-12-16/https-github-com-q-anh2610-se2026/work/issue199-review/extracted/home-interior-1000-v1" --output data/processed/issue218/prepared-01 --source-sha 6fad23868df67ab2988c42c67ea5142bf8578260
```

Output ghi `status: prepared_not_built`, `asset_count: 1000`. Có source/IDs,
ready records và preview copies, corpus/manifest, point mapping, config dự thảo
và checksums. Metadata không bị normalize thành bản khác, không bỏ IDs lỗi.
Recipe được import từ implementation hiện có, không chạy helper Git/exporter.

| Artifact | SHA-256 |
|---|---|
| Config dự thảo | `a636597433df9bd6350c8e7d3b98030c8f046cf761a0bdf5ff1a02364c44da73` |
| Corpus JSONL | `0ce74bd0b75d7b83c8e2206e95d2566dc2eb3bc8b6b29d8bf4a0c7e96c7502da` |
| Corpus manifest | `91ec7eda4671311a6d136597728ae44f8edd664c98dda13acd593c2e44a13bd9` |
| Ready records | `8c5fae925abc94408018e13b7189082a5acf00c16b1bcd26a212e70be7b0fb3d` |
| UUID mapping | `d3db6f4cf658e16a627ff4e290c8bd1754b90c801a4d47cf4d31e49f98294734` |

Codex đã đọc config/corpus manifest trong output. Hash config/corpus từ output
CLI khớp các file đọc; hashes còn lại theo config và lượt kiểm checksum tiếp theo.
Input pins snapshot/ZIP giữ nguyên như [kế hoạch C5](../guides/issue218-index-plan.md).

## Kiểm checksum toàn bộ output

```bash
backend/.venv/Scripts/python.exe -B -c "from pathlib import Path; from hashlib import sha256; root=Path('data/processed/issue218/prepared-01'); entries=[line.split('  ',1) for line in (root/'CHECKSUMS.sha256').read_text(encoding='utf-8').splitlines()]; bad=[name for expected,name in entries if sha256((root/name).read_bytes()).hexdigest()!=expected]; print({'checked':len(entries),'mismatches':bad}); raise SystemExit(bool(bad))"
```

Kết quả thật: `{'checked': 1009, 'mismatches': []}`.
Lệnh trả về shell bình thường; output không in riêng exit code.
1.009 mục của gói chuẩn bị khác với 1.041 mục checksum của gói dữ liệu gốc.

## Kiểm thử module build/audit C5

Sau khi thêm `snapshot_index.py`, Chi chạy đúng lệnh:

```bash
backend/.venv/Scripts/python.exe -B -m pytest -q backend/tests/unit/test_snapshot_index.py backend/tests/unit/test_issue218_inputs.py backend/tests/unit/test_e5_index.py backend/tests/unit/test_frozen_text_search.py
```

Kết quả: **118 passed in 138.28s (0:02:18)**. Không có failure trong output.
Module C5 dùng vectors giả và storage Qdrant mới, kiểm đủ point/UUID/payload,
vector sai dimension/NaN/L2, pin/hash drift, encoder lỗi không fallback,
callback budget, persistence và replay idempotency không encode thêm. Tests
E5/C3 giữ các guards candidate200. Đây là local fixtures/regression; không
nhận index1.000 thật, model inference, smoke, chất lượng retrieval hoặc CI.
Không cộng lượt33 trước vì có tests trùng trong hai lượt.

## Kiểm thử runner C5

Chi chạy lệnh sau cho khối runner mới:

```bash
backend/.venv/Scripts/python.exe -B -m pytest -q backend/tests/unit/test_snapshot_run.py backend/tests/unit/test_snapshot_index.py
```

- Lượt đầu:24 passed,12 errors in10.60s;12 lỗi đều ở fixture setup, thiếu fixture
  `package` trong namespace file test runner. Chưa chạy tới body của12 tests đó.
- Codex bổ sung import trực tiếp fixture `package`, không đổi runtime code vì lỗi setup.
- Chạy lại cùng lệnh: **36 passed in 13.78s**.

Tests dùng cache/encoder/authorization giả ghi rõ fixture và Qdrant test riêng;
có ca complete/partial, exact encode/search counts, smoke valid-empty/error,
plan/authorization/hash/inventory mismatch, resource guards, single output,
preservation và ZIP/checksums. Một test đọc RAM/RSS từ hệ điều hành thực tế;
không nạp model thật. Đây không phải giao việc cho C5 thật hoặc kết quả preflight
trên bộ cache/protection set thật. Không cộng36 với118 vì có tests trùng.

## Giới hạn

Config vẫn `draft_not_authorized`, `run_authorization: null`. Chưa nạp encoder,
build/activate index, query reference storage, smoke, benchmark hoặc đổi DB/API/UI.
Source SHA trong inputs là commit chuẩn bị do operator cung cấp; runner tương lai
phải ghi SHA code thực thi riêng. Code module/runner mới không làm mất giá trị
của bộ inputs đã pin; chỉ cần kiểm module/input pins có liên quan trước run.
CI, review của thành viên khác và merge C5 chưa được xác nhận từ các bước trên.
