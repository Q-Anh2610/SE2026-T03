# C4 #209 - chuẩn bị đánh giá ngưỡng text

## Kết quả lượt được giao ngày17/12/2026

Runner đã merge qua PR214. Chi giao preflight và một lượt C4; đã hoàn tất đúng ngân sách,
không có lỗi và audits bảo toàn đạt. Xem [report và decision](../evaluation/issue209-ood-threshold-results.md)
và [handoff A4/D3](issue209-threshold-handoff.md). CLIP chọn0.26 trong scope validation đã kiểm;
không dùng top1 RRF threshold. Chưa bật API/UI/default.

Bản locked trong repo vẫn giữ run_authorization=null làm bằng chứng trước lượt chạy;
bản authorized riêng và external hash được lưu trong evidence. Các đoạn chuẩn bị dưới đây
là trạng thái lịch sử trước run, không thay quyền thực thi hoặc kết quả mới.

## Trạng thái và phạm vi (hồ sơ chuẩn bị)


Phần chuẩn bị đã merge qua #210; runner local tiếp tục trên
`test/209-ood-validation-runner` (theo output Git do Chi cung cấp).
Ngày 17/12/2026 đã có bản rà 40/40 và quyết định bổ sung qrels; xem
[quyết định nhãn](issue209-relevance-adjudication.md). Chi đã khóa protocol; xem
[xác nhận và external hash](../evidence/issue209-protocol-lock-20261217.md). **Chưa cấp
quyền/chạy preflight, model hoặc benchmark; chưa có quyết định threshold cho sản phẩm.** Không dùng trạng thái chuẩn bị
để tích các tiêu chí nghiệm thu còn thiếu của [#209](https://github.com/Q-Anh2610/SE2026-T03/issues/209).

Phạm vi đã khóa: tiếng Anh, validation mới, `home-interior-clear-200-v3`,
200 asset, filters `{}`. CLIP-only dùng `CLIPTextSource.search_text` với
`candidate_limit=200`; nguồn này gọi `TextSearchService` hiện có và giữ audit.
RRF dùng `create_frozen_text_search_service(...).search_text`, theo runbook
[C3](issue198-text-rrf-service.md). Không dùng riêng `raw_rankings` của một
lượt RRF làm phép đo CLIP độc lập. Không thay HTTP/UI/default, image search,
SigLIP 2, tiếng Việt hoặc dữ liệu C5.

Frozen W6 vẫn có hash
`1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5`.
Profile nháp sao chép pins/provenance của hai nguồn và toàn bộ params C3;
version C3 suy ra từ recipe hiện có là `frozen-text-v1-82638ac20e74a9b2`.
Đây là đối chiếu cấu hình, không phải bằng chứng runtime đã sẵn sàng.

## Rà dữ liệu trước khi khóa

`data/benchmark/issue209-queries.draft.jsonl` gồm 40 câu do AI soạn mới, không
lấy câu/điểm/qrels held-out để thiết kế ngưỡng. `proposed_label` chỉ là gợi ý:
16 ID, 16 OOD, 4 thiếu asset trong snapshot, 4 mơ hồ. Riêng file draft vẫn có `label=null`,
positive IDs rỗng, reviewer/thời gian/lý do còn null. Chưa được gọi đây là
ground truth hoặc dữ liệu đã duyệt. Bản rà và adjudicated là các artifact riêng;
không suy quyền chạy từ việc đã rà/chốt nhãn.

Chi rà hoặc phối hợp Khuê rà thực tế, ghi đúng người thực hiện. Người rà xem
metadata và preview của toàn bộ 200 candidates cho mỗi câu, không nhìn điểm
retrieval, ghi ngày giờ và lý do. Không tự ghi tên reviewer khi chưa có lượt rà.

| Nhãn cuối | Điều kiện |
|---|---|
| `id` | Có asset đáp ứng yêu cầu, positive IDs trong candidate; rà đầy đủ tập liên quan để Recall/nDCG có ý nghĩa. |
| `ood` | Ý định thật sự ngoài miền home/interior, không có asset phù hợp sau rà toàn bộ snapshot; không chỉ vì qrels cũ rỗng. |
| `snapshot_missing` | Thuộc miền home/interior nhưng snapshot không có asset đáp ứng. Báo riêng, không gộp vào OOD. |
| `ambiguous` | Ý định hoặc độ phù hợp chưa thể xác định. Báo số lượng/ca cụ thể, không tham gia tiêu chí ID/OOD. |

Rà semantic near duplicates, gán chung `query_group_id` và ghi
`review.near_duplicate_groups_checked=true` sau khi đã kiểm thực tế. So khớp chuỗi chuẩn
hóa với tập lịch sử chỉ để kiểm trùng; không đọc điểm/positive held-out hoặc
tune theo chúng. Nếu thiếu một bộ chỉ mục chống trùng mà không thể tiếp cận
an toàn, ghi rõ giới hạn, không tuyên bố độc lập hoàn toàn. Không có test
độc lập mới trong đề xuất lượt đầu; kết luận chỉ áp dụng validation nhỏ này.
Nếu bổ sung test, phải tách và khóa nhóm trước; không xem test khi chọn.

Sau rà, tạo bản queries/protocol **locked riêng**, không ghi đè bản nháp hoặc
artifact W6. Khóa final counts, query/label raw-byte SHA-256, candidate hash,
mọi profile, grid, criteria và run agreement có người chốt/ngày/phạm vi.
`run_authorization` ghi `approved_by`, `approved_at`, `scope` theo thỏa thuận
thật; không điền tự động hoặc suy từ việc gửi link issue.
Ghi protocol SHA-256 ở bên ngoài protocol trong thỏa thuận lượt chạy. Không
lấy hash vừa tính ở runtime làm bằng chứng phê duyệt. Nếu nhãn cuối làm số ID
hoặc OOD dưới 16, dừng trước model: sửa/chốt dữ liệu và counts trước khi chạy.
`check_lock` từ chối draft, sai hashes, thiếu review/coverage hoặc sai counts.

## Signal và tiêu chí đã chốt ngày 17/12/2026

Signal `query-top1-full-precision-ge-v1`: xét score của hit đầu trên ranking
đầy đủ, không làm tròn khi so. `< threshold` từ chối toàn query;
`>= threshold` chấp nhận toàn ranking, giữ cả các hit thấp hơn ngưỡng.
`threshold=null` là baseline không ngưỡng, không phải giá trị số 0.

| Profile | Score | Grid đã khóa |
|---|---|---|
| CLIP | cosine | 0.00..0.60, bước 0.02 (31 điểm) |
| C3 | RRF rank constant 20, weights 1/1, windows/limits/cutoff 200 | 0.000..0.095, bước 0.005 và 2/21 (21 điểm) |

RRF chỉ giữ rank; điểm tối đa 2/21 không phải xác suất hoặc cosine. Grid
không được đổi sau khi nhìn score. Không chọn threshold ngoài grid. Không
đổi model/k/weights/corpus/candidate để cải thiện kết quả.

Tiêu chí đã khóa riêng mỗi cấu hình: ít nhất 16 ID và 16 OOD đã rà;
false rejection ID <=6.25% (tối đa 1/16), false acceptance OOD <=25%
(tối đa 4/16), giảm false acceptance ít nhất **0.50 điểm tỷ lệ tuyệt đối**
so với baseline (50 điểm phần trăm), giảm binary nDCG@10 ID <=0.05 tuyệt đối.
Không có execution error nào để chọn dùng. Thứ tự chọn giữa các điểm đạt:
false acceptance tăng dần, false rejection tăng dần, nDCG giảm dần,
threshold tăng dần. Không có điểm đạt: `do_not_use`; thiếu nhãn hoặc có lỗi:
`insufficient_evidence`. Chi đã chốt tiêu chí này khi khóa protocol; chưa cấp quyền chạy.

Đây là phép đo mô tả với mẫu nhỏ, chưa phải cam kết SLA/chất lượng tổng quát.
Nếu có điểm đạt, `use_within_evaluated_scope` chỉ là kết luận evaluation;
phải ghi decision/config/version riêng và bàn giao A4 trước mọi kích hoạt.

## Mẫu số, empty và lỗi

`accepted`, `rejected_by_threshold`, `empty_before_threshold`,
`invalid_input`, `dependency_error` là các trạng thái riêng. Lỗi encoder,
index hoặc version không phải OOD được từ chối thành công. Sai score_type,
profile/pins, thứ tự, score không hữu hạn hoặc ID ngoài candidate làm báo
cáo bị từ chối, không được biến thành một lần rejection.

Bảng mỗi label giữ total, successful, số từng trạng thái. False rejection
ID = rejected_by_threshold / ID thực thi thành công (kể cả empty hợp lệ);
false acceptance OOD = accepted / OOD thực thi thành công. Đồng thời công bố
tỷ lệ trên toàn bộ queries và số/lý do lỗi; mẫu số 0 trả null. Không gọi
empty là rejection thành công. Nhóm snapshot_missing có acceptance riêng.

Recall@5/10, Hit@5/10 và binary nDCG@10 tái sử dụng metric hiện có. **Mọi ID
giữ trong mẫu số**, rejected/empty/error lấy ranking rỗng và điểm 0. Đối chiếu
với baseline cùng queries; không chỉ báo chất lượng các query còn accepted.
Near duplicates được công bố theo groups, không xem các paraphrase là mẫu
thống kê độc lập. Raw score là số JSON đầy đủ, không phần trăm tin cậy.

## Code và kiểm fixture

`evaluation/ood_threshold.py` chỉ kiểm dữ liệu/identity, serialize kết quả
service hiện có và tính decision/trade-off offline. Không khởi tạo encoder,
Qdrant, downloader hoặc chạy retrieval. `observation_from_result` nhận đúng
`SourceRanking` / `FusionSearchResult`, lưu raw result cùng provenance.
Caller của lượt chạy được giao sẽ ghi lỗi dưới dạng
`{query_id, status: dependency_error|invalid_input, reason_code}`; không lưu
exception message có đường dẫn/bí mật. Lỗi lập trình ngoài contract phải dừng
và báo failure, không nuốt lỗi thành OOD.

Từ repo root, Git Bash:

```bash
backend/.venv/Scripts/python.exe -B -m pytest -c evaluation/pytest.ini evaluation/tests/test_ood_threshold.py -q -p no:cacheprovider
backend/.venv/Scripts/python.exe -B -m pytest -c backend/pytest.ini backend/tests/unit/test_issue209_result_adapter.py -q -p no:cacheprovider
```

Đây là fixtures số học và các kiểu kết quả thật chứa giá trị synthetic,
không phải model smoke, benchmark hoặc CI. Tests không mở reference stores.

## Lượt model đã lập kế hoạch, chưa cấp quyền

Một lượt tuần tự CPU, torch threads 4, 40 queries x 2 profiles = **80 calls
service**, tối đa 80 CLIP query encodes + 40 E5 query encodes. Không retry,
không query warm-up bổ sung; baseline/grid dùng lại raw rankings, không gọi
model cho mỗi threshold. Encoders nạp một lần, local_files_only; 0 download,
0 rebuild. Cache chỉ kiểm bytes/đúng revision trước, chưa khẳng định weights
hiện tại đầy đủ. Nếu cache thiếu hoặc startup/pins sai, dừng và báo.

Collector `scripts/run_issue209_thresholds.py` đã có local cùng fixture;
xem [guide runner](issue209-review-and-runner.md). Gate kiểm tiêu chí hợp lệ
và số ID/OOD tối thiểu trước runtime; chưa preflight/run bằng protocol thật.
Chỉ chạy sau khi khóa đầu vào và có quyền chạy cụ thể. Không mở rộng calls
ngầm khi sửa lỗi hoặc tự chạy lại một lượt đã thất bại.

Reference CLIP/E5 được giữ nguyên: kiểm không có writer hoặc hot SQLite
sidecars, tạo private cold copies đúng quy trình C3/#135, hash reference
tree trước/sau. Không mở reference bằng QdrantClient; không copy hot DB
bằng shutil để bỏ qua tình trạng writer chưa rõ. CLIP-only và C3 dùng
clients/copies riêng; mọi nguồn cần qua frozen loader và readiness/pin audit
trước lượt query. Không stop/reset containers/volumes/collections.

Đầu ra cần giữ: locked protocol và external hash; dữ liệu/nhãn có reviewer
và hash; commands/machine/cache/packages; source/config/model/index versions;
raw results/errors/provenance của mọi query/profile; source hashes và reference
hash trước/sau; bảng operating points; ca sai và decision có giới hạn.

## Báo cáo offline sau lượt được giao

Raw JSON có `protocol_sha256`, `queries_sha256`, `profiles` chứa hai arrays
`clip` và `rrf`. Mỗi array có đúng một observation cho mỗi query, kể cả lỗi.
Kết quả thành công dùng serializer nêu trên, không ghép cosine thành RRF.

```bash
backend/.venv/Scripts/python.exe -B scripts/evaluate_issue209_thresholds.py --protocol <locked-protocol.json> --expected-protocol-sha256 <hash-da-chot-ben-ngoai> --queries <reviewed-queries.jsonl> --candidates data/manifests/objaverse_200.json --observations <raw-results.json> --output <report-moi.json>
```

Các dấu `<...>` là đường dẫn/hash thay sau khi có đầu vào thật; chưa có lệnh
model run được phép chạy. Offline script từ chối ghi đè report. Report máy
không thay report diễn giải và decision record của Chi: nếu dùng, bàn giao
signal/threshold/version/biên/scope/empty/error policy cho Quỳnh Anh A4;
nếu bỏ/chưa dùng, ghi rõ không triển khai A4/D3 theo quyết định này. Không
tích CI/review/merge hoặc checklist issue chỉ từ fixture pass.
