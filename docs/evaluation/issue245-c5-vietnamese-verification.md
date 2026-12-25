# Kiểm chứng API tìm kiếm tiếng Việt C5 — Issue #245

Phạm vi kiểm là adapter dịch opt-in từ [PR #246](https://github.com/Q-Anh2610/SE2026-T03/pull/246#issuecomment-8060837643), tại commit `8dd62ab9f26e624025b4442b97ca20e101f6db75`. Hai chế độ dùng cùng commit, snapshot `home-interior-1000-v1`, CLIP và index #218. [Báo cáo K3 nền](issue205-k3-evaluation-report.md)

## Smoke API và PostgreSQL

Khởi động API từ commit bàn giao trên stack test riêng theo runbook C5, dùng bản sao Qdrant và schema PostgreSQL candidate1000. Bật `APP_C5_VI_QUERY_ENABLED=true` với cache Marian đúng revision, cache size 128 và timeout 10 giây. Giữ C5 threshold tắt. Cấu hình Python và cache nằm ngoài Git.

Trỏ biến `ISSUE245_DATABASE_URL` tới PostgreSQL test/schema mà API dùng. DSN kiểm chứng chỉ cần quyền đọc. Từ checkout #245, chạy:

```powershell
rtk proxy <python-backend> scripts/smoke_issue245.py --origin http://127.0.0.1:18715 --mode translated --candidates <candidate-ids.txt> --output <smoke-translated.json>
```

Lặp lại với `--mode baseline` sau khi khởi động API từ cùng commit với cờ dịch tắt. Script kiểm query gốc và thông tin truy vết, phiên bản, ứng viên thuộc snapshot, trang hai không trùng trang một, trạng thái rỗng do filter và search event trong PostgreSQL. Phiên bật dịch kiểm thêm cache hit và luồng Anh giữ nguyên câu đầu vào.

## Đo chất lượng qua HTTP

Dùng [gói validation đã bàn giao](https://github.com/Q-Anh2610/SE2026-T03/issues/240#issuecomment-8054946315) gồm 6 nhóm, 12 query Anh–Việt và 12.000 dòng qrels. Gửi `query_language` ở cả hai lượt. Cố định filters rỗng, page 1, limit 12, timeout 30 giây, một worker và không retry. Tính Recall@5/10 và nDCG@10 nhị phân với relevance ≥1, macro theo ngôn ngữ. Bộ test K3 nằm ngoài phép chọn cấu hình.

## Kết quả trên stack riêng

Lượt đo `20261225T082831725978Z` chạy trên Windows với API cục bộ, PostgreSQL schema bản 0005 được phục hồi từ gói candidate1000 và bản sao Qdrant của index #218. Đối chiếu đủ 1.000 candidate IDs và SHA-256 của 8 tệp Marian.

- Unit test adapter trên commit bàn giao đạt 58/58.
- Smoke đạt 4/4 ca ở mỗi cấu hình. Cả 8 search event khớp phản hồi HTTP trong PostgreSQL. Với dịch bật, câu Việt gốc và thông tin truy vết bản dịch được lưu trong search event.
- Hai lượt validation dùng cùng thứ tự 12 query, đều trả HTTP 200 và đúng phiên bản. Danh sách asset có thứ tự của cả 6 query Anh giống nhau giữa hai lượt.

| Ngôn ngữ | Cấu hình | Recall@5 | Recall@10 | nDCG@10 |
| --- | --- | ---: | ---: | ---: |
| Việt | Baseline | 5,21% | 13,54% | 10,17% |
| Việt | Bật dịch | 26,74% | 38,89% | 38,84% |
| Anh | Baseline | 62,30% | 71,33% | 82,66% |
| Anh | Bật dịch | 62,30% | 71,33% | 82,66% |

Trên 6 query Việt của validation, mức tăng lần lượt là 21,53, 25,35 và 28,67 điểm phần trăm. Kết luận giới hạn trong bộ validation này.

| Kết quả gốc | SHA-256 |
| --- | --- |
| `smoke-baseline.json` | `41a67fa5f5f9c0cb53d8418403901b44192a10485ff2358122024aaeaf66fcf9` |
| `smoke-translated.json` | `a01998f9885613bab76bd1b8908f2afc7e4e6ae3dec9c5471c8c880b68fc17f4` |
| `quality-baseline.json` | `818ce52c235de634e69dad9089de5d8fcd1a1df0e19a69495d82fd0a631ce1a3` |
| `quality-translated.json` | `1c259551bcf8fcb4e38035fc7a4895737a57384a00f03d7a92fc91c24c6e4829` |

## Protocol test giữ riêng v1

Đo mức thay đổi chất lượng tìm kiếm text khi bật adapter Việt→Anh. Dùng một bộ query và qrels mới trên cùng snapshot 1.000 asset. Bộ test K3 đã công bố, validation #240 và các ví dụ đã dùng để xây dựng hoặc rà adapter nằm ngoài lượt đo này.

### Khóa đầu vào trước khi chạy

1. Chuẩn bị 9 nhóm ý định mới, mỗi nhóm gồm một câu Việt và một câu Anh cùng ý, tổng 18 query. Đối chiếu nhóm ý định với các bộ đã công bố và ví dụ smoke để loại trùng nghĩa hoặc diễn đạt lại. Xác nhận hai câu cùng ý trước khi chấm.
2. Hai người chấm độc lập theo [quy trình #205](issue205-candidate1000-protocol.md), chấm đủ 1.000 asset cho mỗi nhóm rồi xử lý bất đồng. Mỗi cặp câu dùng chung điểm relevance 0–3 cho cùng asset. Khóa 9.000 phán đoán theo ý định, xuất thành 18.000 dòng qrels theo query. Rà đủ 1.000 ID đúng snapshot cho từng query, không trùng dòng, không thiếu điểm và có ít nhất một asset relevance ≥1 cho từng nhóm. Xử lý lỗi đầu vào trước khi xem ranking.
3. Lập manifest test riêng ghi checksum SHA-256 của query, qrels, danh sách candidate IDs, snapshot, index, tệp cấu hình và runner, cùng SHA API kiểm chứng. Giữ query và qrels test trong gói riêng tới khi khóa xong. Bộ dữ liệu test và manifest thực thi chưa được bàn giao trong lượt chốt protocol này.

### Chạy hai cấu hình đã định trước

- Dùng SHA API `8dd62ab9f26e624025b4442b97ca20e101f6db75` của PR #246, snapshot, PostgreSQL và bản sao Qdrant theo [lock C5 #205](../../evaluation/configs/issue205-c5-clip-measurement.locked.json). So sánh `APP_C5_VI_QUERY_ENABLED=false` và `true` trên cùng SHA. Phiên bật dùng Marian `Helsinki-NLP/opus-mt-vi-en@c8d2853e77f5fae31124d993e0b35176b1c8914e`, cache 128, timeout dịch 10 giây. Giữ threshold tắt theo cấu hình validation #245.
- Khởi động API riêng cho mỗi chế độ. Kiểm checksum và chạy smoke bằng query ngoài bộ test trước mỗi lượt. Gửi `POST /api/v1/search/text` với câu gốc và `query_language` đặt rõ `en` hoặc `vi`. Dùng filter rỗng, trang 1, limit 12, timeout HTTP 30 giây, một worker và không retry từng query. Chạy baseline trước, bật dịch sau. Mỗi lượt chạy đúng 18 request đo, xếp tiếng Anh trước tiếng Việt, rồi theo ID tăng dần trong từng ngôn ngữ.
- Đối chiếu HTTP 200, phiên bản, query gốc, ID nằm trong snapshot và không trùng, provenance đúng chế độ. Phiên bật phải dịch query Việt và giữ nguyên query Anh. Lưu HTTP status, request ID, search event ID, asset IDs theo thứ tự, provenance và lỗi theo từng query. Kết quả rỗng hợp lệ tính điểm 0. Lỗi HTTP/timeout, fallback ngoài protocol hoặc lệch phiên bản làm phép so sánh chưa đủ điều kiện kết luận. Giữ kết quả và lỗi của cả hai lượt, không bỏ mẫu để tính điểm. Nếu hạ tầng lỗi, chỉ chạy lại cả cặp sau khi sửa hạ tầng, ghi lý do và giữ bằng chứng lần lỗi.

### Tính điểm và đọc kết quả

- Dùng relevance ≥1, tính Recall@5, Recall@10 và nDCG@10 nhị phân rồi lấy trung bình theo query, riêng cho 9 câu mỗi ngôn ngữ. Báo cả điểm từng cấu hình, chênh lệch theo điểm phần trăm, số query, số query lỗi và checksum tệp gốc. Báo thêm chênh lệch theo nhóm để thấy trường hợp cải thiện hoặc giảm.
- Hai chỉ số chính của tiếng Việt là Recall@10 và nDCG@10. Ghi nhận tín hiệu cải thiện trên bộ này khi cả hai tăng, hai lượt đầy đủ và thứ tự asset trả về cho từng query Anh giống nhau. Recall@5 là chỉ số bổ sung. Kết luận giới hạn trong bộ test này. Giữ kết quả dù đạt hay không đạt tiêu chí, và không dùng điểm test để chỉnh dịch, ngưỡng hay đổi cấu hình mặc định.

## Kết quả held-out và kiểm chứng tích hợp

Held-out đã khóa 18.000 dòng qrels, 9 query mỗi ngôn ngữ. SHA-256 của qrels là `e5f1aa4ed3579e60031f7e655c5e5a84ff81086424ba507f282c6a1196f58194`. Hai lượt chạy cùng SHA API `8dd62ab`, 18/18 HTTP 200 mỗi lượt.

| Ngôn ngữ | Recall@5 | Recall@10 | nDCG@10 |
| --- | ---: | ---: | ---: |
| Việt, baseline → bật dịch | 0,00% → 28,89% | 7,78% → 34,68% | 3,46% → 35,22% |
| Anh, cả hai cấu hình | 37,53% | 51,65% | 48,76% |

Cả 9 ranking tiếng Anh giữ nguyên. Kiểm chứng tích hợp local tại `f35a50d` qua Chrome desktop và mobile giả lập đều xác nhận query gốc, `query_language=vi`, HTTP 200 và kết quả thật. Tải hỗn hợp có 12 HTTP 200, 8 HTTP 429 cùng `Retry-After` và đúng 12 search event, với ngưỡng 8 text và 4 ảnh trong 60 giây. Khi pin index sai, cả text và ảnh trả `503 SEARCH_UNAVAILABLE`, log `service_not_ready` và không ghi event.

## E2E thật trong CI

Workflow **Frontend and API contract** có job `c5-live` chạy theo `workflow_dispatch` trên runner riêng gắn nhãn `c5-candidate1000`. Workflow tự khởi động frontend từ checkout của job, bật `VITE_QUERY_LANGUAGE` và chuyển `/api` tới backend loopback. Job kiểm hai cấu hình desktop/mobile và tải lên báo cáo Playwright.

Trước khi chạy workflow, chuẩn bị backend trên cùng runner theo [runbook C5](../guides/issue205-c5-api-runtime.md), tại đúng SHA của ref được chọn. Dùng PostgreSQL test, bản sao Qdrant candidate1000, cache CLIP/Marian đã pin, bật dịch và tắt threshold. Khai báo repo variables `C5_E2E_API_URL` (loopback với cổng riêng) và `C5_E2E_BACKEND_SHA` (SHA đầy đủ của backend đang chạy). Job từ chối stack sai SHA hoặc response sai snapshot/index. Chỉ dispatch từ ref tin cậy. Runner, phiên bản stack và gói dữ liệu riêng cần được cấp sẵn trước khi dispatch.

## Kiểm chứng còn lại

- Xác nhận lượt `c5-live` thành công trên GitHub Actions và lưu report desktop/mobile.
- Review PR #249, kiểm required checks trên head mới nhất và tích hợp theo quy trình nhóm.
