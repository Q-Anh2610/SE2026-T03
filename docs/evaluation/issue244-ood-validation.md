# #244 — kiểm kê và quyết định giữ policy tắt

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


## Tiếp nối v2 — trước calibration

Nhánh `feat/244-ood-calibration-v2`, nền `f35a50de52be0854f5e6b1b7833782966d3c07cc`.
Thống nhất nhãn15/16/5/4 tại comment8072422167 và xác nhận của Chi8072473007.
Thêm protocol v2, sửa validator/mẫu số/tests; operator chạy **73 passed in3.26s**. Chưa chạy model.
Không dùng kết quả69 tests của v1 để nhận v2 đã đạt. Gói final mới được thông báo
kèm SHA-256; chưa có input lock hoặc metrics mới. Policy vẫn tắt.

Các số mẫu và trạng thái kiểm kê v1 bên dưới được giữ làm lịch sử chuẩn bị.
Tiêu chí report hiện tại: FR trên15 ID, FA trên16 OOD, missing5/ambiguous4 riêng;
coverage/quality criteria, model/index/config/grid và ngân sách giữ nguyên.


Ngày25/12/2026; source nền do operator đồng bộ: develop
`41b8e635f9ad4de88941e067868bb2c65c0fd792`, nhánh `feat/244-vi-ood-policy`.
Thay đổi #244 còn local, chưa có source commit/PR hoặc model output.
Operator chạy hai file fixture tests: **69 passed in 3.25s**; không là validation model.
Issue đọc trực tiếp qua GitHub API: [#244](https://github.com/Q-Anh2610/SE2026-T03/issues/244).

**Quyết định hiện tại: giữ policy tắt do chưa đủ nhãn/validation.** Threshold
null; không dùng ngưỡng C4 cho C5. Đây là báo cáo kiểm kê, không phải report
calibration hoặc kết luận chất lượng OOD.

| Nguồn | Đã có | Có thể tái sử dụng | Giới hạn |
|---|---|---|---|
| C4 #209 |40 English:16 ID,16 OOD,4 missing,4 ambiguous; candidate200 | Ý định, review/provenance, positive còn thuộc C5 làm gợi ý | Chưa có nhãn Việt/C5; missing200 có thể đổi khi lên1.000. Không chuyển score/threshold. |
| #240 |12 query validation Anh–Việt/6 nhóm,12.000 qrels C5 |6 Việt ID và positives, giữ nguồn/hashes | Không là nhãn OOD; không suy OOD từ relevant_count0. Không dùng score/ranking để tune. |
| C5 #218 | Prepared, reference CLIP manifest/inputs đã có | Index1.000/512D/Cosine, private-copy audit | Không mở reference bằng Qdrant, rebuild hoặc encode asset. |
| Cache | Thư mục revision CLIP/Marian mặc định hiện diện | Dùng offline sau preflight | Inventory chưa nạp model hoặc rehash weights; bằng chứng hash cache cũ giữ lịch sử riêng. |

Seed Việt có positive counts: microwave16, ottoman7, radiator2, stacked-books6,
vase12, washer4. Hash nguyên byte seed:
`b267e9d40063b37ba36baef5272bde24b2f692b14cd9d4070827e9d9d4cff1a8`; nguồn và hash thực tế nằm trong
[inventory machine-readable](../evidence/issue244-input-inventory.json) và protocol.

34 câu Việt draft mới đã được soạn để review, `label=null`. Còn cần review/chốt
10 ID,16 OOD,4 snapshot_missing,4 ambiguous cùng positive evidence/group/split/
receipt; không cần xin gán lại sáu query seed #240. Khuê/Huyền có thể kế thừa
review C4 còn hợp lệ; không cần gán mới mọi cặp query–asset. Bộ final40 phải khóa
trước score đầu tiên; nếu draft thiếu ở C4 nhưng có trong C5, sửa/đổi draft trước lock.

## Protocol và báo cáo dự kiến

[Protocol v1](../configs/issue244-ood-validation-v1.json) ghi scope/pins, grid,
mẫu số40 nhóm validation, FR/FA/coverage/quality criteria, tie-break, số calls và
ngân sách trước model run. Inputs/receipt hash hiện null, trạng thái blocked.
K3 test đã công bố bị loại theo group registry và review near-duplicate của
người bàn giao; chỉ đọc split/group metadata để lập exclusion, không đọc test
scores/qrels để lựa chọn. Variant cùng ý định giữ cùng split; test độc lập riêng
do Khuê khóa, ngoài collector validation này.

| Kết quả #244 | Hiện tại |
|---|---|
| Query model đã đo |0 |
| ID policy false rejection / OOD false acceptance |Chưa đo; không ghi0% |
| Eligibility / signal coverage |Chưa đo |
| ID Recall@10 / binary nDCG@10 trước–sau rejection |Chưa đo |
| Snapshot_missing / ambiguous accepted/empty |Chưa đo, phải báo riêng |
| Threshold được chọn |null |
| Policy hiện hành |disabled_pending_validation |
| Pytest |Operator:69 passed in3.25s, hai file tests mới; không chạy model |
| HTTP/UI/CI/test độc lập |Không thực hiện trong phần retrieval này |

Runtime/module kiểm full precision top1 trước phân trang; rejection toàn query,
accepted giữ cả hit thấp hơn threshold. Empty/error và ngoài eligibility có
hành vi riêng. [Runbook](../guides/issue244-vi-ood-policy.md) ghi interface/hash,
language mapping, bật/tắt/rollback và công việc các owner.

RSS supervisor #240 khoảng4 MiB bị loại khỏi kết luận lịch sử. Runner #244 có
PID/peak crosscheck riêng, chưa xác minh bằng model run; không nhận enforcement
đã đúng. Thiếu/không đạt crosscheck thì giữ policy tắt và giữ evidence lỗi.

## Theo dõi acceptance criteria

- [ ] Inputs/nhãn/split khóa đầy đủ: mới có6 seed +34 draft và protocol, thiếu review/receipt final.
- [ ] Report validation có mẫu số/FR/FA/coverage/quality: chưa có model run.
- [x] Có quyết định hiện tại giữ tắt, lý do và inventory; chưa là lựa chọn sau calibration.
- [x] Module decision/eligibility pin identity/bật tắt: fixture tests operator69 passed; chưa là model validation.
- [x] Hai file tests mới đạt69 passed in3.25s theo output operator; không nhận CI/model/HTTP đã đạt.
- [x] Phần triển khai không sửa index/reference/C4/#240 hoặc trộn vector spaces.
- [ ] Runbook/contributions/interface có bản local và kết quả fixture tests; còn validation/nhãn và bàn giao cuối.

Chưa đủ điều kiện đóng Issue hoặc ghi validation đạt. Không kéo việc API/UI/
test độc lập vào phạm vi Chi; chúng tiếp tục theo owner sau bàn giao retrieval.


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
