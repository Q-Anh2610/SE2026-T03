# Tài liệu dự án

- [A5 — PostgreSQL/API snapshot 1.000 #201](guides/issue201-snapshot1000-db.md):
  offline ingestion, DB test/reader và SQL bàn giao #205;
  [bằng chứng nạp/chạy lại/API](evidence/issue201-snapshot1000-db.md), còn chờ index C5 để đối chiếu.

- [A4 — CLIP threshold và contract D3 #221](guides/issue221-clip-threshold-api.md):
  trạng thái/query language, scope C4, persistence và cấu hình opt-in;
  [bằng chứng HTTP/DB](evidence/issue221-clip-threshold-api.md).

- [API CLIP+E5/RRF A3 — #215](guides/issue215-text-rrf-api.md): contract,
  config opt-in, migration provenance, OpenAPI và bàn giao D2;
  [smoke HTTP/DB thật](evidence/issue215-text-rrf-api.md).

- [Service text CLIP+E5/RRF C3 - #198](guides/issue198-text-rrf-service.md):
  factory/pins W6, lifecycle, output/errors và interface bàn giao A3;
  chưa kích hoạt HTTP hoặc đổi default.

- [Release notes v1.0.0](release/v1.0.0.md): đã phát hành 11/12/2026 tại `6838392`,
  có link release và asset kiểm chứng. [Known issue 503](release/issue170-503-known-issue.md)
  phân biệt bản gốc với bản vá sau phát hành.
  [Trạng thái release #174 hiện hành](release/w8-candidate-handoff.md#9-chốt-phát-hành-và-cập-nhật-sau-v100--16122026)
  ghi SHA/PR/CI và phân biệt bằng chứng lịch sử với trạng thái hiện tại;
  các mục readiness/demo bên dưới liên kết tới hồ sơ gốc theo ngày của từng lượt.
- [Demo offline trên laptop](guides/offline-demo-v1.md): chuẩn bị model/ảnh/DB/index,
  phục vụ preview local và phân biệt source release với cấu hình riêng của laptop.
- [Diễn tập offline 16/12](evidence/issue207-offline-v1-demo.md): summary 20/20 E2E,
  kiểm ảnh và audit DB, giữ rõ cách chặn mạng mô phỏng và giới hạn.
- [Kiểm chứng local bổ sung #174 — 10–11/12](evidence/issue174-local-verification-20261211.md):
  regression, Docker và E2E thật/audit đạt ở các lượt cuối; giữ các lỗi ban đầu,
  binding khác #170 và các điều kiện phát hành còn mở.

- [SRS bản đối chiếu W8](srs.md): phạm vi, yêu cầu, use cases và bằng chứng; `requirements/` dành cho tài liệu yêu cầu bổ sung.
- [Kiến trúc hệ thống W8](architecture/system-overview.md): thành phần, luồng search/feedback/ingestion/reindex, persistence và giới hạn.
- [Rà soát tài liệu #172](evidence/issue172-srs-architecture-review.md): source đối chiếu, kiểm tra và các bàn giao/review còn chờ.
- `contracts/`: API/schema dùng chung giữa backend, frontend và evaluation.
- `adr/`: quyết định kỹ thuật đã chốt, có lý do và tradeoff.
- `guides/`: hướng dẫn dựng/chạy/vận hành dựa trên lệnh thực tế.
- [E2E search W7 — #149](guides/e2e-search-w7.md): stack thật, manifests và desktop/mobile;
  [kết quả local và lỗi lịch sử](evidence/issue149-w7-search-e2e.md).
- [Nghiệm thu kỹ thuật candidate W8 — #169](release/issue169-candidate-readiness.md): runtime `2c245ae`, 20/20 E2E sau sửa selector harness, cold-first và audit DB/Qdrant; còn gate dựng độc lập/review, [evidence](evidence/issue169-w8-rc-checks.json).
- `evaluation/`: báo cáo thí nghiệm có kết quả thật.
- [Báo cáo tổng hợp evaluation W8 — #167](evaluation/issue167-w8-evaluation-report.md): validation/test, metric và mẫu số, source/model/index, performance và giới hạn; [tái lập/demo](guides/evaluation-reproducibility-w8.md), [kiểm chứng offline](evidence/issue167-w8-evaluation-checks.md).
- [Benchmark W2/W3](evaluation/home-interior-text-v2-keyword-baseline.md): trạng thái bộ query/qrels đã khóa, phép đo keyword diagnostic và phần CLIP text retrieval còn chờ trên snapshot nội thất.
- [Báo cáo so sánh ban đầu W5 — #105](evaluation/issue105-w5-initial-comparison.md): CLIP/E5/RRF trên validation đã bàn giao ở #91, giới hạn ảnh và checklist kiểm chứng; xem [các bước thực hiện](guides/issue105-w5-evaluation-report.md).
- [Bàn giao retrieval W8 - #161](guides/issue161-w8-retrieval-handoff.md): source/model/index, [tổng kết và giới hạn](evaluation/issue161-retrieval-summary.md), [demo HTTP đã chạy](guides/issue161-search-demo.md), [evidence 01/12](evidence/issue161-demo-20261201.json) và [kiểm chứng/trạng thái](evidence/issue161-w8-status.md).
- [ADR W6 — cấu hình CLIP/E5 RRF k=20](adr/0001-w6-retrieval-config.md): lựa chọn từ validation, latency tradeoff và pins; [kiểm tra/bàn giao trước test](guides/issue114-w6-freeze.md).
- [Quy trình gán nhãn benchmark](evaluation/benchmark-labeling.md): tiêu chí relevance, split và cách khóa benchmark.
- [Tiến độ theo tuần](weekly-progress.md): phần đã hoàn thành và việc chuyển tiếp giữa các tuần.
- `contributions.md`: ghi đóng góp thực tế khi có; không tạo thành tích mẫu.
- `BRANCHING.md`: quy trình Git.
- [CI release W8 — #168](guides/release-ci-w8.md): bảng kiểm PR/release/main,
  required checks quan sát trên GitHub và cách chạy lại, xác minh đúng SHA.
- `STRUCTURE.md`: cấu trúc repository.
- [Chuẩn bị demo API/DB W8 — #173](evidence/issue173-api-db-demo.md): walkthrough
  CLIP/PostgreSQL thật, kết quả kỹ thuật và kịch bản trực tiếp trình bày còn chờ.

Benchmark `home-interior-text-v2` đã khóa 70 query tiếng Anh và 14.000 qrels trên snapshot `home-interior-clear-200-v3`. Phép đo keyword cũ là diagnostic. Validation W5 28 query và held-out W6 42 query có báo cáo riêng; [tổng hợp W8](evaluation/issue167-w8-evaluation-report.md) dẫn raw/provenance và phân biệt các lượt, không gộp thành một phép đo đủ 70 query hoặc gán kết quả RRF cho API CLIP baseline.
