# Policy OOD text C5 tiếng Việt — #244

## Validation v2-02 hoàn tất — quyết định giữ policy tắt

Operator đã chạy đúng một lượt bổ sung theo
[quyết định ngân sách](https://github.com/Q-Anh2610/SE2026-T03/issues/244#issuecomment-8074276358),
source đo `5a913e1cc09b2d62e4a690a9cb084a19406769dd`. Không gán commit tài liệu sau đo làm source thực thi.
Protocol/input lock v2 giữ nguyên `74aac20bc0a27dd60e5263e5ef2a5f7f29731c120d6659f9bb0d7f1b6681c6aa`;40 nhóm validation gồm
15 ID,16 OOD,5 snapshot_missing,4 ambiguous; sáu seed #240 giữ nguyên.
Lượt bổ sung đã sử dụng; không còn lượt model tự động được cho phép.

**Kết quả runner: `validation_complete`, `keep_disabled`, `default_changed=false`.**
Đã kiểm raw report/samples/claim và21 source hashes; audit offline tính lại đầy
đủ201 điểm grid từ ranking đã ghi, không gọi model hoặc benchmark thêm.
[Evidence machine-readable](../evidence/issue244-validation-v2-complete.json).

| Nội dung | Kết quả |
|---|---|
| Calls/CLIP query encodes/translator generations |40/40/40;0 query lỗi |
| Eligibility/signal coverage |40/40 =100% cho cả hai |
| Grid đạt FR=0 và FA<=10% cùng tiêu chí quality |0/201 |
| Threshold được chọn |null; không có operating point hợp lệ |
| Baseline giữ policy tắt |FR0/15; FA16/16; missing5/5 và ambiguous4/4 được trả kết quả |
| ID macro known-positive Recall@10 |29,68% trước/sau khi giữ policy tắt |
| ID macro binary nDCG@10 |23,71% trước/sau khi giữ policy tắt |
| Giữ FR=0: FA thấp nhất trên grid |9/16=56,25% ở0,24; không phải threshold chọn |
| Giữ FA<=10%: FR thấp nhất trên grid |2/15=13,33%, FA1/16=6,25% ở0,27; không chọn |
| Worker/launcher PID |20524/20368; ancestry/process handle đúng worker |
| RSS |265 phép đo; supervisor và self peak cùng1.028.755.456 bytes (~0,96 GiB), crosscheck đạt |
| Thời gian/giới hạn |27,16s /600s; peak dưới3 GiB; admission RAM>=2 GiB |
| Source/reference |Runner kiểm unchanged; manifest/candidate hashes đối chiếu khớp |
| Asset encode/rebuild |0/0 |
| Tests trước lượt đo |Operator95 passed in5.06s; không cộng với82 tests cũ |

Report SHA-256: `a5cfcce35c80dc9a2f85db490a3fdf94d0ec25ef3ca8f5246af7122b32ddc0a8`.
Policy/candidate SHA-256: `63532b0fd77fd1fcc4d039769248e9f6de4a70defc7e5c08d9a2473ed04056f6`, giống policy mặc định hiện có;
status vẫn `disabled_pending_validation`, threshold/report-link trong policy
vẫn null. Không đổi schema policy chỉ để biểu diễn kết quả âm; report riêng ghi
quyết định có bằng chứng. Giữ flag `OODConfig(enabled=False)` và guard C5 cũ.

Gói evidence: `issue244-validation-v2-02-complete-evidence.zip` (1,243,066 bytes),
SHA-256 `9ebf1f3888419234a1b2345acd8c3c410e5198da96f17fb039a935990c09fe61`;
48 checksum nội bộ đã kiểm. Gói gồm raw receipts,
inputs, exact source/tests và metadata, không weights/Qdrant storage.
ZIP nguồn nhãn và receipts lượt v2-01 được giữ nguyên; lượt v2-01 không được
đổi thành calibration hợp lệ sau bản sửa. Biên bản ngân sách giữ trạng thái
`authorized_not_executed` tại thời điểm tạo; claim/report mới ghi đã sử dụng.

### Bàn giao phần embedding/retrieval

- **API (Quỳnh Anh):** module/interface/hash/version và rollback đã có ở phần
  dưới. Theo quyết định owner, tiếp tục tắt policy, threshold null, chưa đưa
  OOD decision C5 vào HTTP; không dùng DTO/ngưỡng C4 hoặc bỏ guard để ép bật.
- **UI (Duy):** giữ hành vi hiện tại theo API owner; không cần thêm trạng thái
  rejection C5 cho bản demo khi policy tắt.
- **Evaluation (Khuê):** report này là validation40 ý định, qrels ID dạng known
  positives, không phải test độc lập #245. Không dùng test K3 để tune grid,
  nhãn hoặc threshold; không khẳng định khả năng OOD tổng quát.
- **Dữ liệu (Huyền/Khuê):** giữ nguyên40 nhãn/split/seed đã bàn giao; không sửa
  nhãn theo score. Snapshot_missing và ambiguous báo riêng, không gộp vào OOD.

Hồ sơ triển khai/validation của Chi đã đủ để review kết luận giữ tắt. Commit
report, PR/review/merge và cập nhật checklist Issue trên GitHub là bước bàn giao
cuối; chưa tự nhận CI/reviewer approval cho nhánh report mới. API/UI và test
độc lập theo owner không kéo dài phạm vi retrieval đã thống nhất của Chi.

Các mục phía dưới lưu lịch sử chuẩn bị và lượt v2-01; kết luận hiện hành là
validation v2-02 hoàn tất ở phần này.

## Một lượt kiểm chứng bổ sung đã được thống nhất — chưa thực thi

PR #247 và #259 đã merge; bản sửa supervisor nằm trên develop
`947d318014b5fc3fb0c8c55a779c91a365897207`.
[Quỳnh Anh cho Chi chủ động chọn thêm đúng một lượt](https://github.com/Q-Anh2610/SE2026-T03/issues/244#issuecomment-8074276358).
Chi chuẩn bị phương án 1 để hoàn tất nghiệm thu RSS, giữ nguyên nhãn đã chốt,
input lock v2, 40 query, grid, tiêu chí lựa chọn, tài nguyên và không retry.

[Biên bản ngân sách bổ sung](../configs/issue244-additional-run-01.json) là
artifact riêng, không sửa protocol đã khóa hoặc nâng ngân sách của lượt v2-01.
Runner thêm flag `--additional-run-01`, kiểm hash biên bản, claim/evidence cũ và
hash pipeline/supervisor nền; chỉ cấp slot mới cố định cho
`data/processed/issue244/validation-v2-02`. Claim mới tạo độc quyền với hậu tố
`-additional-01.json`; dùng lại flag không cấp thêm lượt. Preflight không tiêu
slot, không nạp model; cần cùng flag, protocol/hash và `--output` dự kiến.
Lượt mới lưu biên bản và claim vào raw output/report; source SHA thực tế phải
ghi từ commit có sửa admission này, không gán 947d318 thành source đo mới.

Operator chạy **95 passed in5.06s** ở ba file tests #244; chưa chạy model bổ sung.
Lượt v2-01 vẫn không nghiệm thu RSS và chỉ có
giá trị chẩn đoán. Không sửa/xóa claim hoặc output cũ, không tự chạy thêm lượt
khi v2-02 thất bại. Khi report hợp lệ, không có điểm grid đạt cũng là kết luận
giữ tắt hợp lệ; không cần thay nhãn/grid để tìm threshold. Theo quyết định của
API owner, policy vẫn tắt, threshold null và chưa tích hợp HTTP cho demo, kể cả
nếu có candidate. Không sửa API/UI/index hoặc protocol v1/v2 trong bước này.

## Lượt model v2-01 — không nghiệm thu vì supervisor theo dõi sai PID

Operator đã thực thi một lượt theo source `22fb92727fea14e3eef5f752be76400c80eecfa7`
và input lock `74aac20bc0a27dd60e5263e5ef2a5f7f29731c120d6659f9bb0d7f1b6681c6aa`.
40 query đều thành công;40 retrieval/CLIP encodes/generations,0 asset encode,
0 rebuild,0 failed query. Supervisor báo source/reference giữ nguyên.

Lượt này **không được nghiệm thu**: launcher PID11456, worker PID22312.
Supervisor đọc4.337.664 bytes (~4,14 MiB) của launcher; worker tự báo peak
1.028.022.272 bytes (~0,96 GiB). Loại số4 MiB khỏi kết luận model RAM;
không nhận enforcement RSS realtime đã đúng. Wall supervisor34,55s.
Giữ nguyên worker-report/samples/protocol/preflight/supervisor/decision và claim.
Không sửa receipts lịch sử hoặc gán mã sửa PID sau này thành source đo.

Chỉ số dưới đây là **chẩn đoán, không dùng kích hoạt policy**: coverage eligibility/
signal100%,0 query lỗi,0/201 điểm grid đạt cả hai tiêu chí. Khi FR=0/15, FA thấp
nhất9/16 (56,25%) ở0,24; khi FA<=10%, FR thấp nhất2/15 (13,33%) ở0,27.
Hai ngưỡng này chỉ minh họa trade-off của grid đã khóa, không phải ngưỡng chọn.
ID macro known-positive Recall@10=29,68%, binary nDCG@10=23,71% trước rejection.
Không coi qrels known-positive là bộ relevance đầy đủ cho mọi ID mới.

Quyết định hiện tại: **giữ packaged policy tắt, threshold null**.
[Evidence chẩn đoán và hashes](../evidence/issue244-validation-v2-incomplete.json).
Sửa runner dùng PID handshake được kiểm ancestry và process handle thực;
operator chạy82 tests đạt trong2,62 giây, gồm Windows tiny-worker PID/memory;
chưa có model run bằng code sửa, không hợp thức hóa lượt v2-01.
Ngân sách một lượt đã tiêu thụ; không chạy lại chỉ để làm đẹp RSS hoặc metrics.
Muốn đo lại phải có quyết định/ngân sách mới trước lượt đó, giữ nguyên evidence.

Các phần chuẩn bị bên dưới là lịch sử trước lượt v2-01.


## Protocol v2 trước model run — bộ nhãn đã review

Protocol đang dùng: [issue244-ood-validation-v2.json](../configs/issue244-ood-validation-v2.json).
Khuê/Huyền chốt15 ID,16 OOD,5 snapshot_missing,4 ambiguous; tổng40.
`issue244-id-01-vi` (bồn tắm đặt độc lập) là snapshot_missing theo review,
không ép nhãn để khớp định mức v1. Sáu seed giữ nguyên,34 dòng còn lại là
9 ID,16 OOD,5 snapshot_missing,4 ambiguous. JSONL/receipt schema giữ nguyên.

Protocol v1 và inventory/tests69 trước đây là lịch sử, không sửa đè.
Các số16 ID/4 missing trong phần chuẩn bị v1 bên dưới không còn là yêu cầu
đầu vào hiện tại. Validator và runner mặc định v2; v1 không chạy bằng runner v2.
Mẫu số policy FR là15 ID, FA là16 OOD; diagnostics missing5/ambiguous4 báo riêng.
Grid, rate targets, tie-break, identity và ngân sách40 calls giữ nguyên.

Khuê đã thông báo gói final tại
[comment bàn giao](https://github.com/Q-Anh2610/SE2026-T03/issues/244#issuecomment-8072550706),
ZIP SHA-256 `c28464e64e3caffa5cbf3559f93d8013aef4017693ecb49c18278079664308e9`.
Chỉ khóa input sau khi nhận đúng bytes, kiểm SHA/schema/seed/groups. Chưa ghi
inputs READY hoặc model validation đạt từ thông báo bàn giao. Operator chạy tests v2: **73 passed in3.26s**; chưa có model validation.

Lệnh lock hiện có vẫn dùng được với final inputs; protocol tạo ra là v2.
Model command chỉ chốt sau khi operator preflight READY trên hash v2 đã khóa.


Trạng thái local, operator đã chạy fixture tests: **69 passed / 3,25 giây**. Chưa chạy model hoặc có PR. Packaged policy tiếp tục
**tắt**, threshold/report validation đều null. [Kiểm kê đầu vào và giới hạn](../evaluation/issue244-ood-validation.md).
Đây là phần embedding/retrieval của Chi; API/UI và test độc lập thuộc owner nhận bàn giao.

## Phạm vi và identity

Pipeline dùng đúng `VITextSearchService`/`QueryProcessor` #240 và CLIP C5 hiện có.
Không thay encoder/index, lookup bản dịch từ câu Anh benchmark, sửa output dịch,
encode asset hoặc dùng threshold C4 0,26. Universe là 1.000 asset; top200 là
cửa sổ trả về, không phải candidate200. Chỉ áp policy cho input Việt được dịch
sang Anh bằng processor đã pin, filters hiệu lực rỗng, mode CLIP text, window200.

`app.search.vi_ood_policy.expected_identity()` khóa đầy đủ model/revision/512D/
preprocessing/L2/Cosine, source/candidate hashes, index/manifest/collection/vector,
config/window, translator/revision/preprocessing và processor hash. Processor
hash của #240 còn khóa options, file hashes và dependencies translator.
Manifest pin là `8f14d72383ca0d390664be93d5d2ef19c31cb74749ec9b6b63636c96e30120cd`;
processor là `issue240-vi-query-v1-8b32593b9a0cd145984bae7c370b526f5298133273f849b93243b18099b88c89`.

Policy version `issue244-vi-c5-ood-v1`, signal
`vi-translated-c5-top1-full-precision-ge-v1`. Packaged JSON SHA-256:
`63532b0fd77fd1fcc4d039769248e9f6de4a70defc7e5c08d9a2473ed04056f6`.
Loader kiểm hash ngoài artifact, schema/identity và quan hệ status/threshold/report.
Policy tùy chỉnh phải có expected SHA-256 tường minh từ cấu hình phía server.
Không nhận threshold, identity, policy path/hash hoặc binding từ HTTP request.

## Interface cho Quỳnh Anh

```python
from app.search.vi_ood import (
    OODConfig, VIOODTextSearchService, processor_language, verify_c5_binding,
)

# vi_service là VITextSearchService #240 đã tạo từ C5 baseline của adapter.
# Trong startup/shared lock, trước cosine retrieval đầu tiên, trên cold PRIVATE copy:
binding = verify_c5_binding(vi_service, index_root)
retrieval = VIOODTextSearchService(vi_service, binding=binding, config=OODConfig(enabled=False))

# Trong cùng shared text/image adapter lock, trước mapping DB/phân trang:
result = retrieval.search_text(
    request.query, request.filters,
    query_language=processor_language(request.query_language), candidate_limit=200,
)
raw_candidates = result.raw.candidates   # luôn giữ để kiểm metadata/provenance
query_provenance = result.raw.query      # original/input và retrieval riêng
candidates = result.candidates          # chia trang sau decision
decision = result.decision
```

Binding đọc native manifest/inputs và audit **client đang dùng**, kiểm cold
fingerprint với manifest. Nó không mở Qdrant reference, nạp model hoặc tạo
collection. Caller phải cấp client private, giữ nguyên lifecycle/lock và không
ghi vào index; runtime sản phẩm đã có guard private-copy tại #205. Binding phải
tạo trước query đầu, không audit cold fingerprint trên RAM đã cosine-normalize.
Không gọi lại binder cho từng request. Nó gắn vào đúng service/store/client/
encoder instances; mỗi quyết định đối chiếu lại cấu hình và provenance/versions.

Mapping ngôn ngữ: API `vi`→processor `vi`, `en`→`en`, `und`→`None`.
API giữ nguyên `request.query_language=und` khi serialize/event; `None` chỉ là
biểu diễn nội bộ #240. Không đổi input `vi` thành `en` vì retrieval đã dịch.
Không tự đoán ngôn ngữ hoặc coi mọi layer dùng cùng enum.

`OODDecision` là interface **nội bộ retrieval**, không phải HTTP DTO mới đã
được nhóm duyệt. **Không đưa decision này vào `ThresholdDecision` C4 hiện có**:
validator đó khóa `en`, policy và threshold C4. Quỳnh Anh review/chốt DTO/event/
flag riêng để serialize provenance; Duy dùng contract API sau khi chốt.
Guard C5 cấm `APP_TEXT_THRESHOLD_ENABLED=true` vẫn giữ nguyên. Không bỏ guard
hoặc bật env cũ để kích hoạt #244.

## Quyết định và rollback

| State | Hành vi |
|---|---|
| `accepted` | Top1 full precision >= threshold; giữ toàn bộ ranking, kể cả hit thấp hơn ngưỡng. |
| `rejected_by_threshold` | Top1 < threshold; candidates rỗng cho toàn query trước mọi phân trang; raw vẫn giữ. |
| `empty_before_threshold` | Retrieval hợp lệ rỗng; không có top1, không gọi là OOD rejection. |
| `not_applied` | Giữ nguyên candidates/versions/ranking và trả reason rõ. |

Reasons không áp dụng theo thứ tự: `disabled`, `mode_outside_scope`,
`language_not_declared`, `language_outside_scope`, `processing_outside_scope`,
`filters_outside_scope`, `candidate_window_outside_scope`, `identity_unverified`,
`identity_outside_scope`, `policy_not_validated`. Các trường active policy/signal/
hash/threshold/top1 của `not_applied` đều null. Filters null được loại trước xét
scope. Image/RRF/mock ngoài scope. Wrapper chỉ cung cấp phương thức CLIP text.

Dependency/translation/index/hash/input lỗi giữ lỗi, không tạo decision thành
công hay fallback baseline/mock. API vẫn cần kiểm metadata của raw candidates
trước trả thành công và giữ các quy tắc event/rollback hiện có của owner.
Các trang sau không lấy top1 của riêng trang để quyết định lại.

Rollback: `OODConfig(enabled=False)` giữ pipeline dịch #240 và ranking của nó.
Tắt dịch #240 là cấu hình khác; khi đó query Việt ngoài processing scope OOD.
`enabled=True` với packaged policy hiện tại vẫn `policy_not_validated` nếu đủ
eligibility, không có threshold ngầm. Khi validation đủ bằng chứng mới tạo
artifact candidate riêng; không tự bật default hoặc stack dùng chung.

## Inputs và protocol trước model run

Seed `data/benchmark/issue244/seed-validation.jsonl` giữ sáu query Việt #240 và
toàn bộ positive đã có trên 1.000 asset, không cần xin gán lại. Nguồn receipt/
CSV hashes nằm trong mỗi row và [inventory](../evidence/issue244-input-inventory.json).
Không dùng các score/ranking #240 để chọn threshold.

`data/benchmark/issue244/review-draft.jsonl` có **34 đề xuất chưa review**:
10 ID,16 OOD,4 snapshot_missing,4 ambiguous. Đây là câu Việt do AI soạn theo
ý định C4; `label=null`, không được collector nhận. ID chỉ đề xuất positives C4
còn thuộc C5; không tự khẳng định nhãn mới. Snapshot_missing phải kiểm lại trên
C5 vì asset thiếu ở 200 có thể đã có ở 1.000. Không bắt nhóm gán lại mọi cặp cũ.

Khuê/Huyền review ý định Việt, nhãn miền và nhóm gần trùng; giữ variant/bản dịch
cùng ý định trong một group/split và loại ý định test K3 đã công bố. Nếu cần sửa
draft để tránh near-duplicate test hoặc đổi label, hoàn tất trước khi khóa;
không chạy thử model để chọn nhãn. Chi không chạy test độc lập của Khuê.

Gói final gồm 40 dòng `queries.jsonl`: sáu seed nguyên vẹn +34 dòng đã review.
Các trường mỗi dòng mới, tất cả bắt buộc:

```json
{
  "query_id":"issue244-new-id-01-vi", "query_group_id":"new-intent-01",
  "query":"câu Việt đã review", "language":"vi", "split":"validation",
  "label":"id", "relevant_asset_ids":["ID-THẬT-TRONG-C5"],
  "qrels_scope":"known_positives", "review_status":"reviewed",
  "reviewed_by":"người review thật", "evidence":"link hoặc artifact bằng chứng",
  "rationale":"căn cứ nhãn miền và positive; không dựa trên score"
}
```

Ví dụ này chỉ mô tả schema, không phải nhãn có thể chạy. ID phải có positive
thật; `qrels_scope` là `known_positives` hoặc `complete_candidate1000` theo bằng
chứng thực tế. Ba nhãn còn lại dùng IDs `[]`, scope `not_applicable`. Input lỗi,
query mơ hồ và snapshot_missing không tự biến thành OOD.

`receipt.json` schema `issue244-label-receipt-v1`: `snapshot=home-interior-1000-v1`,
`candidate_ids_sha256=8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64`,
hash nguyên byte `queries_sha256`, danh sách `query_group_ids` sorted,
`reviewed_by`, `review_reference` thực tế, và bốn xác nhận:
`validation_only=true`, `near_duplicate_groups_reviewed=true`,
`published_test_intents_excluded=true`, `domain_labels_from_scores=false`.
Receipt là provenance review, không phải bằng chứng tự động rằng nhãn đúng.

[Protocol v1](../configs/issue244-ood-validation-v1.json) hiện blocked, inputs/hash
chưa khóa. Sau nhận gói, đặt ở `data/processed/issue244/inputs-01/` (ignored).
Runner có action `lock` kiểm hash/seed/nhãn/IDs/counts/groups và tạo protocol mới
bằng exclusive write; không ghi đè template/lịch sử. `run` từ chối draft.

Tiêu chí cố định: grid [-1,1] bước0,01; policy FR ID=0/16, FA OOD<=10% trên16,
coverage eligibility và score đều100%, không lỗi, ID macro known-positive
Recall@10/binary nDCG@10 không giảm sau rejection. Chọn FA thấp nhất rồi ngưỡng
thấp nhất trong số đạt. Snapshot_missing/ambiguous báo riêng, không vào mẫu số
OOD. Empty trước threshold ghi riêng, không tính thành policy FR; thiếu signal
thì giữ tắt. Giới hạn mẫu nhỏ phải đi cùng report; chưa là test độc lập.

## Lệnh và ngân sách

Từ repo root trong Git Bash, operator chạy từng lệnh; agent không chạy pytest/model.

```bash
backend/.venv/Scripts/python.exe -B -m pytest -c backend/pytest.ini backend/tests/unit/test_vi_ood.py backend/tests/unit/test_issue244_validation.py -q
```

Preflight draft chỉ báo blocked và không nạp model:

```bash
backend/.venv/Scripts/python.exe -B scripts/validate_issue244.py preflight
```

Khi đã có **hai file final** ở đúng thư mục, mới dùng:

```bash
backend/.venv/Scripts/python.exe -B scripts/validate_issue244.py lock --queries data/processed/issue244/inputs-01/queries.jsonl --receipt data/processed/issue244/inputs-01/receipt.json --output data/processed/issue244/inputs-01/protocol.locked.json
```

Lệnh model cụ thể chỉ chốt sau khi lock in hash và preflight READY trên protocol
đó; không chạy placeholder/hash draft. CLI `run` yêu cầu `--protocol`,
`--protocol-sha`, output mới và `--acknowledge-model-run`. `--source-sha` chỉ dùng
khi operator cung cấp SHA commit đúng source; chưa commit thì lưu hashes file,
không gán SHA nền thành SHA đo.

Một model worker CPU2/interop2/seed0; một lượt tối đa40 calls,40 CLIP query
encodes,40 generations, không probe/lượt cache/baseline Anh bổ sung, retry0,
download0/asset encode0/rebuild0. Gate RAM trống2 GiB trước worker, disk1 GiB,
wall600s, peak RSS3 GiB. Claim theo protocol hash ngăn chạy lại cùng lock; lỗi
hạ tầng giữ evidence và dừng, không tự cấp lượt mới. Không chạy benchmark để
kiểm docs hoặc sửa số đo lịch sử #240.

Supervisor #244 dùng Win32 API khai báo đầy đủ kiểu, kiểm worker PID và đối
chiếu peak tự báo với peak quan sát. Chưa chạy thật nên chưa xác nhận enforcement.
Nếu không đối chiếu được, giữ tắt/không phát hành candidate hợp lệ; không dùng
số4 MiB cũ làm bằng chứng. Lượt lỗi và partial report giữ nguyên, không retry query.

Worker đọc/audit cold private copy trước retrieval, gọi cùng product pipeline,
lưu từng full ranking/translation/versions/decision/timer, chạy grid offline
trên đúng rankings đó. Supervisor kiểm reference/source không đổi rồi mới
ghi final report và candidate policy/hash nếu đủ bằng chứng. Private RAM có thể
đổi fingerprint do local cosine normalization; không yêu cầu bitwise RAM bất biến.

## Bàn giao theo owner

- Chi: module/tests/protocol/input audit và validation lựa chọn; kết quả pytest/model bổ sung từ output operator.
- Khuê/Huyền: review34 draft và bàn giao nhãn/receipt phù hợp; Khuê giữ test độc lập riêng.
- Quỳnh Anh: review interface, DTO/event/flag/lifecycle integration; giữ C4 guard và lỗi/metadata/event semantics.
- Duy: hiển thị theo DTO API đã chốt, giữ query/ngôn ngữ gốc, không tự suy OOD từ rỗng/score.

Không tự nhận HTTP/UI/CI/approval/merge hoặc test độc lập đã hoàn tất.


### Gói final v2 đã nhận — kiểm tĩnh trước input lock

Đã nhận ZIP ở comment8072550706, SHA-256 khớp
`c28464e64e3caffa5cbf3559f93d8013aef4017693ecb49c18278079664308e9`.
Hai file nguyên byte tại `data/processed/issue244/inputs-01/` (ignored).
Kiểm tĩnh đạt40 query/40 groups theo15/16/5/4,6 seed giữ nguyên, positive IDs
thuộc C5; bồn tắm là snapshot_missing và positive dining table đã bỏ.
[Receipt kiểm tĩnh](../evidence/issue244-input-receipt-v2.json) lưu hashes nguồn.
Tests v2 operator đạt73 passed in3.26s. Operator đã khóa inputs theo v2;
chưa có preflight READY/model run. Không dùng bộ test #245 hoặc tự sửa nhãn/bytes đã bàn giao.

Input lock v2 nguyên byte (ignored): `data/processed/issue244/inputs-01/protocol.locked.json`.
SHA-256: `74aac20bc0a27dd60e5263e5ef2a5f7f29731c120d6659f9bb0d7f1b6681c6aa`.
Lệnh lock operator trả `inputs_locked_no_model_run`; chưa có metrics mới.
