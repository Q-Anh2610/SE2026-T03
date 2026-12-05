# Bàn giao ingestion và dữ liệu W8 — Issue #177

## 1. Source và môi trường baseline

- Source commit: `f0b9962e9288bb6762d96522fbfba8d9cb183d29`.
- Nhánh nhiệm vụ: `test/177-ingestion-handoff-w8`.
- Working tree sạch trước khi tạo tài liệu W8.
- Windows, Git Bash.
- Python: `3.13.17`.
- pytest: `9.1.1`.
- Git: `2.56.0.windows.4`.

## 2. Kiểm chứng baseline

Lệnh chạy từ repository root, sau khi kích hoạt virtualenv backend:

```bash
mkdir -p work
ingestion_test_tmp="$(mktemp -d "$PWD/work/pytest-177-baseline-XXXXXX")"

python -m pytest backend/tests/unit/ingestion \
  --basetemp="$(cygpath -w "$ingestion_test_tmp")" \
  --tb=short -q \
  > work/issue177-unit-baseline.log 2>&1

ingestion_test_exit=$?
tail -n 30 work/issue177-unit-baseline.log
echo "Exit code: $ingestion_test_exit"
```

Kết quả thực tế: **222 passed in 4.22s**, exit code **0**.

Thông tin môi trường lưu tại `work/issue177-baseline.txt`; log tests lưu tại `work/issue177-unit-baseline.log`. Các file local này không đưa vào Git.

Đây là kết quả ingestion unit tests trên source baseline nêu trên; chưa phải lượt chạy PostgreSQL integration tests hoặc demo W8.

## 3. Nội dung tiếp tục kiểm chứng

- Hoàn thiện rà soát dataset card, snapshot/corpus/sample pins và giới hạn license.
- Hoàn thiện hướng dẫn tái lập và phần giải thích demo retry, lỗi pipeline và idempotency.
- Bàn giao kết quả, review, CI và tích hợp PR.

Chưa đánh dấu các phần này hoàn tất chỉ từ kết quả unit tests.

## 4. Tài liệu kế thừa

- [Dataset card](../../dataset-card.md).
- [Contract incremental ingestion W6](../../contracts/ingestion-incremental-w6.md).
- [Hướng dẫn sample W7](../../guides/dataset-sample-142.md).
- [Hướng dẫn corpus metadata](../../guides/metadata-corpus-101.md).

Bằng chứng lịch sử được giữ theo source và môi trường của từng lượt chạy; không chuyển thành kết quả kiểm chứng mới của #177.

## 5. Đối chiếu source pipeline W8

Source đối chiếu: `f0b9962e9288bb6762d96522fbfba8d9cb183d29`.

Đã đọc và đối chiếu pipeline.py, db_writer.py và repository.py với contract incremental ingestion W6.

| Thành phần | Kết quả đối chiếu |
|---|---|
| Pipeline | Cache hit vẫn gọi persistence khi bật; preview thất bại không gọi persistence |
| Lỗi persistence | PersistenceError được ghi status=failed, stage=persistence, database_status=failed; batch tiếp tục asset kế tiếp |
| Transaction | DatabaseWriter tạo session/transaction riêng cho mỗi asset; commit khi thành công, rollback khi có exception |
| Báo lỗi DB | SQLAlchemyError được chuyển thành PersistenceError với thông báo cố định, không đưa SQL hoặc credentials vào report |
| Định danh | Upsert theo asset_id; từ chối xung đột source/source_id và thay đổi source identity |
| Metadata | Full-record update cho các trường METADATA_FIELDS, không phải PATCH; trường thiếu có thể thay metadata cũ bằng null hoặc danh sách rỗng |
| Guard index | Chỉ cập nhật bản ghi có source identity khớp và index_version là null |
| Trường được giữ | Khi cập nhật không ghi đè model_path, checksum model, model_version, index_version, created_at hoặc ingestion_status |
| Chạy lại | updated_at có thể thay đổi; idempotency không yêu cầu timestamp bất biến |
| Preview | Repository kiểm thông tin preview được truyền vào; không tự đọc file để kiểm checksum hoặc decode |
| Giới hạn | Không có retry DB tự động, đồng bộ payload Qdrant hoặc tự gán searchable |

Chưa phát hiện khác biệt cần sửa trong các phần source đã đọc so với contract W6.

Đây là kết luận rà source. Baseline ingestion unit tests đạt 222 passed trong 4,22 giây, exit code 0. PostgreSQL integration tests W8 đã đạt theo mục 6; demo tự động retry và pipeline ghi lỗi đã đạt theo mục 7–8. Phần hướng dẫn trình bày và bàn giao W8 tiếp tục được hoàn thiện.

### SourceAdapter, downloader và cache

Đã đọc và đối chiếu source_adapter.py, downloader.py và cache.py trên source baseline nêu trên.

- SourceAdapter chuẩn hóa đúng 18 trường, kiểm trường bắt buộc, kiểu dữ liệu và trùng asset_id/source pair sau trim. Bản ghi lỗi không chiếm định danh của bản ghi hợp lệ phía sau.
- Trường tùy chọn thiếu thành null; tags/formats thiếu hoặc null thành []; các phần tử được trim, bỏ rỗng và dedup, giữ thứ tự. ingestion_status thiếu/null/rỗng thành PENDING. Không tự suy đoán license.
- Kiểm URL tại SourceAdapter chỉ kiểm cú pháp, không xác nhận tài nguyên tồn tại. Downloader áp dụng nguồn preview HTTPS được phép.
- Downloader giới hạn preview 2 MiB, JPEG/PNG/WEBP và tối đa 4096 px mỗi chiều; verify/decode và tính SHA-256 trước khi lưu file.
- Retry preview mặc định tối đa 3 lần, bao gồm lần đầu; chỉ retry lỗi được phân loại tạm thời. Khi thất bại, giữ số attempts và lỗi cuối.
- Pipeline chọn record cache theo asset_id/source/source_id. Cache kiểm trạng thái downloaded/skipped, URL khớp, đường dẫn trong output root, file/checksum và decode; hợp lệ trả attempts=0.
- Record failed trong báo cáo trước không được loader cache tiếp nhận; không cam kết lần chạy lại sau lỗi persistence sẽ tránh tải lại ảnh.

Chưa phát hiện khác biệt cần sửa so với contract trong các phần đã đối chiếu. Đây là kết luận rà source, chưa phải lượt tải preview hoặc kiểm chứng PostgreSQL mới.

## 6. PostgreSQL integration tests W8

- Source: `f0b9962e9288bb6762d96522fbfba8d9cb183d29`.
- Test file: `backend/tests/integration/test_ingestion_incremental.py`.
- Kết quả: **8 passed in 3.05s**, exit code **0**, không có test skipped.
- PostgreSQL: `18.6`.
- Python: `3.13.17`; pytest: `9.1.1`.
- SQLAlchemy: `2.1.5`; psycopg: `3.3.6`; Pillow: `13.0.0`.
- Database: `test_issue101`; mỗi test sử dụng schema UUID cô lập do helper quản lý và dọn khi kết thúc.
- PostgreSQL thật; preview là fixture, không gọi mạng/model/Qdrant.

Phạm vi đã kiểm chứng:

- Từ chối cập nhật asset đã index và bảo toàn toàn bộ bản ghi.
- Lỗi constraint PostgreSQL sau insert làm rollback asset đó; batch vẫn lưu asset tiếp theo.
- Cache hit vẫn cập nhật metadata qua DatabaseWriter thật.
- Full-record update với omitted/null/empty, giữ protected fields và chạy lại không tạo asset trùng.
- Từ chối xung đột asset_id hoặc source/source_id, bảo toàn bản ghi hiện có.

Log local: `work/issue177-integration-tests.log`.
Thông tin môi trường: `work/issue177-integration-environment.txt`.
Hai file giữ ngoài Git.

Kết quả không chứng minh đồng bộ PostgreSQL–Qdrant, tải preview thật hoặc asset đã searchable. Demo tự động retry và pipeline ghi lỗi đã đạt theo mục 7–8; phần hướng dẫn trình bày và bàn giao tiếp tục được hoàn thiện.

## 7. Demo tự động retry preview W8

Đã chạy riêng các tests hiện có trong test_downloader.py:

- test_retry_succeeds_after_temporary_failure.
- test_retry_stops_at_limit_and_keeps_last_error.
- test_permanent_failure_is_not_retried: hai trường hợp ảnh hỏng và HTTP 404.
- test_http_503_is_retried.

Kết quả: **5 passed**, exit code **0**.

Assertions kiểm chứng lỗi tạm thời rồi thành công ở lần thứ hai; dừng sau tối đa 3 lần và giữ lỗi cuối; lỗi vĩnh viễn không retry; HTTP 503 được retry.

Download và sleep được giả lập. Đây là demo tự động cơ chế retry, không phải tải preview thật hoặc kiểm chứng độ ổn định mạng. Các tests này đã nằm trong baseline 222 tests, không cộng thành số tests mới.

Log, môi trường và exit code được lưu riêng trong thư mục work/issue177-retry-demo-* của lượt chạy; không đưa output local vào Git.

## 8. Demo tự động pipeline ghi lỗi W8

Đã chạy riêng ba tests hiện có:

- test_pipeline.py::test_failed_asset_does_not_stop_remaining_assets.
- test_pipeline.py::test_database_failure_does_not_stop_remaining_assets.
- test_pipeline_incremental.py::test_cache_hit_persistence_failure_is_reported_and_batch_continues.

Kết quả: **3 passed**, exit code **0**.

Đã đọc các report JSON thực tế do pipeline tạo trong thư mục pytest của lượt demo. Kiểm tra report **PASS**, exit code **0**, có đủ lỗi stage preview và persistence.

| Kịch bản | Hành vi được kiểm chứng |
|---|---|
| Preview thất bại | Asset được ghi failed, giữ attempts và lỗi cuối; các asset còn lại tiếp tục |
| Persistence thất bại sau preview thành công | Ghi stage=persistence và database_status=failed; giữ thông tin preview, tiếp tục batch |
| Persistence thất bại khi cache hit | Giữ preview_status=skipped và attempts=0; asset tiếp theo vẫn được xử lý thành công |

Pipeline và bước ghi report chạy thật; download và persistence được giả lập trong các tests này. Không dùng kết quả này để chứng minh rollback PostgreSQL thật; phần đó được kiểm chứng riêng tại mục 6.

Log môi trường, pytest, exit code, report JSON và report-summary.log nằm trong thư mục work/issue177-pipeline-demo-* của lượt chạy, giữ ngoài Git.

Ba tests này đã nằm trong baseline 222 ingestion tests; đây là lượt chạy riêng để minh họa hành vi, không phải ba tests mới.

## 9. Hướng dẫn tái lập và trình bày demo

### Chuẩn bị

Chạy từ repository root trong Git Bash trên Windows:

```bash
source backend/.venv/Scripts/activate
mkdir -p work

git rev-parse HEAD
git status --short --branch
python --version
python -m pytest --version
```

Ghi source và trạng thái working tree của lượt chạy mới. Không gán kết quả lịch sử cho SHA khác.

Các demo unit tests bên dưới không cần PostgreSQL, mạng, model hoặc Qdrant. Mỗi lượt tạo thư mục output riêng trong work/.

### Demo retry preview

```bash
retry_dir="$(mktemp -d "$PWD/work/issue177-retry-reproduce-XXXXXX")"

python -m pytest \
  backend/tests/unit/ingestion/test_downloader.py::test_retry_succeeds_after_temporary_failure \
  backend/tests/unit/ingestion/test_downloader.py::test_retry_stops_at_limit_and_keeps_last_error \
  backend/tests/unit/ingestion/test_downloader.py::test_permanent_failure_is_not_retried \
  backend/tests/unit/ingestion/test_downloader.py::test_http_503_is_retried \
  --basetemp="$(cygpath -w "$retry_dir/pytest-tmp")" \
  --tb=short -v \
  > "$retry_dir/tests.log" 2>&1

retry_exit=$?
cat "$retry_dir/tests.log"
echo "Exit code: $retry_exit"
```

Kỳ vọng 5 passed và exit code 0. Nếu khác, giữ log và điều tra, không ghi demo đạt.

Khi trình bày, mở các tests tương ứng và giải thích assertions:

1. Lỗi tạm thời lần đầu, thành công lần hai: attempts=2.
2. Lỗi liên tục: dừng ở max_attempts=3, giữ lỗi cuối.
3. Ảnh hỏng hoặc HTTP 404: một lần thử, không retry.
4. HTTP 503: retry rồi thành công.

Download và sleep được giả lập; các assertions kiểm số lần gọi và khoảng chờ yêu cầu, không phải thời gian chờ thực tế.

### Demo pipeline ghi lỗi

```bash
pipeline_dir="$(mktemp -d "$PWD/work/issue177-pipeline-reproduce-XXXXXX")"

python -m pytest \
  backend/tests/unit/ingestion/test_pipeline.py::test_failed_asset_does_not_stop_remaining_assets \
  backend/tests/unit/ingestion/test_pipeline.py::test_database_failure_does_not_stop_remaining_assets \
  backend/tests/unit/ingestion/test_pipeline_incremental.py::test_cache_hit_persistence_failure_is_reported_and_batch_continues \
  --basetemp="$(cygpath -w "$pipeline_dir/pytest-tmp")" \
  --tb=short -v \
  > "$pipeline_dir/tests.log" 2>&1

pipeline_exit=$?
cat "$pipeline_dir/tests.log"
echo "Exit code: $pipeline_exit"

find "$pipeline_dir/pytest-tmp" -type f \
  \( -name 'report.json' -o -name 'persistence-failure.json' \) -print
```

Kỳ vọng 3 passed và exit code 0. Mở các report JSON được liệt kê để trình bày:

- Preview lỗi: status=failed, stage=preview, attempts và lỗi cuối; asset tiếp theo vẫn thành công.
- Persistence lỗi: stage=persistence, database_status=failed; thông tin preview vẫn được giữ.
- Cache hit gặp lỗi persistence: preview_status=skipped, attempts=0; không hiểu cache hit là DB đã lưu.

Pipeline và ghi report chạy thật; download/persistence trong nhóm này là giả lập.

### Demo idempotency và PostgreSQL

Tái sử dụng mục “Integration tests PostgreSQL” trong [contract W6](../../contracts/ingestion-incremental-w6.md), chạy trên database test_issue101 với schema UUID cô lập.

Lượt W8 tại mục 6 đã đạt 8 tests. Khi trình bày, mở test_full_record_update_preserves_protected_fields_and_reruns để giải thích chạy lại không tạo asset trùng và giữ protected fields; mở test_cache_hit_updates_metadata_through_real_database_writer để giải thích cache hit vẫn cập nhật metadata.

Idempotency được kiểm trên bản ghi và metadata; updated_at có thể thay đổi. Không suy ra retry DB tự động hoặc đồng bộ Qdrant.

Kết quả tests tự động không tự xác nhận đã có buổi trình bày hoặc bên nhận đã nghiệm thu.

### Output và dọn tài nguyên

Logs, reports và thư mục pytest giữ trong work/, không đưa vào Git. PostgreSQL helper quản lý schema tạm của tests; không xóa database hoặc dữ liệu dùng chung để dọn demo.

## 10. Kiểm tra frozen manifests W8

Đã kiểm raw SHA-256 của hai manifest và đối chiếu với dataset card:

- objaverse_200.json: đủ 200 records, 200 asset IDs và 200 source pairs duy nhất.
- home-interior-354-v1/assets_354.json: đủ 354 records, 354 asset IDs và 354 source pairs duy nhất.
- Hai hashes giữ nguyên giá trị tham chiếu tại dataset card.
- Kết quả kiểm tra PASS, exit code 0.

Đây là kiểm tra manifest local; không xác nhận preview, DB hoặc index hiện hành đã khớp.
