# C4 #209 — bàn giao decision cho A4/D3

Ngày17/12/2026. Phạm vi bàn giao là kết quả evaluation, chưa phải triển khai hoặc kích hoạt sản phẩm. Report: `docs/evaluation/issue209-ood-threshold-results.md`; machine decision: `evaluation/results/issue209-c4-v1/decision.json`.

| Mục | CLIP | C3 RRF |
|---|---|---|
| Decision |use_within_evaluated_scope|do_not_use top1 fusion threshold|
| Signal |full-precision top1 cosine|top1 RRF score không đạt tiêu chí guard|
| Threshold |**0.26**|**null — không triển khai guard này**|
| Signal version |query-top1-full-precision-ge-v1|query-top1-full-precision-ge-v1|
| Config |clip-text-exact-all-filtered-v1-k200|frozen-text-v1-82638ac20e74a9b2|
| Runtime C3 |Không dùng fusion thay CLIP-only measurement|frozen-text-v1-82638ac20e74a9b2; k20/weights1:1/window200|

Decision version: `issue209-c4-threshold-validation-v1`. Exact identity/model revisions/index/vector/corpus hashes trong decision.json và authorized protocol, không suy version từ tên ngắn.

## Contract cần giữ nếu được giao triển khai A4

- Chỉ phạm vi tiếng Anh, candidate200 đã pin, filters `{}`, đúng model/index/config. Không tự áp dụng vào cấu hình khác hoặc mặc định cho mọi request.
- `top1 <0.26`: rejected_by_threshold, từ chối toàn query. `top1 >=0.26`: accepted, giữ nguyên ranking. Không round score trước so sánh, không lọc từng hit và không gọi score là phần trăm tin cậy.
- Ví dụ CLIP:0.259999999 → reject;0.26 → accept;0.260000001 → accept. Baseline null có nghĩa không áp threshold.
- Ranking rỗng hợp lệ trước threshold giữ empty_before_threshold. Input/dependency/config/index/version error giữ lỗi theo service hiện có; không biến thành OOD rejection, không silent fallback.
- Giữ query-level state và phiên bản khi owner thiết kế HTTP contract riêng. D3 chỉ hiển thị theo contract A4 thực tế, không tự đoán “không có asset phù hợp” từ score hoặc ranking rỗng.
- RRF tiếp tục retrieval baseline theo C3 nếu được sử dụng; quyết định này không bỏ fusion service hoặc đổi default. Không chuyển ngưỡng0.26 sang RRF.

## Giới hạn cần truyền đạt

CLIP0.26 đạt FR0/16, OOD FA0/16 và không giảm ID nDCG@10 trên validation này, nhưng vẫn nhận3/4 snapshot_missing và4/4 ambiguous. Đây không phải bộ kiểm định mọi query không có relevant asset. Không có independent test;16 mẫu mỗi nhóm chính, một trường hợp đổi tỷ lệ6.25 điểm phần trăm.

Năm cặp thiếu bằng chứng là relevance0 theo policy do Chi chốt;7/10 cặp profile/query/asset xuất hiện top10. Không mô tả nhãn là ground truth vật lý hoàn hảo hoặc review độc lập không AI.

## Trạng thái giao nhận

Người dự kiến tiếp nhận: @Q-Anh2610 cho A4, @nvndy27 cho D3; @doanminhkhue25 review evaluation. Chi đã công bố decision và evidence tại [comment #209](https://github.com/Q-Anh2610/SE2026-T03/issues/209#issuecomment-7795529117); chưa tuyên bố các thành viên đã xác nhận tiếp nhận hoặc có quyền bật threshold. Không tự triển khai A4/D3/API/UI/default trong C4.

Evidence ZIP: `issue209-c4-validation-evidence-20261217.zip`, SHA-256 `a7367f512dad5e7fdf0246ee9ebf4aa8a47bd7b5278d3edba8126baa5c933965`. [ZIP công khai](https://github.com/user-attachments/files/36480145/issue209-c4-validation-evidence-20261217.zip), đã tải lại và kiểm checksum; chưa cấp quyền chạy lại model từ gói evidence.
