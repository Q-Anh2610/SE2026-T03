# Rà soát SRS và kiến trúc W8 — Issue #172

> Nội dung rà soát 03/12 bên dưới giữ như lịch sử. Bổ sung 05/12 ở cuối ghi
> bàn giao evaluation đã tích hợp; các kết quả kiểm ban đầu không đổi source.

Ngày 03/12/2026, nhánh `docs/172-w8-srs-architecture`, source đối chiếu develop
`f0b9962e9288bb6762d96522fbfba8d9cb183d29`. Đây là kiểm tra tài liệu và contract
trên source hiện có; không là nghiệm thu release hoặc lượt chạy model mới.

## Thay đổi và nguồn đối chiếu

- Cập nhật [SRS](../srs.md) từ W1 v0.1 sang W8 v0.2, giữ FR-01…FR-11 và
  UC-01…UC-04, bổ sung FR-12 reindex/UC-05 detail/UC-06 admin. Quyết định đã
  triển khai thay các ghi chú W1 để mở; không coi chi tiết mới là trích PDF.
- Thêm [kiến trúc](../architecture/system-overview.md) vào thư mục trước đó chỉ
  có `.gitkeep`: thành phần, deployment/modes, sequence search/commit, dữ liệu,
  ingestion/jobs/reindex, runtime/evaluation và observability.
- Thêm liên kết đầu mối tại [docs index](../README.md), không viết lại reports
  lịch sử hoặc sửa runtime/contract/OpenAPI/ADR/frozen inputs.
- Đọc routers, settings, orchestration search, DB dependencies/event/feedback,
  models, retrieval/bootstrap/filters, frontend detail/admin/client và nginx/Compose.
  Đối chiếu [API v1](../contracts/api-v1.md), các contract chuyên biệt và bốn
  OpenAPI exports; không suy tính năng chỉ từ tên endpoint.
- [#161 handoff](../guides/issue161-w8-retrieval-handoff.md) làm nguồn pins,
  policy và model/index; [#128 quality](../evaluation/issue128-w6-test-benchmark.md),
  [#150 performance](../evaluation/issue150-w7-performance.md),
  [#149 E2E](../guides/e2e-search-w7.md), [UI W6/W7](w6-search-navigation.md),
  [ingestion W6](../contracts/ingestion-incremental-w6.md) và
  [#142 sample](../guides/dataset-sample-142.md) làm nguồn bằng chứng có phạm vi.

## Kiểm tra local

Kiểm bằng Python venv backend hiện có, không cài dependency mới. Helper rà soát
đặt ngoài Git, dùng import/source/JSON và assertions; không bổ sung suite tests
mirror cho thay đổi tài liệu. Phần import không mở lifespan hoặc chạy server.

| Kiểm tra | Cách thực hiện / kết quả |
|---|---|
| OpenAPI hiện trạng | **Đạt 4/4**: gọi `app.export_openapi.contract_app(...).openapi()` trong bộ nhớ, so semantic JSON với 4 exports; không ghi lại exports. Đối chiếu 9 routes/preset, HTTP success codes, AdminKey và không quảng bá 422 |
| Giới hạn/validation | **Đạt**: import constants upload; kiểm 5 MiB/4096 px; Pydantic kiểm trim/defaults, query rỗng/quá 500, limit=51/bool, page chuỗi và min>max bị từ chối; kiểm jobs defaults và settings mock/reindex |
| Frozen config | **Đạt**: đọc raw bytes, đối chiếu SHA-256 `1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5`; không normalize hoặc ghi ngược |
| Markdown | **123 local links tồn tại**; FR/UC IDs, code fences, trailing whitespace và scope 4 files đạt. Hai sơ đồ Mermaid được rà source; chưa render bằng Mermaid parser/browser |
| Git | **Đạt**: `rtk proxy git diff --check`; kiểm branch/source và diff chỉ gồm SRS, architecture, docs index và báo cáo này |

Để lặp kiểm OpenAPI từ `backend/`, import `contract_app` trong
[exporter](../../backend/app/export_openapi.py), lần lượt dùng modes
mock/mock/mock, service/mock/mock, service/service/mock và
service/service/database, rồi so `.openapi()` với JSON tương ứng ở `docs/`.
Không cần gọi `main()` vì hàm đó ghi lại file export; không chạy lifespan.
Lệnh đọc/check không chứng minh DB/model/index hoặc semantic stack sẵn sàng.

Helper hoàn thành với exit 0; output của lượt kiểm giữ tại
`data/processed/issue172/verification-20261203.log` ngoài Git.

## Phụ thuộc, giới hạn và review còn chờ

- #161 của Chi đã đóng; dữ liệu/provenance #142 và UI #151 đã bàn giao.
  Không cần chờ thêm code để mô tả hiện trạng tích hợp này.
- #167 của Khuê còn mở và chưa có comment bàn giao tại lần kiểm GitHub ngày
  03/12. Đã dẫn reports #128/#150 hiện có; đối chiếu bản tổng hợp W8 khi công bố,
  không tự đặt số liệu hoặc nói evaluation W8 đã nghiệm thu.
- Mục tiêu kế hoạch 1.000–3.000 asset, SLA, ngân sách storage, chứng nhận
  accessibility và khả năng tiếng Việt chưa được xác nhận bởi các báo cáo đang
  dùng. SRS giữ mục tiêu/giới hạn tách khỏi số đo thực tế.
- Không chạy pytest ứng dụng, Docker, DB integration, model inference, E2E hoặc
  benchmark mới ở #172 vì diff chỉ tài liệu. Các số tests/metric của owner trong
  source dẫn vẫn thuộc lượt và provenance gốc, không phải kết quả của #172.
- Cần Duy review mô tả UI, Huyền review ingestion khi liên quan, Chi review
  model/index và Khuê review phạm vi metric/reproduction; chưa ghi các thành viên
  đã xác nhận. Có thể review theo phạm vi trên cùng PR, không buộc tạo comment giả.
- PR/CI/approval/merge và checklist Issue chưa được thực hiện từ thay đổi local
  này. Không tự đóng #172, #167 hoặc M7; nghiệm thu candidate/main/release theo
  #169/#170/#174 riêng. Nếu source đổi, cập nhật phần tài liệu bị ảnh hưởng.

## Bổ sung sau tích hợp evaluation — 05/12/2026

PR #176 đã merge tại `d8947c0032f3945029552cb7d72eea5415ad8976`;
PR #175 đã merge tại `de7a7f356825f5a8e58a7b1bd7a1c66bf2d92f34`.
Source đối chiếu cho bổ sung này là develop `fa2c4598a52d72cd345e766815badcd8cc1ab8ca`.
Đã liên kết [báo cáo tổng hợp #167](../evaluation/issue167-w8-evaluation-report.md)
và [runbook tái lập/demo](../guides/evaluation-reproducibility-w8.md) tại SRS
FR-11/mục 7–8 và kiến trúc mục 7 theo
[phản hồi của Khuê](https://github.com/Q-Anh2610/SE2026-T03/pull/175#issuecomment-7372063228).
Ghi chú còn chờ #167 phía trên chỉ phản ánh thời điểm rà soát cũ.

Chi/Huyền/Duy/Khuê đã đối chiếu theo phạm vi tại PR #175; Chi gửi Approve.
Các phản hồi này không chứng minh chạy lại model/benchmark hoặc kiểm candidate
mới. Kết quả 123 links/OpenAPI ở phần trước vẫn thuộc lượt rà soát ban đầu.
PR bổ sung #174 cần review/CI riêng trước tích hợp; chưa phát hành từ tài liệu này.
