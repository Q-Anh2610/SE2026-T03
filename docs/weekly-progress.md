# Tiến độ và điều phối theo tuần

Trạng thái mới nhất ở [tổng kết W8 và sau phát hành ngày 16/12/2026](#tổng-kết-w8-và-hoàn-thiện-sau-v100--16122026).
Các bảng kế hoạch và ghi chú chờ bàn giao bên dưới giữ đúng thời điểm lịch sử.

[Kế hoạch tổng thể](../ROADMAP.md). Mỗi tuần ghi kết quả đã làm, phần chuyển tiếp
và kế hoạch bàn giao cho tuần sau; giữ lại báo cáo các tuần trước.

## Tuần 1 / M0 — Tổng kết

Cập nhật ngày 23/10/2026 theo develop tại commit
[8d58397](https://github.com/Q-Anh2610/SE2026-T03/commit/8d5839787057b1e4d7674f618a36d2469ccda540).
Bằng chứng kiểm thử tham khảo trong các PR được dẫn bên dưới.

### Kết quả từng thành viên

| Thành viên | Phần W1 đã hoàn thành | Bằng chứng | Chuyển tiếp sang tuần sau |
|---|---|---|---|
| **TV1 — Vũ Nguyễn Quỳnh Anh** | Hoàn thành SRS/use cases, FastAPI skeleton, health check, cấu hình Docker; ORM và Alembic, seed; API contract, OpenAPI và 5 API mock. | [PR #12](https://github.com/Q-Anh2610/SE2026-T03/pull/12), [PR #23](https://github.com/Q-Anh2610/SE2026-T03/pull/23), [PR #24](https://github.com/Q-Anh2610/SE2026-T03/pull/24). | W2: list/detail đọc PostgreSQL, lỗi và phân trang. Search/feedback thật triển khai theo các tuần sau. |
| **TV2 — Trịnh Thị Thu Huyền** | Đã triển khai Source Adapter, chuẩn hóa 18 trường metadata, kiểm tra và phân loại bản ghi lỗi; có manifest mẫu và unit tests. | [PR #30](https://github.com/Q-Anh2610/SE2026-T03/pull/30), [manifest](../data/manifests/objaverse_200.json). | W2: batch download/cleaning, checksum, retry và chống trùng. Xác nhận lại bản manifest đầy đủ trước khi bàn giao dữ liệu. |
| **TV3 — Lê Thị Linh Chi** | Đã triển khai PoC CLIP trên ảnh online, trích xuất đặc trưng và ghi thời gian chạy mẫu. | [PR #21](https://github.com/Q-Anh2610/SE2026-T03/pull/21), [script PoC](../backend/app/embedding/clip_poc.py). | W2: CLIP batch, Qdrant index và keyword baseline; bổ sung bằng chứng chạy mẫu theo quy mô kế hoạch. |
| **TV4 — Nguyễn Văn Duy** | Hoàn thành React skeleton, UI tìm text mock và các trạng thái giao diện; API client, đối chiếu contract và tests tích hợp/CI. | [PR #18](https://github.com/Q-Anh2610/SE2026-T03/pull/18), [PR #25](https://github.com/Q-Anh2610/SE2026-T03/pull/25). | List/detail W2 đã có ở PR #29; tiếp tục kiểm chứng khi backend chuyển sang PostgreSQL. |
| **TV5 — Đoàn Thị Minh Khuê** | Hoàn thành khung CLI benchmark, adapter gọi Search API, lưu config/provenance và tests; tài liệu gán nhãn, chia tập đánh giá, chọn tiếng Anh cho benchmark chính. | [PR #31](https://github.com/Q-Anh2610/SE2026-T03/pull/31), [PR #27](https://github.com/Q-Anh2610/SE2026-T03/pull/27). | W2: mở rộng metric/tests, admin status UI mock và chuẩn bị đo baseline cùng Chi. |

### Ghi chú bàn giao

- Bản develop đối chiếu có 1 bản ghi trong manifest và 3 URL ảnh trong PoC.
  Nhờ Huyền/Chi xác nhận hoặc bổ sung bản bàn giao/bằng chứng tương ứng với
  mục tiêu W1 là 200 asset và 20–50 ảnh; không cần làm lại phần code đã có.
- API mock và khung evaluation là đầu ra đúng phạm vi W1. Kết nối dữ liệu thật
  và đo baseline là bước phát triển tiếp theo, không tính là thiếu sót của mock.

### Kết quả chung

Nhóm đã tích hợp nền tảng backend/PostgreSQL, API mock, giao diện, Source Adapter,
PoC CLIP và khung evaluation vào develop. Đã có kiểm thử Frontend gọi FastAPI
qua HTTP với dữ liệu mẫu; W2 tập trung nối dữ liệu thật và xây baseline.

## Tuần 2 / M1 — Kế hoạch và phụ thuộc

Trạng thái: **Đề xuất điều phối, chờ các thành viên review**. Dựa trên W2 trong
ROADMAP và code tại commit đối chiếu; không thay đổi phạm vi milestone.
Các phần độc lập có thể làm song song. Cột “Cần chờ” nêu điều kiện tích hợp/đo
thật, không mặc định chặn toàn bộ việc viết code.

| Thành viên | Làm ngay | Cần chờ để tích hợp / kiểm chứng | File hoặc vùng dùng chung cần phối hợp |
|---|---|---|---|
| **TV1 — Quỳnh Anh** | Tái sử dụng migration hiện có; làm list/detail PostgreSQL, lỗi và phân trang bằng DB test. Chỉ thêm migration nếu thật sự đổi schema. | Huyền bàn giao dữ liệu để kiểm chứng ingestion → DB → API; Duy phối hợp thử giao diện với DB. Không cần chờ pipeline để viết API bằng fixture DB. | `backend/app/models/`, `db/`, `core/`, `schemas/`, `alembic/`; `docs/openapi.json`, contract API. |
| **TV2 — Huyền** | Đối chiếu manifest bàn giao; batch download/cleaning, checksum, retry, chống trùng; kiểm chứng nguồn/license/preview. | Quỳnh Anh chốt trước nếu cần đổi schema, cách ghi DB hoặc trạng thái. Bàn giao batch nhỏ đã kiểm tra cho Chi trước khi mở rộng. | Models/migrations, DB session; `data/manifests/`; quy ước `thumbnail_path`, ID và ingestion status. |
| **TV3 — Chi** | Bổ sung bằng chứng PoC theo kế hoạch; CLIP batch, code Qdrant index và keyword baseline bằng mẫu nhỏ. | Dữ liệu/preview sạch, ID và manifest từ Huyền để index/đo thật; chốt model/vector/payload version trước khi tạo index dùng chung. | Metadata/payload schema, manifests; config Qdrant, dependencies và Docker Compose. |
| **TV4 — Duy** | Tái sử dụng list/detail, pagination và filters UI đã merge ở [PR #29](https://github.com/Q-Anh2610/SE2026-T03/pull/29); rà contract và chuẩn bị kiểm chứng DB, không làm lại UI đã có. | Quỳnh Anh bàn giao list/detail PostgreSQL để kiểm chứng luồng dữ liệu thật. Báo lại nếu cần thay đổi response, URL preview hoặc cách xử lý lỗi. | API contract/types, HTTP client; components/layout dùng cùng Khuê. |
| **TV5 — Khuê** | Mở rộng metric CLI và tests bằng ví dụ biết đáp án; admin status UI mock/fixtures; phối hợp Huyền chuẩn bị nhãn theo kế hoạch. | Kết quả baseline từ cùng search implementation của Chi và query/nhãn tương ứng để đo thật. Chốt adapter CLI/service nếu chưa đi qua API; không đẩy API text search W3 vào W2. Admin mock không cần chờ status API thật. | `evaluation/`, `data/benchmark/`; dependencies phát triển, pytest/CI, Docker Compose và UI chung với Duy. |

### Thứ tự bàn giao

1. **Chốt phần nền — Quỳnh Anh + các owner liên quan:** schema/DB session,
   asset ID, metadata null, trạng thái ingestion, đường dẫn preview và contract
   list/detail. Tái sử dụng phần đã có, giải quyết chỗ chưa khớp trước khi nối.
2. **Nhánh dữ liệu — Huyền → Chi → Khuê:** Huyền giao manifest và batch preview
   đã kiểm tra; Chi dùng cùng batch để tạo embeddings/index và baseline; Khuê
   nhận cách gọi baseline, kết quả có version/config và nhãn để chạy đo thử.
3. **Nhánh API/UI — Quỳnh Anh → Duy:** Quỳnh Anh giao API list/detail PostgreSQL,
   ví dụ request/response và cách chạy; Duy kiểm chứng danh sách, detail, phân
   trang và lỗi. Luồng này làm song song với nhánh dữ liệu bằng fixture DB.
4. **Kiểm chứng cuối tuần — cả nhóm:** Huyền và Quỳnh Anh kiểm tra dữ liệu đã
   ghi DB; Duy thử UI với API DB; Chi và Khuê ghi kết quả baseline. Đối chiếu gate
   M1: 200 asset có trạng thái, chạy lại pipeline không trùng và baseline có
   kết quả đo thử. Phần chưa có bằng chứng tiếp tục ghi là tồn đọng.

Khi tổng kết W2, bổ sung một mục mới bên dưới với kết quả từng thành viên,
kết quả chung ngắn gọn và kế hoạch W3; giữ nguyên lịch sử W1 và kế hoạch W2,
ghi chú điều chỉnh nếu có.

## Tuần 2 / M1 — Tổng kết và phần chuyển tiếp

Cập nhật ngày 30/10/2026 theo develop tại commit
[a501105](https://github.com/Q-Anh2610/SE2026-T03/commit/a501105).
Các kết quả dưới đây dựa trên PR, tài liệu và bình luận bàn giao; không phải
một lần chạy lại toàn bộ kiểm thử. Giữ nguyên kế hoạch W2 ở trên để đối chiếu.

### Kết quả từng thành viên

| Thành viên | Phần W2 đã hoàn thành | Bằng chứng | Chuyển tiếp |
|---|---|---|---|
| **TV1 — Vũ Nguyễn Quỳnh Anh** | Hoàn thành list/detail PostgreSQL, filters, phân trang và lỗi 400/404/500; kiểm chứng migration, seed chạy lại và ingestion → DB → API. Có 324 tests backend và 6 tests UI DB đạt theo báo cáo PR. | [PR #50](https://github.com/Q-Anh2610/SE2026-T03/pull/50), [PR #51](https://github.com/Q-Anh2610/SE2026-T03/pull/51), [PR #55](https://github.com/Q-Anh2610/SE2026-T03/pull/55), [hướng dẫn kiểm chứng](guides/asset-api-verification.md). | W3: nối text search với search service thật và hoàn thiện search event. |
| **TV2 — Trịnh Thị Thu Huyền** | Hoàn thành batch download/cleaning, checksum, retry, chống trùng và persistence; báo cáo 200 asset có trạng thái downloaded, chạy lại không trùng. Chi đã xác nhận nhận đủ 200 preview, checksum khớp và dùng được cho embedding. | [PR #52](https://github.com/Q-Anh2610/SE2026-T03/pull/52), [xác nhận tiếp nhận #41](https://github.com/Q-Anh2610/SE2026-T03/issues/41#issuecomment-6503152160). | Rà soát subset nội thất theo #58 để bàn giao benchmark; W3 tăng dữ liệu và bổ sung batch tests. |
| **TV3 — Lê Thị Linh Chi** | Hoàn thành CLIP batch, Qdrant store và keyword baseline. Đã kiểm chứng 200/200 asset thật tạo embedding/index thành công, 0 lỗi; chạy lại vẫn 200 point, tập ID không đổi và không trùng asset. Có script, cấu hình và bằng chứng chia sẻ; PR đã merge. | [PR #53](https://github.com/Q-Anh2610/SE2026-T03/pull/53), [PR #57](https://github.com/Q-Anh2610/SE2026-T03/pull/57), [bằng chứng 200 asset](evidence/issue39-real-assets.json). | Phối hợp Khuê đo baseline; W3 làm text-to-preview retrieval, filters và index manifest. |
| **TV4 — Nguyễn Văn Duy** | Hoàn thành list/detail nối API, phân trang và filters UI. Luồng UI gọi API PostgreSQL có kiểm thử tự động desktop/mobile trong PR #55. | [PR #29](https://github.com/Q-Anh2610/SE2026-T03/pull/29), [PR #55](https://github.com/Q-Anh2610/SE2026-T03/pull/55). | W3: text search thật và nguồn asset trên detail; đã có Draft PR #56 cho UI/tests, còn chờ API/index thật để nghiệm thu. |
| **TV5 — Đoàn Thị Minh Khuê** | Hoàn thành metric CLI Recall/Hit/nDCG, tests metric, admin status UI mock/fixtures và chuẩn bị benchmark #46: 70 query tiếng Anh, hai bộ nhãn độc lập 14.000 cặp/người, 14.000 qrels đã adjudicate; split seed 42 theo nhóm được duyệt và query/qrels đã khóa. | [PR #43](https://github.com/Q-Anh2610/SE2026-T03/pull/43), [PR #45](https://github.com/Q-Anh2610/SE2026-T03/pull/45), [manifest benchmark](../data/benchmark/manifest.yaml). | W3: nhận ranked results retrieval thật của Chi trên đúng snapshot, kiểm tra provenance/đủ 70 query rồi tính metric offline; không dùng test để điều chỉnh cấu hình. |

### Kết quả chung và phần còn chờ

Đã tích hợp API/UI list/detail PostgreSQL, pipeline ingestion và CLIP/Qdrant
trên bộ 200 asset thật; có bằng chứng chạy lại không trùng ở cả ingestion và
index. Search/feedback HTTP vẫn mock; tìm text xuyên suốt là mục tiêu W3.

**M1 chưa chốt hoàn tất:** [Issue #46](https://github.com/Q-Anh2610/SE2026-T03/issues/46)
đã hoàn tất phần chuẩn bị query/nhãn và khóa benchmark; phần đo retrieval thật
còn chờ Chi, nên được chuyển tiếp sang W3. Bộ đã khóa có 70 query tiếng Anh,
14.000 cặp nhãn độc lập cho mỗi annotator, 14.000 qrels đã adjudicate và split
seed 42 theo `query_group_id` (28 validation / 42 test). Chi xác nhận cần xác minh
preview/checksum và index đúng snapshot `home-interior-clear-200-v3` trước khi
xuất ranked results đủ 70 query cùng provenance. Phép đo keyword metadata được
lưu riêng để truy vết, không thay thế CLIP text retrieval và không hoàn tất
tiêu chí đo baseline. Issue #46 sẽ tiếp tục mở tới khi có kết quả thật và cấu
hình/version cần thiết được lưu. Kết quả index 200 asset cũ xác nhận kỹ thuật,
chưa xác nhận bộ đó hoàn toàn thuộc miền nội thất hoặc có chất lượng retrieval
đạt yêu cầu.

## Tuần 3 / M2 — Kế hoạch và phụ thuộc

Mục tiêu theo ROADMAP: text search trên web dùng dữ liệu/index thật.
Bắt đầu các phần độc lập song song. Phần chuẩn bị benchmark #46 (query, nhãn,
split và khóa đầu vào) đã xong; lần đo CLIP text retrieval thật được chuyển
tiếp sang W3 do phụ thuộc vào retrieval và index khớp snapshot v3. M1 vẫn chưa
đạt gate baseline cho tới khi có kết quả đo thật.

### Công việc từng thành viên

| Thành viên | Làm ngay | Cần chờ để tích hợp / kiểm chứng | File hoặc vùng dùng chung cần phối hợp |
|---|---|---|---|
| **TV1 — Quỳnh Anh** | Rà search event schema hiện có; chốt contract với Chi/Duy, triển khai API text search gọi search service. Chỉ thêm migration khi schema thật sự thay đổi. | Chi bàn giao retrieval thật và index/config tương thích để nối API; cùng Duy/Khuê kiểm chứng HTTP và UI. | `backend/app/api/`, `services/`, `schemas/`, `models/`, `db/`, `alembic/`; `docs/openapi.json`, contract và frontend types. |
| **TV2 — Huyền** | Ưu tiên curate subset nội thất #58, bàn giao snapshot có version; tăng dữ liệu và tests ảnh hỏng, thiếu trường, chạy lại. | Đồng bộ ID/snapshot với Chi và Khuê trước khi index/gán nhãn; phối hợp Quỳnh Anh nếu đổi persistence hoặc trạng thái. | `backend/app/ingestion/`, `data/manifests/`, `data/benchmark/`; metadata, checksum, DB status và đường dẫn preview. |
| **TV3 — Chi** | Tái sử dụng CLIP/Qdrant W2; làm text-to-preview retrieval, filters, kết quả không trùng asset và index manifest. Bàn giao cách gọi baseline cho Khuê. | Dùng snapshot/ID đã đối chiếu với Huyền; thống nhất input/output, model/index/config và lỗi readiness với Quỳnh Anh. | `backend/app/embedding/`, `search/`; payload/filter schema, config Qdrant, manifest và contract search. |
| **TV4 — Duy** | Tiếp tục #54 và Draft PR #56: UI text search, loading/empty/error/retry và nguồn asset trên detail; tái sử dụng list/detail W2. | API text search và index thật sẵn sàng, ID search khớp detail để nghiệm thu. Tests mock hiện có chưa thay cho smoke thật. | `frontend/src/features/search/`, `assets/`, API client/types; contract và components chung với Khuê. |
| **TV5 — Khuê** | Hoàn tất phần chuẩn bị #46; khi Chi bàn giao ranked results trên snapshot đã khóa, xác minh 70 record/provenance, ghép qrels và tính metric offline theo split. Tiếp tục status UI nối API theo ROADMAP. | Chờ retrieval/index đúng snapshot v3 và JSON kết quả có provenance từ Chi để hoàn tất baseline; chờ API/index để smoke UI. Không dùng test để chọn hoặc chỉnh cấu hình. Status UI chỉ nối khi có contract và nguồn trạng thái thật được bàn giao. | `evaluation/`, `data/benchmark/`, frontend admin/E2E, CI/Compose; contract status và search. |

### Thứ tự bàn giao

1. **Chốt contract — Quỳnh Anh + Chi + Duy:** thống nhất request/response,
   filters, phân trang/giới hạn kết quả, event ID, versions và lỗi khi index
   chưa sẵn sàng. Tận dụng schema hiện có; ghi rõ thay đổi cần thiết.
2. **Dữ liệu/index — Huyền → Chi:** bàn giao snapshot/ID/preview có version;
   Chi tạo hoặc đối chiếu index tương thích, bàn giao manifest và cách chạy.
   Có thể phát triển retrieval trên bộ W2 trong lúc curate, nhưng không trộn
   kết quả của các snapshot hoặc coi bộ cũ là benchmark nội thất đã duyệt.
3. **Search API/UI — Chi → Quỳnh Anh → Duy:** retrieval thật → HTTP text search
   và search event → giao diện. Duy chuẩn bị UI/tests song song; nghiệm thu thật
   sau khi API/index sẵn sàng. Search và detail cần cùng hệ asset ID.
4. **Benchmark — Chi → Khuê (W3 follow-up của #46):** xác minh preview/checksum
   và index đúng snapshot `home-interior-clear-200-v3`, rồi xuất ranked results
   đủ 70 query cùng cấu hình/version/provenance. Khuê kiểm tra đầu ra, ghép qrels
   đã khóa và tính metric offline; không đổi query/qrels hay cấu hình dựa trên
   test. Phép đo keyword diagnostic hiện có không thay cho bước này.
5. **Status và smoke — Quỳnh Anh + Huyền/Chi → Khuê, phối hợp Duy:** chốt nguồn
   trạng thái/contract trước khi nối admin UI; không coi fixture là trạng thái
   job thật. Cả nhóm kiểm chứng tìm text trên web với API/index thật, lỗi và
   metadata nguồn; ghi bằng chứng trước khi đề nghị release `v0.1.0` sau review.

Khi tổng kết W3, bổ sung kết quả từng thành viên, phần chuyển tiếp và kế hoạch
W4 bên dưới; giữ lại lịch sử các tuần. Cập nhật riêng phần còn chờ của W2 khi
có bằng chứng hoàn thành, không tự đánh dấu cả M1/M2 đã đạt.

### Tổng kết W3 — cập nhật 07/11/2026

| Thành viên | Kết quả | Bằng chứng |
| --- | --- | --- |
| **TV1 — Quỳnh Anh** | Đã chốt contract, tích hợp text search thật và lưu search event PostgreSQL. Bộ kiểm chứng #66 đã merge, có bằng chứng HTTP và UI dùng CLIP/Qdrant local trên snapshot 354 asset. | [PR #64](https://github.com/Q-Anh2610/SE2026-T03/pull/64), [PR #67](https://github.com/Q-Anh2610/SE2026-T03/pull/67), [PR #78](https://github.com/Q-Anh2610/SE2026-T03/pull/78), [báo cáo #66](evidence/issue66-text-search-integration.json) |
| **TV2 — Huyền** | Đã mở rộng snapshot nội thất lên 354 asset và kiểm chứng batch, checksum, chạy lại và index local. Bộ 200 asset đã khóa được giữ riêng cho benchmark. | [Issue #62](https://github.com/Q-Anh2610/SE2026-T03/issues/62), [PR #74](https://github.com/Q-Anh2610/SE2026-T03/pull/74) |
| **TV3 — Chi** | Đã merge CLIP text-to-preview retrieval, filters và index manifest. Đã bàn giao ranked results cho baseline 70 query trên snapshot 200 asset. | [PR #75](https://github.com/Q-Anh2610/SE2026-T03/pull/75), [PR #77](https://github.com/Q-Anh2610/SE2026-T03/pull/77) |
| **TV4 — Duy** | Đã merge các trạng thái UI tìm text, metadata nguồn trên detail và HTTP tests. Bản xuất từ PR #68 đã qua 8 ca UI của #66. Thay đổi contract mới trong #68 còn ở Draft. | [PR #56](https://github.com/Q-Anh2610/SE2026-T03/pull/56), [PR #68](https://github.com/Q-Anh2610/SE2026-T03/pull/68), [PR #78](https://github.com/Q-Anh2610/SE2026-T03/pull/78) |
| **TV5 — Khuê** | Đã đo baseline CLIP cho 70 query trên snapshot khóa, có báo cáo validation/test. Đã merge UI trạng thái job bản xem trước và tests. | [PR #77](https://github.com/Q-Anh2610/SE2026-T03/pull/77), [PR #73](https://github.com/Q-Anh2610/SE2026-T03/pull/73) |

Đã có bằng chứng tìm text trên web qua API, retrieval và PostgreSQL thật trong
môi trường local. Phần đo CLIP chuyển tiếp từ W2 đã có kết quả trong PR #77.
Tiếp tục theo dõi tích hợp frontend ở PR #68 và smoke riêng của Khuê tại
[Issue #72](https://github.com/Q-Anh2610/SE2026-T03/issues/72). Kết nối trang
trạng thái job với API thật chuyển sang W5 theo
[Issue #70](https://github.com/Q-Anh2610/SE2026-T03/issues/70).

### Đối chiếu W3 — 10/11/2026

- [PR #68](https://github.com/Q-Anh2610/SE2026-T03/pull/68) đã được approve
  và merge vào `develop` ngày 10/11/2026 (merge commit `2c1c8a8c037389376edf06059fa7e1c7267f42f6`),
  thay cho trạng thái Draft trong tổng kết ngày 07/11 ở trên.
- [Issue #72](https://github.com/Q-Anh2610/SE2026-T03/issues/72) đã đóng;
  checklist trong Issue ghi nhận smoke UI với API/index thật và bằng chứng liên quan.
  Không coi kiểm thử mock là bằng chứng smoke thật.
- Chưa có tag hoặc GitHub release `v0.1.0` khi đối chiếu. Việc phát hành là
  bước riêng sau review, cần người có quyền thực hiện; không tự đánh dấu release
  hoàn tất chỉ vì các Issue và PR W3 đã đóng hoặc merge.
- Kết nối trang trạng thái job với API thật vẫn thuộc W5 theo Issue #70.

## Tuần 4 / M3 — Kế hoạch TV1

| Issue | Công việc | Phụ thuộc và bàn giao |
| --- | --- | --- |
| [#79](https://github.com/Q-Anh2610/SE2026-T03/issues/79) | Upload multipart và validation ảnh | Dùng contract hiện có để bắt đầu. Đối chiếu multipart và mã lỗi với Duy, dữ liệu ảnh đã kiểm tra với Chi. |
| [#80](https://github.com/Q-Anh2610/SE2026-T03/issues/80) | Tích hợp image retrieval thật và lưu search event | Dùng validation từ #79. Nghiệm thu với CLIP và index tương thích do Chi bàn giao ở #76. |
| [#81](https://github.com/Q-Anh2610/SE2026-T03/issues/81) | Lưu feedback vào PostgreSQL | Bắt đầu với event text search W3. Kiểm chứng thêm event truy vấn ảnh sau #80. |

### Tiến độ local W4 — Nguyễn Văn Duy — 10/11/2026

- Ghép thay đổi frontend image và feedback từ hai worktree vào workspace chính;
  chia thay đổi W4 thành các commit riêng cho image search, feedback và docs.
- Image UI: API/UI smoke thật đã có trong worktree image; sau ghép chạy lại
  coverage, lint/build, 4 image E2E và 36 E2E chung. Chi tiết/giới hạn ở
  [hướng dẫn W4](guides/frontend-image-w4.md).
- Feedback #81: PostgreSQL integration 8/8, unit/mock/OpenAPI 49/49; frontend
  371/371 tests và frontend–FastAPI integration 8/8 đạt; xác nhận OpenAPI
  persistence mode để tránh gửi event thật sang mock. UI image smoke thật cũng
  gửi 2 feedback qua frontend và đối chiếu bản ghi PostgreSQL. Checklist
  acceptance và task của [Issue #81](https://github.com/Q-Anh2610/SE2026-T03/issues/81)
  đã được đánh dấu theo bằng chứng. [PR #97](https://github.com/Q-Anh2610/SE2026-T03/pull/97)
  đã mở vào `develop`; review đã được yêu cầu. Branch-policy và Frontend checks
  đạt, Backend/API checks còn chạy; chưa có approval hoặc merge.


## Bổ sung tổng kết W4–W8 — 03/12/2026

Issue [#173](https://github.com/Q-Anh2610/SE2026-T03/issues/173), đối chiếu develop
`f0b9962e9288bb6762d96522fbfba8d9cb183d29` và trạng thái GitHub khi rà soát.
Các mục phía trên giữ nguyên như lịch sử, kể cả trạng thái PR còn chờ lúc ghi.
Bảng dưới là cập nhật theo bằng chứng, không phải lượt chạy tests/benchmark mới
hoặc xác nhận của từng thành viên. Chi tiết tests/review/giới hạn nằm tại
[bảng đóng góp cập nhật](contributions.md) và các nguồn đã liên kết.

### W1–W3: đối chiếu phần chuyển tiếp

Giữ các tổng kết W1–W3 ở trên. Các PR đã tích hợp sau lần ghi cũ gồm text UI
#68 và smoke #72/PR #84; baseline đã có tại PR #77. Bảng đóng góp W1–W3 dẫn nguồn
theo từng thành viên. Không tự suy các tag `v0.1.0`/`v0.5.0` đã được tạo hoặc
đóng milestone chỉ từ việc các PR chức năng được merge.

### W4 — Image search và dữ liệu đánh giá

| Thành viên | Kết quả đã có | Issue/PR và phần cần giữ rõ |
|---|---|---|
| Vũ Nguyễn Quỳnh Anh | Upload/validation ảnh, CLIP image API và event, feedback PostgreSQL. [Image HTTP](evidence/issue80-image-search-http.json), [feedback HTTP](evidence/issue81-feedback-http.json). | [#79](https://github.com/Q-Anh2610/SE2026-T03/issues/79), [#80](https://github.com/Q-Anh2610/SE2026-T03/issues/80), [#81](https://github.com/Q-Anh2610/SE2026-T03/issues/81), [PR #82](https://github.com/Q-Anh2610/SE2026-T03/pull/82), [PR #86](https://github.com/Q-Anh2610/SE2026-T03/pull/86), [PR #93](https://github.com/Q-Anh2610/SE2026-T03/pull/93); Giữ rõ event/feedback thật khác mock. |
| Trịnh Thị Thu Huyền | Chốt snapshot354, kiểm IDs/source/checksum và độ phủ; [handoff](guides/home-interior-354-handoff.md). | [#92](https://github.com/Q-Anh2610/SE2026-T03/issues/92), [PR #94](https://github.com/Q-Anh2610/SE2026-T03/pull/94); Không tuyên bố dedup hình học; không thay frozen candidate200. |
| Lê Thị Linh Chi | Image retrieval CLIP, adapter/smoke SigLIP 2 và harness cấu hình; [so sánh smoke](evidence/issue76-image-model-smoke-comparison.json). | [#76](https://github.com/Q-Anh2610/SE2026-T03/issues/76), [PR #83](https://github.com/Q-Anh2610/SE2026-T03/pull/83), [PR #85](https://github.com/Q-Anh2610/SE2026-T03/pull/85), [PR #111](https://github.com/Q-Anh2610/SE2026-T03/pull/111); SigLIP 2 không tự trở thành default HTTP API. |
| Nguyễn Văn Duy | Image upload/preview/filters/detail/feedback UI; 371 component tests, 36 E2E theo PR. [Guide và giới hạn](guides/frontend-image-w4.md). | [#80](https://github.com/Q-Anh2610/SE2026-T03/issues/80), [#81](https://github.com/Q-Anh2610/SE2026-T03/issues/81), [PR #97](https://github.com/Q-Anh2610/SE2026-T03/pull/97); Fixture/HTTP interception không thay smoke model/DB thật. |
| Đoàn Thị Minh Khuê | Image/filter E2E, index preflight, image query/labels và freeze; [latency HTTP #88](evaluation/issue-88-image-search-latency.md) có 200 samples; không nhập vào benchmark W7. | [#87](https://github.com/Q-Anh2610/SE2026-T03/issues/87), [#88](https://github.com/Q-Anh2610/SE2026-T03/issues/88), [#89](https://github.com/Q-Anh2610/SE2026-T03/issues/89), [#90](https://github.com/Q-Anh2610/SE2026-T03/issues/90), [PR #95](https://github.com/Q-Anh2610/SE2026-T03/pull/95), [PR #96](https://github.com/Q-Anh2610/SE2026-T03/pull/96), [PR #98](https://github.com/Q-Anh2610/SE2026-T03/pull/98), [PR #99](https://github.com/Q-Anh2610/SE2026-T03/pull/99); Giữ provenance và phân biệt similarity/same-ID. |

### W5 — Nghiệp vụ, admin và evaluation

| Thành viên | Kết quả đã có | Issue/PR và phần cần giữ rõ |
|---|---|---|
| Vũ Nguyễn Quỳnh Anh | Jobs/status, explanation, reindex và kiểm coexistence/search/feedback/rollback. [Evidence #118](evidence/issue118-w5-integration.md) giữ smoke thật và lượt full E2E bổ sung riêng. | [#115](https://github.com/Q-Anh2610/SE2026-T03/issues/115), [#116](https://github.com/Q-Anh2610/SE2026-T03/issues/116), [#117](https://github.com/Q-Anh2610/SE2026-T03/issues/117), [#118](https://github.com/Q-Anh2610/SE2026-T03/issues/118), [PR #119](https://github.com/Q-Anh2610/SE2026-T03/pull/119), [PR #120](https://github.com/Q-Anh2610/SE2026-T03/pull/120), [PR #122](https://github.com/Q-Anh2610/SE2026-T03/pull/122), [PR #125](https://github.com/Q-Anh2610/SE2026-T03/pull/125), [PR #126](https://github.com/Q-Anh2610/SE2026-T03/pull/126); Index mới không tự activate; không coi tests fixtures là operation model thật. |
| Trịnh Thị Thu Huyền | Dataset card/corpus E5, recipe và audit READ ONLY DB–CLIP–E5 candidate200; [audit](evidence/issue101-metadata-payload-audit-20261115.json). | [#101](https://github.com/Q-Anh2610/SE2026-T03/issues/101), [PR #102](https://github.com/Q-Anh2610/SE2026-T03/pull/102); Audit không lệch nên không thêm writer đồng bộ; DB test không là DB nghiệp vụ. |
| Lê Thị Linh Chi | E5 metadata index/service, experimental fusion RRF, validation runner/results và query-hash erratum; [validation](evaluation/issue91-e5-rrf-validation-20261114.md). | [#91](https://github.com/Q-Anh2610/SE2026-T03/issues/91), [PR #100](https://github.com/Q-Anh2610/SE2026-T03/pull/100), [PR #106](https://github.com/Q-Anh2610/SE2026-T03/pull/106), [PR #107](https://github.com/Q-Anh2610/SE2026-T03/pull/107), [PR #108](https://github.com/Q-Anh2610/SE2026-T03/pull/108), [PR #109](https://github.com/Q-Anh2610/SE2026-T03/pull/109), [PR #110](https://github.com/Q-Anh2610/SE2026-T03/pull/110); Dùng validation để chọn config; giữ test và raw artifacts, không tự bật fusion API. |
| Nguyễn Văn Duy | Search experience/explanation/cosine labels, URL query/filter/page và feedback. Theo PR: 601 component, 46 E2E fixture, 4 image E2E và 8 HTTP integration đạt; các nhóm không cộng gộp. | [#116](https://github.com/Q-Anh2610/SE2026-T03/issues/116), [PR #127](https://github.com/Q-Anh2610/SE2026-T03/pull/127); Fixture HTTP không là benchmark hoặc semantic smoke mới. |
| Đoàn Thị Minh Khuê | Admin jobs/status API thật, UI reindex và báo cáo so sánh ban đầu; [smoke Admin](evidence/issue104-admin-reindex.md), [evaluation](guides/issue105-w5-evaluation-report.md). | [#103](https://github.com/Q-Anh2610/SE2026-T03/issues/103), [#104](https://github.com/Q-Anh2610/SE2026-T03/issues/104), [#105](https://github.com/Q-Anh2610/SE2026-T03/issues/105), [PR #121](https://github.com/Q-Anh2610/SE2026-T03/pull/121), [PR #123](https://github.com/Q-Anh2610/SE2026-T03/pull/123), [PR #124](https://github.com/Q-Anh2610/SE2026-T03/pull/124); Không nhận UI/API operation khi chưa có receipt/report thực tế. |

### W6 — Cấu hình khóa và xử lý lỗi

| Thành viên | Kết quả đã có | Issue/PR và phần cần giữ rõ |
|---|---|---|
| Vũ Nguyễn Quỳnh Anh | Chuẩn hóa lỗi parser, request logging/CORS và jobs/runner failure handling; [#136](evidence/issue136-api-db-error-review.md), [#137](evidence/issue137-request-logging.md), [#138](evidence/issue138-job-failures.md). #138 ghi 451/451 hồi quy sau lượt lỗi và smoke reindex thật. | [#136](https://github.com/Q-Anh2610/SE2026-T03/issues/136), [#137](https://github.com/Q-Anh2610/SE2026-T03/issues/137), [#138](https://github.com/Q-Anh2610/SE2026-T03/issues/138), [PR #139](https://github.com/Q-Anh2610/SE2026-T03/pull/139), [PR #140](https://github.com/Q-Anh2610/SE2026-T03/pull/140), [PR #141](https://github.com/Q-Anh2610/SE2026-T03/pull/141); Giữ lượt fail lịch sử; không suy job terminal khi commit DB lỗi. |
| Trịnh Thị Thu Huyền | Incremental/full-record ingestion tests, cache-hit persistence/rollback/error; tác giả báo 203 ingestion unit +8 PostgreSQL integration đạt. [Contract](contracts/ingestion-incremental-w6.md). | [#131](https://github.com/Q-Anh2610/SE2026-T03/issues/131), [PR #132](https://github.com/Q-Anh2610/SE2026-T03/pull/132); Không có PATCH, writer Qdrant mới hoặc đồng bộ DB–Qdrant trong #131. |
| Lê Thị Linh Chi | Chọn cấu hình từ validation, ADR/frozen config k20/candidate200 và handoff hashes; [ADR](adr/0001-w6-retrieval-config.md). | [#114](https://github.com/Q-Anh2610/SE2026-T03/issues/114), [PR #130](https://github.com/Q-Anh2610/SE2026-T03/pull/130); Không tune theo held-out; default HTTP vẫn CLIP. |
| Nguyễn Văn Duy | Phần điều hướng/Back/Forward, drafts, reset/focus và component tests trong PR dùng chung W6–W7; [evidence](evidence/w6-search-navigation.md). | [#151](https://github.com/Q-Anh2610/SE2026-T03/issues/151), [PR #155](https://github.com/Q-Anh2610/SE2026-T03/pull/155); Cùng PR #155 với W7, không tính là hai PR độc lập. |
| Đoàn Thị Minh Khuê | Held-out quality benchmark theo freeze: 42 text/12 image queries thành công; integration/evaluation CI. [Report #128](evaluation/issue128-w6-test-benchmark.md). | [#128](https://github.com/Q-Anh2610/SE2026-T03/issues/128), [#129](https://github.com/Q-Anh2610/SE2026-T03/issues/129), [PR #133](https://github.com/Q-Anh2610/SE2026-T03/pull/133), [PR #134](https://github.com/Q-Anh2610/SE2026-T03/pull/134); Không gọi similarity là same-ID hoặc metric tiếng Anh thành chất lượng tiếng Việt. |

### W7 — Tái lập và ổn định

| Thành viên | Kết quả đã có | Issue/PR và phần cần giữ rõ |
|---|---|---|
| Vũ Nguyễn Quỳnh Anh | API docs/OpenAPI, proxy fix, diagnostics/warm-up integration và readiness. [#146](evidence/issue146-integration-readiness.md) ghi smoke checkout sạch, 144 fixture tests và raw review; model rerun local bị chặn inputs. | [#145](https://github.com/Q-Anh2610/SE2026-T03/issues/145), [#147](https://github.com/Q-Anh2610/SE2026-T03/issues/147), [#146](https://github.com/Q-Anh2610/SE2026-T03/issues/146), [PR #153](https://github.com/Q-Anh2610/SE2026-T03/pull/153), [PR #158](https://github.com/Q-Anh2610/SE2026-T03/pull/158), [PR #159](https://github.com/Q-Anh2610/SE2026-T03/pull/159), [PR #154](https://github.com/Q-Anh2610/SE2026-T03/pull/154); PR #154 đã merge 182f22f, #146 đóng; không coi đó là phát hành. |
| Trịnh Thị Thu Huyền | Sample 5 deterministic/provenance/attribution; bản cuối 222 ingestion tests, 19 exporter tests theo [bàn giao](https://github.com/Q-Anh2610/SE2026-T03/issues/142#issuecomment-7221999189). Preview 5/5 kiểm hash/decode. | [#142](https://github.com/Q-Anh2610/SE2026-T03/issues/142), [PR #143](https://github.com/Q-Anh2610/SE2026-T03/pull/143); Sample5 không thay candidate200; license metadata chưa tự cấp quyền phân phối ảnh. |
| Lê Thị Linh Chi | Rebuild CLIP/E5 200/200 mỗi loại, reopen/smoke; report ghi 0 vector khác reference và 310 fixture regressions. Chi còn triển khai retrieval phase timing tại [830189e](https://github.com/Q-Anh2610/SE2026-T03/commit/830189ec16559332dd9f2148eb6af7bf97a42e3d), tách lock wait/locked, encoder/Qdrant và payload/ranking; [Quỳnh Anh tích hợp](evidence/issue147-chi-integration.md) qua PR #159. Instrumentation không tự chứng minh cải thiện latency. [Evidence](evidence/issue135-w7-rebuild-20261126.md). | [#135](https://github.com/Q-Anh2610/SE2026-T03/issues/135), [PR #144](https://github.com/Q-Anh2610/SE2026-T03/pull/144); Review mapping không tự cấp binding benchmark mới hoặc activate index. |
| Nguyễn Văn Duy | Phần responsive/keyboard/screen reader cơ bản và UI docs; 606 component +52 Playwright fixture tests theo evidence W6–W7. PR đã merge dafdafd. | [#151](https://github.com/Q-Anh2610/SE2026-T03/issues/151), [PR #155](https://github.com/Q-Anh2610/SE2026-T03/pull/155); Không cộng bộ tests W6/W7; không suy chứng nhận accessibility toàn bộ. |
| Đoàn Thị Minh Khuê | Docker clean setup, E2E/audit thật và service performance; [UI âm](evidence/issue149-negative-feedback-ui.md) có riêng 4/4 và full20/20; [#150](evaluation/issue150-w7-performance.md) 178/178 calls. | [#148](https://github.com/Q-Anh2610/SE2026-T03/issues/148), [#149](https://github.com/Q-Anh2610/SE2026-T03/issues/149), [#150](https://github.com/Q-Anh2610/SE2026-T03/issues/150), [PR #152](https://github.com/Q-Anh2610/SE2026-T03/pull/152), [PR #156](https://github.com/Q-Anh2610/SE2026-T03/pull/156), [PR #164](https://github.com/Q-Anh2610/SE2026-T03/pull/164), [PR #165](https://github.com/Q-Anh2610/SE2026-T03/pull/165); Không cộng hai suite UI; service benchmark không là HTTP/UI SLA. |

Các PR W4–W7 nêu trong bảng đã có trong lịch sử develop đối chiếu. Đặc biệt
PR #97 không còn chờ merge như ghi chú W4 cũ; PR #155, #154 và #166 cũng đã
tích hợp. Kết quả CI/local cụ thể giữ đúng report/head của từng lượt, không
gán sang SHA develop hiện tại hoặc nhận là nhóm đã chạy lại toàn bộ hệ thống.

Kết quả chung: đã có text/image search, detail/filters/feedback PostgreSQL,
jobs/reindex và UI, cùng dữ liệu/corpus/index/evaluation có phiên bản. Đã có
bằng chứng Docker sạch, model HTTP, E2E/audit và performance theo các scope
riêng. Các gate candidate/main/tag W8 vẫn theo dõi riêng; không tự kết luận
mọi SLA, storage budget hoặc chất lượng trên miền/ngôn ngữ khác đã đạt.

### W8 / M7 — Tiến độ và phần chờ xác nhận

| Thành viên | Đã có | Còn chờ / bước tiếp |
|---|---|---|
| Vũ Nguyễn Quỳnh Anh | [#172](https://github.com/Q-Anh2610/SE2026-T03/issues/172), [#173](https://github.com/Q-Anh2610/SE2026-T03/issues/173), [#174](https://github.com/Q-Anh2610/SE2026-T03/issues/174), [PR #175](https://github.com/Q-Anh2610/SE2026-T03/pull/175); SRS/architecture #172 đã push 2c7ee1b, PR #175 Open/Ready, chưa merge; 4 OpenAPI presets/123 links được kiểm theo report của #172. #173 hiện là bản tổng hợp local. | Chờ review #175, xác nhận bảng #173 và bằng chứng demo API/DB W8; release #174 còn mở. |
| Trịnh Thị Thu Huyền | [#101](https://github.com/Q-Anh2610/SE2026-T03/issues/101), [#131](https://github.com/Q-Anh2610/SE2026-T03/issues/131), [#142](https://github.com/Q-Anh2610/SE2026-T03/issues/142); Có nền pipeline/card/tests từ W5–W7 để chốt bản nộp. Chưa có bàn giao demo retry/idempotency W8 được liên kết trong bảng này. | Không ghi W8 hoàn thành chỉ từ #101/#131/#142 đã đóng. |
| Lê Thị Linh Chi | [#161](https://github.com/Q-Anh2610/SE2026-T03/issues/161), [PR #162](https://github.com/Q-Anh2610/SE2026-T03/pull/162), [PR #163](https://github.com/Q-Anh2610/SE2026-T03/pull/163), [PR #166](https://github.com/Q-Anh2610/SE2026-T03/pull/166); Chốt retrieval/model/index và demo; #161 đóng, PR #166 merge 39e3f88. Trên 281f50b: 390 fixture/DB regressions và CLIP offline HTTP text/image/empty 3/3, audit/log 3/3; [report](evidence/issue161-demo-20261201.json). | Không còn chờ merge #166; chỉ chờ Chi xác nhận dòng tổng hợp #173, không yêu cầu chạy lại demo đã có. |
| Nguyễn Văn Duy | [#151](https://github.com/Q-Anh2610/SE2026-T03/issues/151); Có UI đã tích hợp #97/#127/#155 và bằng chứng UI thật tại #149. Chưa có link demo bản nộp W8 riêng trong bảng này. | Không tự yêu cầu lặp demo khi có evidence phù hợp; không ghi đã nghiệm thu candidate/main. |
| Đoàn Thị Minh Khuê | [#168](https://github.com/Q-Anh2610/SE2026-T03/issues/168), [#167](https://github.com/Q-Anh2610/SE2026-T03/issues/167), [#169](https://github.com/Q-Anh2610/SE2026-T03/issues/169), [#170](https://github.com/Q-Anh2610/SE2026-T03/issues/170), [PR #171](https://github.com/Q-Anh2610/SE2026-T03/pull/171); CI release #168 đóng, PR #171 merge f0b9962; [evidence](evidence/issue168-release-ci.md) có Actions/approval. #167/#169/#170 còn mở. | Candidate kiểm trước release; main kiểm sau merge. Không biến CI triển khai thành semantic nghiệm thu hay tag. |

### Thứ tự bàn giao W8

1. **Tài liệu/đóng góp — Quỳnh Anh + các owner:** review #172/PR #175,
   đối chiếu SRS/architecture và xác nhận bảng #173. Khuê bàn giao #167;
   Chi có #161, Huyền/Duy bổ sung phần chốt và demo bản nộp theo thực tế.
   Có thể làm song song; ghi trạng thái chưa merge/chưa xác nhận đúng nguồn.
2. **Candidate — Quỳnh Anh → Khuê:** chốt SHA develop và danh sách PR sau tích
   hợp; #169 kiểm stack thật, với inputs/model/index phù hợp từ Huyền/Chi,
   UI từ Duy và API/DB từ Quỳnh Anh. #168 đã bàn giao cơ chế CI, không thay
   kết quả CI/semantic smoke của candidate mới. Candidate đổi cần đối chiếu diff.
3. **Release PR — Quỳnh Anh/Khuê tại #174:** sau khi đủ nghiệm thu candidate,
   mở develop → main; required checks, reviewer khác tác giả và góp ý chặn
   được xử lý trước merge commit. Không dùng nhánh #173 làm release branch.
4. **Main — Khuê tại #170:** sau release merge, kiểm đúng SHA main và bàn giao
   kết luận. Bằng chứng develop/PR merge candidate không tự thay kiểm main.
5. **Tag/bản nộp — người được giao phát hành:** khi kiểm main đạt, không còn
   lỗi nghiêm trọng và có demo của cả 5 người, tạo/đối chiếu v1.0.0 đúng SHA
   theo #174; tổng hợp release notes/đóng góp bổ sung. Chưa ghi bước này đã xảy ra.

### Xác nhận còn chờ cho #173

- Cả 5 thành viên kiểm phần mình trong [contributions](contributions.md), chỉ
  rõ cần sửa hay không và dẫn Issue/PR/report/review/demo thực tế nếu bổ sung.
- Chi đã có demo #161; Huyền/Duy/Khuê bổ sung link demo/phần chốt W8 hoặc
  xác nhận evidence còn áp dụng. Không bắt chạy lại chỉ để tạo thêm bằng chứng.
- Quỳnh Anh có report kiểm chứng API/DB W5–W7 và kịch bản demo chuẩn bị;
  chưa ghi là đã trực tiếp demo W8. Cần ghi source/cấu hình/kết quả thực tế
  sau khi thực hiện, không nhận demo của Chi hoặc test tự động thành của mình.
- #173 chưa có comment xác nhận tại lần rà; PR/checks/review/merge của bản tổng
  hợp này chưa xảy ra. Có thể bàn giao phần đã có bằng chứng trước và bổ sung
  phản hồi sau, giữ các tiêu chí xác nhận/demo chưa hoàn thành.
- Kết quả #169/#170 và release #174 bổ sung ở nhiệm vụ phát hành; không chặn
  việc viết bảng hiện tại và không tự được đánh dấu hoàn tất trong #173.


## Cập nhật bàn giao trước candidate — 05/12/2026

Đối chiếu develop `fa2c4598a52d72cd345e766815badcd8cc1ab8ca` cho #174/#169.
Các bảng 03/12 giữ thời điểm/source lịch sử; trạng thái hiện tại đọc tại đây.
Không gán kết quả tests/model/demo cũ cho SHA develop mới.

| Người / phần việc | Bàn giao mới đã có | Phần còn chờ |
|---|---|---|
| Quỳnh Anh — #172/#173 | [PR #175](https://github.com/Q-Anh2610/SE2026-T03/pull/175) merge de7a7f3, [PR #178](https://github.com/Q-Anh2610/SE2026-T03/pull/178) merge 7171843. Nhánh #174 bổ sung liên kết evaluation đã nhận và phản hồi timing của Chi | Demo API/DB W8 trực tiếp của Quỳnh Anh chưa được xác nhận từ lần cập nhật này. Sửa tài liệu #174 cần PR/CI/review riêng |
| Huyền — #177 | [PR #179](https://github.com/Q-Anh2610/SE2026-T03/pull/179) merge 72a86f0; [report W8](reports/issue177/ingestion-handoff-w8.md): 222 unit, 8 PostgreSQL integration; 5 retry +3 pipeline cases nằm trong 222, không cộng thêm. Demo tự động/source baseline f0b9962 | Tách buổi trình bày và nghiệm thu candidate khỏi tests/demo tự động; không coi PR merge là người nhận đã trình bày |
| Chi — #161/#147 | [Xác nhận W1–W8](https://github.com/Q-Anh2610/SE2026-T03/pull/178#issuecomment-7371267056) và đề nghị ghi đóng góp timing đã tiếp nhận tại dòng W7 ở hai bảng. Demo #161 giữ source 281f50b | Không yêu cầu chạy lại demo đã đủ bằng chứng, không gọi instrumentation là bằng chứng latency cải thiện |
| Duy — #180 | [PR #181](https://github.com/Q-Anh2610/SE2026-T03/pull/181) đã merge fa2c459, [guide](guides/frontend-w8-demo.md), [evidence](evidence/issue180-ui-demo.json). Theo PR: 616 component, 52 fixture E2E, 8 feedback PostgreSQL được audit 8/8 trên stack local chuẩn bị sẵn | Demo này không là nghiệm thu candidate #169; trang job/reindex mới chỉ kiểm fixture. Stack suite theo dõi cùng Khuê |
| Khuê — #167/#168 | [PR #176](https://github.com/Q-Anh2610/SE2026-T03/pull/176) merge d8947c0, [báo cáo](evaluation/issue167-w8-evaluation-report.md), [runbook/demo](guides/evaluation-reproducibility-w8.md). CI #168/PR #171 đã tích hợp | #169 chờ SHA candidate và CI có provenance rõ; #170 kiểm main sau release. Chưa ghi Khuê đã xác nhận toàn bảng #173 |

Phản hồi theo người trên PR #178: [Huyền xác nhận W1–W7](https://github.com/Q-Anh2610/SE2026-T03/pull/178#issuecomment-7371668620),
[Duy xác nhận W6–W7](https://github.com/Q-Anh2610/SE2026-T03/pull/178#pullrequestreview-6165393279),
Chi xác nhận W1–W8 và Approve. Các phản hồi này không tự thành xác nhận W8/demo
của cả nhóm. Huyền W7 có 19 exporter tests **nằm trong** 222 ingestion tests;
không ghi thành 241. Nội dung bổ sung này là rà hồ sơ, không chạy lại tests của owner.

Phần cần gửi Khuê để tiếp tục #169: SHA develop đầy đủ được chọn, danh sách PR
đã tích hợp/phần ngoài phạm vi và CI đúng source/checkout. Bản #174 hiện mới
chuẩn bị hồ sơ; không tự coi candidate/main/tag đã nghiệm thu. Chi tiết kiểm
tra local và CI đối chiếu tại [readiness #174](release/w8-candidate-handoff.md).

## Bổ sung chuẩn bị demo API/DB W8 — 08/12/2026

| Phần việc | Kết quả mới | Còn chờ |
|---|---|---|
| Quỳnh Anh — #173 | Codex chuẩn bị môi trường riêng trên source `b0e17b0`; CLIP offline encode 200/200. [Walkthrough API/DB](evidence/issue173-api-db-demo.md) đạt 19 HTTP checks, 7 events/4 feedback khớp qua kết nối PostgreSQL READ ONLY mới; [evidence](evidence/issue173-api-db-demo.json). Không dùng fixture retrieval hoặc chạy benchmark/UI E2E | Quỳnh Anh trực tiếp thao tác/trình bày và ghi nhận bàn giao; tiếp nhận đủ xác nhận đóng góp của nhóm. Bổ sung tài liệu còn local, chưa có PR/CI/review/merge |

Giữ lịch sử phía trên; [readiness #169 đã được Quỳnh Anh tiếp nhận
READY](https://github.com/Q-Anh2610/SE2026-T03/issues/169#issuecomment-7483640989)
trên candidate `b0e17b0`, còn release/main theo #174/#170. Walkthrough ngày
08/12 là lượt API/DB mới do Codex thực hiện, index demo và ready receipt riêng;
không gán thành lượt chạy của Quỳnh Anh/Huyền/Khuê hoặc bằng chứng main/tag.
Môi trường local tại `http://127.0.0.1:18535/docs` được để chạy để Quỳnh Anh
thực hành. Không đánh dấu #173 hoặc toàn M7 hoàn tất từ lượt tự động này.

### Bổ sung thao tác demo trực tiếp — 08/12/2026

Quỳnh Anh báo đã chạy các bước Swagger/SQL thành công và gửi output hai events
text/image, bốn feedback true/false. Codex đối chiếu đúng các IDs bằng kết nối
PostgreSQL mới READ ONLY, khớp query/filters/result IDs/versions/asset/relevance.
[Bản ghi](evidence/issue173-api-db-demo.md), [JSON thao tác](evidence/issue173-manual-demo.json)
đã bổ sung; phần thao tác của Quỳnh Anh có bằng chứng, không nhận là lượt
Codex chạy thay hoặc lượt E2E mới. Chưa ghi nhận người xem/người nhận xác nhận;
review tiếp nhận demo, các xác nhận của nhóm và PR/CI/tích hợp vẫn theo dõi
riêng tại #173. Những câu còn chờ ở mục chuẩn bị phía trên giữ thời điểm cũ.

## Tổng kết W8 và hoàn thiện sau v1.0.0 — 16/12/2026

Đối chiếu source develop `fd999b2`, main `0d18ab6` và các Issue/PR/comment
hiện có. Lượt A2 #207 chỉ cập nhật hồ sơ, không chạy thêm backend, DB, E2E
hoặc benchmark. [Release notes](release/v1.0.0.md) ghi phạm vi bản gốc.

### Kết quả W8 và hình thức bàn giao

| Thành viên | Kết quả đã ghi nhận | Bằng chứng và giới hạn |
|---|---|---|
| Quỳnh Anh | Điều phối phát hành v1.0.0, chốt SRS/kiến trúc, API/DB và đóng góp. #172/#173/#174 đã đóng. | [Release](https://github.com/Q-Anh2610/SE2026-T03/releases/tag/v1.0.0), [review main bổ sung sau phát hành](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7627752393), [thao tác API/DB đã ghi](evidence/issue173-manual-demo.json). Giữ tách thao tác người dùng báo cáo với các lượt Codex thực thi. |
| Huyền | PR #179 tích hợp ingestion/card/tests. #177 đã hoàn tất và đóng. | [Tổng kết #177](https://github.com/Q-Anh2610/SE2026-T03/issues/177#issuecomment-7686903866). 222 unit/8 PostgreSQL trên baseline f0b9962. Lượt 4 retry cases và giải thích bằng văn bản được nghiệm thu riêng, không ghi là video/demo trực tiếp. |
| Chi | Chốt retrieval/model/index và tài liệu demo W8 tại #161. Sau phát hành đã review bản vá count timeout. | [Bàn giao W8](guides/issue161-w8-retrieval-handoff.md), [review main 7b5e5d6](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7654526559). Lượt 55 unit tests độc lập giữ riêng, không cộng vào tests của Khuê. |
| Duy | Chốt UI/demo qua PR #181, #180 đã đóng. | [Demo UI](guides/frontend-w8-demo.md), [xác nhận đóng góp W8](https://github.com/Q-Anh2610/SE2026-T03/issues/173#issuecomment-7590844058). Demo backend local giữ source/phạm vi riêng. |
| Khuê | Evaluation/CI/candidate/main tại #167/#168/#169/#170 đã đóng, đã nhận hồ sơ nhóm và ingestion theo phạm vi review. | [Chốt #170](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7654837892), [nghiệm thu văn bản #177](https://github.com/Q-Anh2610/SE2026-T03/issues/177#issuecomment-7686637932). Ca fixtures, E2E thật, archive review và demo số học được phân biệt. |

Nhóm có bản phát hành v1.0.0 tại `6838392` từ 11/12. Hồ sơ bàn giao W8 đã
được chốt theo bằng chứng từng người, giữ các hình thức nghiệm thu thực tế.
Không còn chờ xác nhận lại #170/#177 chỉ để cập nhật bảng. Việc mọi thành viên
đã demo trực tiếp trên cùng một máy/main mới không được suy từ trạng thái issue.

### Công việc sau phát hành

| Đầu việc | Trạng thái và bước tiếp theo |
|---|---|
| A1 bản vá count timeout | Đã xong #191/#192, kiểm main và đóng #170. Giữ known issue nguyên nhân hạ tầng còn chưa rõ. |
| A2 hồ sơ phát hành | Đang thực hiện local ở #207, gồm release notes chính thức, tiến độ, đóng góp và hướng dẫn. Chưa ghi PR/CI/merge A2 khi chưa xảy ra. |
| C2 so sánh model | #196/#197 đã xong, có [Model Card](model-card.md) và [báo cáo CLIP/SigLIP 2](evaluation/issue196-clip-siglip2-comparison.md), source benchmark được ghi riêng. |
| C3 service RRF | #198/#202 đã xong, develop fd999b2, [Quỳnh Anh đã nhận interface](https://github.com/Q-Anh2610/SE2026-T03/issues/198#issuecomment-7703744468). A3 triển khai HTTP/DB, D2 theo contract API, Khuê kiểm tích hợp trước kích hoạt. |
| Snapshot 1.000 asset | #199 của Huyền và #201 của Quỳnh Anh còn mở. A5 #201 giữ để làm sau khi có manifest/preview mới. DB và index có thể triển khai song song trên cùng snapshot, rồi đối chiếu và đánh giá ở #205. |
| Test Plan và benchmark bổ sung | #203 Test Plan/setup, #204 ảnh same-ID và #206 tiếng Việt còn mở. Giữ #206 là tùy chọn, không dùng để mở lại nghiệm thu bản gốc. |

Main `0d18ab6` sau #200 đã có #194/#197. C3 mới ở develop, HTTP/UI và tìm ảnh
tiếp tục CLIP. Chưa có release v1.0.1 hoặc bằng chứng đã deploy máy chủ.

### Diễn tập laptop riêng

[Hướng dẫn offline](guides/offline-demo-v1.md) và [summary diễn tập](evidence/issue207-offline-v1-demo.md)
ghi source v1.0.0, preview local, 20/20 E2E và audit 26 events/10 receipts.
Đây là lượt Codex thực thi chuẩn bị laptop, không phải demo trực tiếp của
người dùng hoặc lượt model/E2E mới trong A2. Cấu hình máy cá nhân, credentials,
cache, preview và volumes giữ ngoài Git.
