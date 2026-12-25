# ADR 0002 — Dịch query Việt→Anh opt-in cho CLIP C5 (#240)

Trạng thái: lựa chọn retrieval của Chi để bàn giao owner review; chưa đổi mặc định
hoặc chốt shared API contract. Bằng chứng: [validation #240](../evaluation/issue240-vi-query-validation.md).

Giữ CLIP/index candidate1000 hiện có. Thêm processor dùng Marian Việt→Anh đã pin,
chỉ dịch khi caller bật module và khai báo `query_language=vi`. Giữ query gốc,
input language, retrieval query/language và model/processor identity riêng;
không dùng input Việt như input Anh để áp C4. English/unspecified passthrough
có provenance. Rollback bằng `QueryProcessingConfig(enabled=False)`.

Lựa chọn dựa trên implementation/cache, không cần encode lại 1.000 assets, và
validation đã khóa: Recall@10 Việt 13,54%→38,89%, binary nDCG@10 10,17%→38,84%;
ranking Anh không đổi. C2 chỉ hỗ trợ so CLIP/SigLIP2 trên candidate200; không
cần thêm index SigLIP2 để hoàn thành phần retrieval của #240.

Đổi lại cần cache translator/dependencies, tăng latency khi chưa cache, và bản
dịch vẫn có lỗi nghĩa. Chỉ 6 ý định validation lịch sử, chưa có test độc lập.
Giữ opt-in, provenance/hash guards và lỗi dependency rõ ràng, không fallback
âm thầm. Source/model/config/index/input hashes và giới hạn RSS measurement
được công bố trong report. API/UI và evaluation tiếp tục theo owner nhận bàn giao.
