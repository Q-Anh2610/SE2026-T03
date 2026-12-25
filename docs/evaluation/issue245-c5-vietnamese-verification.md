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

## Kiểm chứng còn lại

- Đo held-out trên bộ test tách riêng sau khi chốt cấu hình.
- Chạy E2E qua UI/proxy với payload `query_language` và phản hồi thật sau khi UI tích hợp contract.
- Chạy tải đồng thời để kiểm 429/503 trên bản API có rate limit và tiêu chí phản hồi tương ứng.
