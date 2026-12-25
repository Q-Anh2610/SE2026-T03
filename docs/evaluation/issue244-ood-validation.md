# #244 — kiểm kê và quyết định giữ policy tắt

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
