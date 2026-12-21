# ROADMAP - AI-04: Semantic Search cho thư viện 3D assets

Phiên bản: 1.0 | Ngày: 08/10/2026 | Nhóm: 5 người | Thời gian: 8 tuần + 2 tuần dự phòng.

Mục 1–9 giữ kế hoạch triển khai ban đầu. Trạng thái thực hiện và phần còn cần hoàn thiện được đối chiếu tại mục 10, cập nhật ngày **16/12/2026**, bổ sung trạng thái đầu việc ngày **21/12/2026**. Mỗi kết luận hoàn thành dẫn đến bằng chứng tương ứng; các kết quả kiểm thử giữ nguyên source và phạm vi của từng lượt chạy. Xác nhận rubric môn học trước khi chốt yêu cầu cuối.

## 1. Mục tiêu và phạm vi

Web tìm asset 3D bằng văn bản hoặc ảnh, dựa trên metadata và ảnh preview. Có filters, chi tiết asset, giải thích dựa trên tín hiệu thực tế, feedback, ingestion theo batch và benchmark tái lập được.

### Bắt buộc

- Text search và image search; top K kết quả là asset duy nhất.
- Filters trên các thuộc tính có dữ liệu: danh mục, định dạng, số mặt, license.
- Asset detail: preview, metadata, nguồn, tác giả/license và liên kết hợp lệ.
- Ingestion: chuẩn hóa, checksum, chống trùng, retry, trạng thái lỗi theo asset.
- Feedback phù hợp/không phù hợp gắn search event và phiên bản cấu hình.
- Keyword baseline, embedding baseline, Recall@K benchmark, dataset card, batch pipeline tests và model/index versioning.
- Môi trường chạy local bằng Docker Compose và hướng dẫn dựng từ máy sạch.

### Ngoài MVP

Không huấn luyện foundation model, sinh mesh, phân tích hình học trực tiếp, làm marketplace/thanh toán/chat. Viewer GLB, multi-view và caption tự động là mở rộng. Không đưa Elasticsearch/Supabase vào chỉ vì nhóm từng dùng ở dự án khác.

## 2. Hướng kỹ thuật

| Thành phần | Định hướng |
|---|---|
| UI | React + TypeScript + Vite; UI tiếng Việt |
| API | Python + FastAPI; OpenAPI là contract thực thi |
| Dữ liệu nghiệp vụ | PostgreSQL; migration có phiên bản |
| Vector | Qdrant; named vectors/payload filters |
| Embedding baseline | `openai/clip-vit-base-patch32` |
| Model cần thử | `google/siglip2-base-patch16-224` |
| Metadata retrieval tùy chọn | `intfloat/multilingual-e5-small` |
| Hợp nhất | RRF; cấu hình ứng viên/trọng số chỉnh trên validation |
| Thực thi batch | CLI/job runner đơn giản; chưa cần Celery/Redis nếu chưa có nhu cầu đo được |
| Chạy và kiểm thử | Docker Compose, pytest, frontend lint/typecheck/build, E2E luồng chính |

**Nguyên tắc chọn model:** CLIP trước để có luồng hoàn chỉnh. Thử SigLIP 2 trên cùng benchmark. E5 + fusion chỉ giữ nếu cải thiện đủ để bù chi phí vận hành. Model cuối là kết quả thí nghiệm, không phải quyết định sẵn rằng model mới hơn luôn tốt hơn.

### Luồng dữ liệu

1. Source adapter → manifest → metadata chuẩn hóa → tải/kiểm tra ảnh.
2. Ghi asset/status PostgreSQL; encoder tạo embedding theo batch.
3. Upsert Qdrant và ghi index version; chỉ asset index thành công được đánh dấu searchable.
4. Query → validation → encoder → retrieval + filters → fusion/deduplication → result + explanation.
5. Feedback lưu cùng query/event, cấu hình retrieval và model/index version.

Metadata nghiệp vụ trong PostgreSQL là nguồn chính. Payload Qdrant phục vụ tìm kiếm; cập nhật/xóa asset phải có đồng bộ và khả năng retry. Không coi thao tác hai hệ lưu trữ là một transaction tự động.

## 3. Dataset và đánh giá

### Dataset chính

Objaverse 1.0 subset: bắt đầu 200 asset, mục tiêu 1.000-3.000 asset kiểm tra được thuộc một miền (nội thất/đồ gia dụng hoặc game props). Không tải toàn bộ dataset. Lọc nguồn/license rõ, preview tải được, metadata hữu ích. Ghi số lượng loại bỏ và lý do.

Nếu dữ liệu không đủ hoặc việc tải không khả thi ở tuần 1, cân nhắc ABO subset cho miền nội thất. Chỉ lấy sản phẩm có model 3D và ghép đúng ID ảnh/model. Ghi quyết định thay đổi trong ADR.

Các trường chuẩn: `asset_id`, `source`, `source_id`, `source_url`, `author`, `license`, `name`, `description`, `tags`, `category`, `thumbnail_path`, `model_path` nếu có, `formats`, `face_count` nếu biết, `checksum`, `ingestion_status`, `model_version`, `index_version`. Thuộc tính thiếu để null. Chuẩn hóa rõ `face_count` dùng đếm mặt hay tam giác; không diễn giải hai cách như nhau.

### Benchmark

- Mục tiêu 80-120 truy vấn: khoảng 60-80 text, 20-40 ảnh; điều chỉnh theo dữ liệu thực tế.
- Text có nhãn nhiều asset liên quan; relevance 0/1/2. Hai người kiểm tra nhãn được phân công.
- Ảnh tách tìm cùng ID và tìm asset tương tự; tránh dùng chính ảnh index làm toàn bộ truy vấn.
- Nhóm truy vấn gần trùng cùng một split; khoảng 40% validation / 60% test.
- Khóa test trước tối ưu. Không dùng test để chọn trọng số/model/threshold.
- Recall@5/10, nDCG@10; Hit@K cho cùng-ID; p50/p95 latency với máy và cách đo ghi rõ.
- Nếu nhãn chưa đầy đủ, công bố Recall theo tập nhãn đã biết và giới hạn việc đánh giá.
- So sánh keyword → CLIP → SigLIP 2 → model thị giác + E5/RRF. Multi-view là thí nghiệm riêng.
- Báo cáo riêng text/ảnh và tiếng Việt/tiếng Anh nếu có. Không bịa score hoặc đặt mục tiêu accuracy không có căn cứ.

## 4. Form thư mục ban đầu

| Đường dẫn | Trách nhiệm | Chủ trì |
|---|---|---|
| `frontend/src/app/` | Router/layout | Nguyễn Văn Duy |
| `frontend/src/features/search/` | Text/image query, filters, results | Nguyễn Văn Duy |
| `frontend/src/features/assets/` | Chi tiết asset | Nguyễn Văn Duy |
| `frontend/src/features/feedback/` | Feedback | Nguyễn Văn Duy |
| `frontend/src/features/admin/` | Job status, lỗi, reindex UI | Đoàn Thị Minh Khuê phối hợp Nguyễn Văn Duy |
| `frontend/src/components/`, `lib/api/`, `types/` | Thành phần/contract chung | Nguyễn Văn Duy + Vũ Nguyễn Quỳnh Anh |
| `frontend/tests/e2e/` | Luồng tích hợp trên web | Đoàn Thị Minh Khuê |
| `backend/app/api/`, `schemas/`, `core/` | API, DTO, cấu hình | Vũ Nguyễn Quỳnh Anh |
| `backend/app/db/`, `services/`, `migrations/` | Nghiệp vụ và persistence | Vũ Nguyễn Quỳnh Anh |
| `backend/app/ingestion/` | Source adapter, download, normalization, pipeline | Trịnh Thị Thu Huyền |
| `backend/app/embedding/` | Model adapter, batch encoding | Lê Thị Linh Chi |
| `backend/app/search/` | Vector store, retrieval, filters, fusion, explanation | Lê Thị Linh Chi |
| `backend/tests/unit/`, `tests/integration/` | Tests module và tích hợp | Chủ module + Đoàn Thị Minh Khuê |
| `evaluation/` | CLI, runner, metrics, configs, results, tests | Đoàn Thị Minh Khuê + Lê Thị Linh Chi |
| `data/manifests/`, `samples/`, `benchmark/` | ID, mẫu nhỏ, query/nhãn | Trịnh Thị Thu Huyền + Đoàn Thị Minh Khuê |
| `data/raw/`, `processed/`, `models/` | Dữ liệu local, không commit bulk | Trịnh Thị Thu Huyền |
| `scripts/`, `.github/` | Setup, smoke tests, CI và templates | Đoàn Thị Minh Khuê + chủ module |
| `docs/`, `docs/adr/` | Tài liệu, quyết định, đóng góp | Cả nhóm |

File gốc: `README.md`, `ROADMAP.md`, `AGENTS.md`, `compose.yaml`, `.env.example`, `.gitignore`. Bản hướng dẫn giao dưới tên `AGENT.md`; đổi tên thành `AGENTS.md` trước khi dùng Codex. Chỉ tạo file/module cần cho Issue hiện tại.

## 5. Phân công và đóng góp thực chất

| Thành viên | Sở hữu đầu ra kỹ thuật | Phối hợp/review |
|---|---|---|
| Vũ Nguyễn Quỳnh Anh | API nghiệp vụ, DB/migrations, điều phối tích hợp | Nguyễn Văn Duy API/UI, Đoàn Thị Minh Khuê release |
| Trịnh Thị Thu Huyền | Pipeline ingestion, dataset snapshot, batch tests | Lê Thị Linh Chi schema/index, Đoàn Thị Minh Khuê chất lượng dữ liệu |
| Lê Thị Linh Chi | Encoder adapters, retrieval, filters, fusion, index versioning | Trịnh Thị Thu Huyền dữ liệu, Đoàn Thị Minh Khuê benchmark |
| Nguyễn Văn Duy | UI tìm kiếm/detail/feedback, API client | Vũ Nguyễn Quỳnh Anh contract, Đoàn Thị Minh Khuê admin/E2E |
| Đoàn Thị Minh Khuê | Evaluation CLI, admin job UI, CI/Docker/E2E | Lê Thị Linh Chi metric, Vũ Nguyễn Quỳnh Anh jobs/release |

Mỗi người đều có code, tests và tài liệu phần mình. Vũ Nguyễn Quỳnh Anh không chỉ quản lý; Đoàn Thị Minh Khuê không chỉ viết báo cáo. Người chủ trì thư mục không có quyền độc quyền sửa.

## 6. Milestones theo tuần

Mỗi nhiệm vụ dưới đây chuyển thành Issue có owner, reviewer, dependencies và acceptance criteria. Chia nhiệm vụ lớn thành PR nhỏ, tích hợp được; không yêu cầu một PR chứa toàn bộ công việc của một tuần.

### W1 / M0 - Chốt phạm vi và kiểm chứng môi trường

- Vũ Nguyễn Quỳnh Anh: SRS/use cases, FastAPI skeleton, asset schema, draft API contract.
- Trịnh Thị Thu Huyền: source reader, 200-ID manifest, kiểm tra metadata/thumbnail/license.
- Lê Thị Linh Chi: CLIP proof of concept trên 20-50 ảnh; đo encoding trên máy thực tế.
- Nguyễn Văn Duy: React skeleton và search UI mock theo contract.
- Đoàn Thị Minh Khuê: CI lint/smoke, Docker khung, evaluation CLI skeleton và kế hoạch nhãn.
- Gate: prototype nhỏ chạy; quy mô dữ liệu khả thi; lựa chọn ngôn ngữ truy vấn được ghi rõ.

### W2 / M1 - Dữ liệu và baseline

- Vũ Nguyễn Quỳnh Anh: migration, list/detail API, error format, pagination.
- Trịnh Thị Thu Huyền: batch download/cleaning, checksum, retry, chống trùng.
- Lê Thị Linh Chi: CLIP batch, Qdrant index và keyword baseline đơn giản.
- Nguyễn Văn Duy: list/detail nối API, filters UI mock.
- Đoàn Thị Minh Khuê: metric CLI bản đầu, tests metric, admin status UI mock và fixtures.
- Gate: 200 asset có trạng thái, chạy lại pipeline không trùng; baseline có kết quả đo thử.

### W3 / M2 - Text search xuyên suốt

- Vũ Nguyễn Quỳnh Anh: API text search gọi search service; search event schema.
- Trịnh Thị Thu Huyền: tăng dữ liệu; batch tests cho ảnh hỏng, thiếu trường, chạy lại.
- Lê Thị Linh Chi: text-to-preview retrieval, filters và index manifest.
- Nguyễn Văn Duy: tìm text thật, loading/empty/error, nguồn asset trên detail.
- Đoàn Thị Minh Khuê: smoke text search, báo cáo baseline; hoàn thiện UI trạng thái job và tests độc lập với fixtures được ghi nhãn rõ. Kết nối jobs/status API thật chuyển sang W5 vì backend chưa có endpoint và nguồn trạng thái chưa được chốt.
- Gate: text search trên web dùng dữ liệu thật; tag `v0.1.0` sau review.

### W4 / M3 - Image search và khóa dữ liệu đánh giá

- Vũ Nguyễn Quỳnh Anh: image upload API, validation kích thước/định dạng, feedback API.
- Trịnh Thị Thu Huyền: dataset snapshot, loại trùng và kiểm tra độ phủ danh mục.
- Lê Thị Linh Chi: image retrieval; adapter SigLIP 2 để so sánh.
- Nguyễn Văn Duy: upload preview, filters thật, feedback UI.
- Đoàn Thị Minh Khuê: image/filter E2E, latency, nhãn và khóa tập test.
- Gate: hai luồng chạy; tập đánh giá/manifest được version hóa.

### W5 / M4 - MVP đầy đủ

- Vũ Nguyễn Quỳnh Anh: explanation response, jobs/reindex API theo runner đã chọn, nghiệp vụ tests; phối hợp Huyền/Chi chốt nguồn trạng thái ingestion/indexing và contract read-only jobs/status API cần cho #70.
- Trịnh Thị Thu Huyền: dataset card, cập nhật metadata và đồng bộ payload.
- Lê Thị Linh Chi: E5/RRF thử nghiệm trên validation, dedup theo asset.
- Nguyễn Văn Duy: explanation/feedback hoàn chỉnh, xử lý trạng thái cần thiết.
- Đoàn Thị Minh Khuê: hoàn tất kết nối admin jobs/status UI với API thật theo contract/backend endpoint đã bàn giao ở #70; kiểm thử tích hợp/smoke với dữ liệu trạng thái thật, cùng admin reindex UI và báo cáo so sánh ban đầu. Phạm vi này không bao gồm tạo job, retry job hoặc triển khai reindex API.
- Gate: chức năng bắt buộc hoàn chỉnh; tag `v0.5.0`; ngừng thêm tính năng lớn.

### W6 / M5 - Chọn cấu hình và sửa lỗi

- Vũ Nguyễn Quỳnh Anh: sửa API/DB, logging và tác vụ lỗi.
- Trịnh Thị Thu Huyền: dữ liệu gây lỗi, incremental update tests.
- Lê Thị Linh Chi: chọn model/fusion trên validation; ghi ADR và đóng băng cấu hình.
- Nguyễn Văn Duy: sửa UI sau user testing, component tests phù hợp.
- Đoàn Thị Minh Khuê: chạy test benchmark sau khi cấu hình khóa, integration CI, lỗi có bước tái hiện.
- Gate: decision record có chất lượng, latency và chi phí vận hành; báo cáo test không dùng để chỉnh lại cấu hình.

### W7 / M6 - Tái lập và ổn định

- Vũ Nguyễn Quỳnh Anh: API docs, release integration và lỗi ưu tiên.
- Trịnh Thị Thu Huyền: script dataset mẫu, license/attribution, manifest checks.
- Lê Thị Linh Chi: rebuild index, pin revision, search regression.
- Nguyễn Văn Duy: responsive/accessibility cơ bản, tài liệu UI.
- Đoàn Thị Minh Khuê: Docker đầy đủ, dựng trên máy sạch, E2E và hiệu năng.
- Gate: thành viên không phải tác giả dựng hệ thống theo README; benchmark tái lập.

### W8 / M7 - Bản nộp

- Vũ Nguyễn Quỳnh Anh: release PR, SRS/architecture và tổng hợp đóng góp.
- Trịnh Thị Thu Huyền: chốt pipeline/card/tests, demo retry/idempotency.
- Lê Thị Linh Chi: chốt retrieval/model/index và demo hạn chế.
- Nguyễn Văn Duy: chốt UI, demo tìm kiếm/filter/feedback.
- Đoàn Thị Minh Khuê: chốt evaluation/CI, kiểm thử main và hướng dẫn chạy.
- Gate: tag `v1.0.0`; cả 5 demo phần mình; không còn lỗi nghiêm trọng ở luồng chính.

### W9-W10 / M8 - Tùy chọn

Chọn **một** mở rộng sau M7: multi-view retrieval hoặc viewer GLB. Trịnh Thị Thu Huyền data, Lê Thị Linh Chi retrieval, Vũ Nguyễn Quỳnh Anh API, Nguyễn Văn Duy UI, Đoàn Thị Minh Khuê benchmark/E2E. W10 dành sửa lỗi và phát hành. Nếu không đủ thời gian, giữ bản 8 tuần.

## 7. Git và review

- `main`: ổn định; `develop`: tích hợp; cả hai không push trực tiếp.
- Nhánh nhiệm vụ từ `develop`: `feat/<issue>-<task>`, `fix/`, `test/`, `chore/`, `docs/`.
- Chủ nhánh làm code; PR → develop cần một reviewer khác tác giả + CI đạt + comments giải quyết.
- Sau điều kiện đạt, tác giả hoặc người tích hợp merge; ưu tiên squash cho PR nhiệm vụ.
- PR develop → main do Vũ Nguyễn Quỳnh Anh và Đoàn Thị Minh Khuê điều phối; dùng merge commit; người khác review; tạo release tag.
- PR nhỏ thường 1-3 ngày; reviewer phản hồi trong một ngày làm việc; người khác thay nếu vắng.
- Chủ nhánh cập nhật develop và xử lý conflict cùng người sửa vùng liên quan.
- Không force push nhánh chung, không reset lịch sử để bỏ lỗi. Revert bằng PR nếu cần.
- Shared files: dependency/lockfile, migrations, compose, schema/API phải phối hợp owner.
- GitHub protections là cấu hình repo cần thực hiện, không được coi file Markdown đã tự áp dụng.

## 8. Điều phối tải và bằng chứng

Theo dõi thực hiện: [Tiến độ và điều phối theo tuần](docs/weekly-progress.md).

Ước lượng 1/2/3/5 points; >5 chia nhỏ. Mục tiêu khoảng 20% tải/người, cân theo thực tế; review/test/documentation được tính. Mỗi tuần: đầu tuần chọn việc, giữa tuần xử lý blocker, cuối tuần demo và cân lại.

Mục tiêu mỗi người có một PR thực chất/tuần và một review hữu ích khi có PR phù hợp. Không đếm commit làm KPI cứng, không tạo commit rỗng. Task dài dùng Draft PR, issue updates và pair work có ghi nhận.

`docs/contributions.md` dùng mẫu:

| Tuần | Thành viên | Issue/PR | Kết quả + kiểm thử | Review/hỗ trợ | Blocker/tải tuần tới |
|---|---|---|---|---|---|
| W1 | Vũ Nguyễn Quỳnh Anh; Trịnh Thị Thu Huyền; Lê Thị Linh Chi; Nguyễn Văn Duy; Đoàn Thị Minh Khuê (mỗi người một dòng) | Link thật | Bằng chứng thật | Link/ghi nhận | Ghi thực tế |

Không đánh dấu milestone hoàn thành nếu chưa có code/test/demo. Codex hỗ trợ kỹ thuật; mỗi người phải hiểu, kiểm tra và trình bày phần mình. Không giả danh người khác trong commit.

## 9. Definition of Done và bàn giao

- Acceptance criteria đạt; tests liên quan chạy; CI phù hợp đạt.
- API/schema/dependency thay đổi có docs và migration cần thiết.
- Không có secret, bulk dataset, cache hoặc model weights trong Git.
- Review xong, merge develop; cập nhật trạng thái bằng bằng chứng.
- README chỉ dẫn lệnh thực sự tồn tại, sample data và cách tạo index.
- Nộp dataset/model card, test plan, evaluation report, version manifest, release tag và đóng góp.

## 10. Tiến độ và phần cần hoàn thiện

### 10.1. Đối chiếu milestones ngày 16/12/2026

Trạng thái dưới đây ghi phần đã triển khai và giới hạn còn lại. Kết quả kiểm ở các tuần sau bổ sung bằng chứng cho chức năng hiện tại; ngày hoàn thành lịch sử vẫn theo [tiến độ tuần](docs/weekly-progress.md) và các PR gốc.

Mốc source đối chiếu của A2 #207 là develop `fd999b29f780565da8f72e12fcc565bd929fb947` và main `0d18ab66981f0728c8a825589f77cc9e21650ccc`. Kế thừa cập nhật #194, chỉ bổ sung trạng thái mới và phần tài liệu liên quan. Tag v1.0.0 vẫn ở `6838392`; các kết quả runtime được dẫn theo đúng SHA trong report gốc.

| Milestone | Tuần | Trạng thái thực tế | Bằng chứng và phần còn lại |
|---|---|---|---|
| M0 Prototype/contracts | 1 | Nền tảng đã tích hợp | [Tổng kết W1](docs/weekly-progress.md), [SRS](docs/srs.md), [contract API](docs/contracts/api-v1.md). Bản tổng kết giữ ghi chú về quy mô manifest/PoC ở thời điểm W1; dữ liệu và retrieval thật được kiểm ở các mốc sau. |
| M1 Dataset/baseline | 2 | Pipeline, API và baseline đã tích hợp | [Active dataset](data/ACTIVE_DATASET.md), [kiểm API asset](docs/guides/asset-api-verification.md), [bàn giao ingestion](docs/reports/issue177/ingestion-handoff-w8.md). Web mặc định dùng 200 asset; [snapshot 1.000](docs/evidence/issue199-snapshot-1000-verification.json) đã có DB, index và đánh giá riêng (21/12). |
| M2 Text search | 3 | Luồng tìm chữ thật đã có; thiếu tag trung gian | [Hướng dẫn API text](docs/guides/text-search-api.md), [demo retrieval](docs/guides/issue161-search-demo.md), [kiểm main mới](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7651037795). Chưa có tag v0.1.0; không tạo lại tag lịch sử chỉ để đủ bảng. |
| M3 Image search | 4 | Luồng tìm ảnh và dữ liệu đánh giá đã tích hợp | [Demo retrieval](docs/guides/issue161-search-demo.md), [evaluation W8](docs/evaluation/issue167-w8-evaluation-report.md), [kiểm main có bản vá](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7651037795). Có 20 truy vấn ảnh similarity. Sau v1.0.0, [C2 đã bổ sung so sánh CLIP/SigLIP 2](docs/evaluation/issue196-clip-siglip2-comparison.md); benchmark same-ID đã chốt ở #204. |
| M4 MVP | 5 | Các luồng MVP đã tích hợp; thiếu tag trung gian | [Tích hợp API W5](docs/guides/w5-api-integration.md), [SRS và truy vết chức năng](docs/srs.md), [kiểm UI/API/DB trên main](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7651037795). Chưa có tag v0.5.0. Phạm vi metadata/payload theo contract và báo cáo tương ứng, không suy thành đồng bộ mọi thay đổi DB–Qdrant. |
| M5 Model decision | 6 | Đã khóa cấu hình W6 và chạy test benchmark | [ADR 0001](docs/adr/0001-w6-retrieval-config.md), [benchmark test W6](docs/evaluation/issue128-w6-test-benchmark.md). Text evaluation chọn CLIP+E5/RRF k=20. C2 sau phát hành chọn SigLIP 2 trong phép so với CLIP, chưa so trực tiếp với RRF. HTTP/UI vẫn CLIP, chưa có SLA/ngân sách lưu trữ được nghiệm thu. |
| M6 Reproducibility | 7 | Có runbook, rebuild và bằng chứng tái lập trong phạm vi đã ghi | [Docker setup](docs/guides/docker-clean-setup-w7.md), [API reproducibility](docs/guides/api-reproducibility-w7.md), [evaluation reproducibility](docs/guides/evaluation-reproducibility-w8.md), [performance W7](docs/evaluation/issue150-w7-performance.md). Kiểm main mới dùng project/DB/volume/collection mới trên cùng máy và cache model có sẵn; không coi đó là máy độc lập hoặc cold-cache. |
| M7 Submission | 8 | v1.0.0 đã phát hành, các issue bàn giao W8 đã chốt | [Release notes](docs/release/v1.0.0.md), [đóng góp](docs/contributions.md), [#170 đã chốt](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7654837892), [#177 đã chốt](https://github.com/Q-Anh2610/SE2026-T03/issues/177#issuecomment-7686903866). #173/#174/#180 đã đóng. Giữ rõ nghiệm thu bằng văn bản của Huyền, không tự nhận cả năm người đã demo trực tiếp trên cùng main. |
| M8 Optional extension | 9–10 | Chưa triển khai, tùy chọn | Viewer GLB hoặc multi-view theo mục 6; nhóm chọn phạm vi trước khi mở issue. |

### 10.2. Phát hành và bản vá 503

- [v1.0.0](https://github.com/Q-Anh2610/SE2026-T03/releases/tag/v1.0.0) phát hành ngày **11/12/2026**, giữ tại `68383925165f819d5f6a8233d3aab9406e11c5b4`.
- [PR #191](https://github.com/Q-Anh2610/SE2026-T03/pull/191) đã merge vào develop; [PR #192](https://github.com/Q-Anh2610/SE2026-T03/pull/192) đã đưa bản vá lên main `7b5e5d6c7b3f0b0c245715c73b28476bbdc52528`. Bản vá thử thêm một lần đọc count khi gặp wrapped ReadTimeout, giữ timeout 5 giây mỗi lần. Lỗi tiếp tục vẫn trả 503 trước khi lưu search event.
- [Khuê kiểm main mới](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7651037795): 63 tests tập trung gồm 8 PostgreSQL; 20/20 E2E thật, một lượt, retries=0. Audit 26 events/10 receipts; Qdrant 200 points và versions khớp. Không cộng các nhóm tests giao nhau thành coverage mới.
- [Quỳnh Anh READY API/persistence](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7654370559) và [Chi READY retrieval/model/index](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7654526559) trên đúng main có bản vá. [Khuê đã tổng kết và đóng #170](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7654837892). A1 hoàn thành, không cần mở lại để xác nhận tiếp nhận.
- Nguyên nhân trực tiếp đã tái hiện là ReadTimeout tại qdrant_count. Nguyên nhân hạ tầng gây chậm chưa rõ. Nhánh phục hồi được kiểm bằng ca điều khiển; smoke main mới không phát sinh timeout tự nhiên. Giữ [known issue](docs/release/issue170-503-known-issue.md) và [bằng chứng điều tra](docs/evidence/issue170-count-timeout-recovery.md) theo mốc lịch sử; các câu chờ CI/review/merge ở phần kiểm local được đọc cùng cập nhật tích hợp tại đây.
- Chưa phát hành v1.0.1 tại thời điểm đối chiếu. Quỳnh Anh/Khuê quyết định bản vá tiếp theo theo quy trình release; không đổi tag v1.0.0.
- [PR #200](https://github.com/Q-Anh2610/SE2026-T03/pull/200) đã đưa #194 và #197 lên main `0d18ab6`. [C3 #198/#202](docs/guides/issue198-text-rrf-service.md) đã merge develop `fd999b2`, đã [bàn giao A3](https://github.com/Q-Anh2610/SE2026-T03/issues/198#issuecomment-7703744468), chưa tích hợp HTTP hoặc đổi default.
- Hồ sơ hiện hành ở [release notes](docs/release/v1.0.0.md), [tổng kết W8 và sau phát hành](docs/weekly-progress.md), [hướng dẫn demo offline](docs/guides/offline-demo-v1.md). Lượt diễn tập laptop riêng giữ source v1.0.0 và cấu hình/data local, không nhận là một bản deploy hoặc release mới.

### 10.3. Việc cần hoàn thiện và người phụ trách

Phân công dưới đây là đề xuất cho giai đoạn hoàn thiện. Mỗi đầu việc trong bảng có thể mở một issue riêng cho người phụ trách; những việc đã có issue tiếp tục ở số đó. Phần có điều kiện chỉ bắt đầu khi nhóm chọn triển khai. Không đổi frozen benchmark để khớp số liệu hoặc gộp kết quả của snapshot khác nhau.

| Việc / mức độ | Người phụ trách | Đầu ra để chốt và phụ thuộc |
|---|---|---|
| Chốt #170 — đã xong | Khuê | [Đã đóng sau review/tiếp nhận](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7654837892), giữ known issue hạ tầng và provenance. |
| Chốt #177 — đã xong | Huyền | [Đã đóng](https://github.com/Q-Anh2610/SE2026-T03/issues/177#issuecomment-7686903866), có giải thích bằng văn bản và nghiệm thu của Quỳnh Anh/Khuê, không ghi thành demo trực tiếp/video. |
| A2 hồ sơ phát hành — đã xong [#207](https://github.com/Q-Anh2610/SE2026-T03/issues/207) | Quỳnh Anh | [Release notes](docs/release/v1.0.0.md) và hồ sơ bàn giao. |
| C2 Model Card và so sánh SigLIP 2 — đã xong #196/#197 | Chi | Có [Model Card](docs/model-card.md), [báo cáo C2](docs/evaluation/issue196-clip-siglip2-comparison.md), không tự đổi model web. |
| Test Plan và bàn giao setup — đã xong [#203](https://github.com/Q-Anh2610/SE2026-T03/issues/203) | Khuê | [Ma trận ca kiểm](docs/evaluation/issue203-test-plan.md), [runbook](docs/guides/issue203-setup-handoff.md) cho bản 200 asset. |
| Benchmark ảnh same-ID — đã xong [#204](https://github.com/Q-Anh2610/SE2026-T03/issues/204) | Khuê | [Report K2](docs/evaluation/issue204-image-same-id.md), 15 ảnh trên candidate200. |
| Duyệt preview thủ công — đề xuất | Huyền | Rà 200 ID và ghi người duyệt thực tế, lỗi ảnh/trùng/sai đối tượng, số đạt và danh sách cần xử lý. Không coi rà AI là xác nhận người đã duyệt hết. |
| Mở rộng snapshot 1.000 asset — đã xong [#199](https://github.com/Q-Anh2610/SE2026-T03/issues/199) | Huyền | [Kiểm chứng snapshot](docs/evidence/issue199-snapshot-1000-verification.json); giữ nguyên snapshot 200. |
| A5 nạp DB snapshot 1.000 — đã xong [#201](https://github.com/Q-Anh2610/SE2026-T03/issues/201) | Quỳnh Anh | [Hướng dẫn DB](docs/guides/issue201-snapshot1000-db.md). |
| Index snapshot 1.000 — đã xong [#218](https://github.com/Q-Anh2610/SE2026-T03/issues/218) | Chi | [Bàn giao index](docs/guides/issue218-index-handoff.md). |
| Đối chiếu metadata DB/index — đã xong [#224](https://github.com/Q-Anh2610/SE2026-T03/issues/224) | Huyền | [Kết quả audit](docs/evidence/issue224-index-metadata-audit.json). |
| Đánh giá snapshot 1.000 — đã xong [#205](https://github.com/Q-Anh2610/SE2026-T03/issues/205) | Khuê | [Báo cáo K3](docs/evaluation/issue205-k3-evaluation-report.md): quality tiếng Việt với CLIP rất thấp. |
| C3 service RRF k=20 — đã xong #198/#202 | Chi | [Interface/runbook](docs/guides/issue198-text-rrf-service.md) đã bàn giao A3, chưa kích hoạt HTTP/UI. |
| A3 tích hợp RRF vào API — đã xong [#215](https://github.com/Q-Anh2610/SE2026-T03/issues/215) | Quỳnh Anh | [Contract](docs/guides/issue215-text-rrf-api.md); bật tùy chọn, default vẫn CLIP. |
| Hiển thị kết quả RRF — đã xong [#220](https://github.com/Q-Anh2610/SE2026-T03/issues/220) | Duy | Giao diện giữ thứ tự server và giải thích điểm RRF. |
| Ngưỡng truy vấn ngoài miền — đã xong [#209](https://github.com/Q-Anh2610/SE2026-T03/issues/209) | Chi | [Bàn giao C4](docs/guides/issue209-threshold-handoff.md): CLIP 0,26; không dùng cho RRF. |
| API kết quả dưới ngưỡng — đã xong [#221](https://github.com/Q-Anh2610/SE2026-T03/issues/221) | Quỳnh Anh | [Contract](docs/guides/issue221-clip-threshold-api.md); mặc định tắt. |
| UI trạng thái dưới ngưỡng — đã xong [#232](https://github.com/Q-Anh2610/SE2026-T03/issues/232) | Duy | Giao diện chưa gửi `query_language` nên ngưỡng chưa áp dụng từ web. |
| Benchmark tiếng Việt riêng — không thực hiện [#206](https://github.com/Q-Anh2610/SE2026-T03/issues/206) | Khuê | Đóng "not planned"; K3 đã đo một bộ Anh–Việt nhỏ. |

**Số liệu tham chiếu:** 200 asset trong candidate chính; 70 text tiếng Anh + 20 image similarity = **90 truy vấn**, gồm 36 validation/54 test. [Báo cáo W8](docs/evaluation/issue167-w8-evaluation-report.md) giữ giới hạn nhãn, môi trường và phạm vi. [Benchmark same-ID K2](docs/evaluation/issue204-image-same-id.md) là phép đo riêng trên 15 ảnh render. K3 trên 1.000 asset là phép đo riêng, không gộp với 90 truy vấn trên. Tag v0.1.0/v0.5.0 chưa có; ghi nhận thiếu sót quy trình thay vì tạo lại lịch sử.

**Thứ tự bàn giao:** dữ liệu mới → DB và index song song → đối chiếu → đánh giá; RRF → API → UI nếu cần; quyết định ngưỡng → API → UI nếu cần. Việc đóng hồ sơ W8 và tổng hợp tài liệu có thể làm ngay, không cần chờ các mở rộng này.

AI hỗ trợ các thành viên áp dụng [quy tắc hoàn thành công việc và tránh bàn giao vòng lặp](AGENTS.md#11-hoàn-thành-công-việc-và-tránh-bàn-giao-vòng-lặp): tự xử lý hết phần được giao, chỉ rõ đầu vào thực sự còn thiếu và dùng lại xác nhận còn phù hợp. Khi đủ tiêu chí thì chốt phần việc; đề xuất nâng cấp được theo dõi riêng theo phạm vi nhóm chọn.

## 11. Tài liệu nguồn

- CLIP: https://github.com/openai/CLIP
- SigLIP 2: https://huggingface.co/google/siglip2-base-patch16-224
- E5: https://huggingface.co/intfloat/multilingual-e5-small
- Qdrant fusion: https://qdrant.tech/documentation/search/hybrid-queries/
- Objaverse API: https://objaverse.allenai.org/docs/objaverse-1.0/
- Objaverse dataset/license: https://huggingface.co/datasets/allenai/objaverse
- ABO: https://amazon-berkeley-objects.s3.amazonaws.com/index.html
- Codex instructions: https://developers.openai.com/codex/guides/agents-md
