# Báo cáo K3 — đánh giá C5 CLIP trên 1.000 asset

Lượt đo #205 ngày 21/12/2026 dùng snapshot `home-interior-1000-v1`. Quality tiếng Anh trên tập test đạt Recall@10 65,37% và nDCG@10 67,92%. Cả chín query tiếng Việt của tập test có kết quả và không có asset liên quan trong top 10. Latency ghi nhận 220/220 request thành công. E2E qua UI/proxy đạt 28/28 ca trên hai cấu hình trình duyệt.

## Đầu vào và môi trường

| Hạng mục | Giá trị |
| --- | --- |
| Source đo và build UI | `e364e35b4c7aec0381c6f896147d9eb0301b785d` ([PR #234](https://github.com/Q-Anh2610/SE2026-T03/pull/234)) |
| Snapshot và split | 1.000 candidate IDs từ #199, 15 nhóm Anh–Việt, seed 205, 12 query validation và 18 query test |
| Qrels | 30.000 dòng đầy đủ, 151 bất đồng do hai reviewer chốt, relevance từ 0 đến 2 |
| PostgreSQL | 17.12, migration `0005`, bản test riêng của #201 với quyền ghi search events và feedback |
| Qdrant | Bản sao local private, client 1.15.1, collection `issue218_home_interior_1000_clip_v1`, vector `clip_6f3a271647617274`, 512D/Cosine |
| Encoder | `openai/clip-vit-base-patch32` revision `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`, `clip-slow-processor-rgb-l2-v1`, CPU và cache offline |
| Index và cấu hình | `issue218-home-interior-1000-v1-clip-v1`, `clip-text-exact-all-filtered-v1-k200`, `image-exact-all-filtered-rgb-v1-k200`, ngưỡng C4 tắt |
| Máy và thư viện | Windows 11 build 26300, AMD64 16 luồng logic, Python 3.13.15, Torch 2.8.0, Transformers 4.57.1, HTTPX 0.28.1, Uvicorn 0.54.0, psycopg 3.3.6 |

Manifest khóa pin source, candidate IDs, qrels, cấu hình HTTP, lịch latency và SHA-256 của biên bản kiểm hai API. Metadata, attribution và license giữ theo #199. Ảnh cho latency theo manifest nguồn W8 có provenance riêng. Bản đối chiếu #224 và preflight C5 xác nhận đúng tập 1.000 ID. [Cấu hình đo đã khóa](../../evaluation/configs/issue205-c5-clip-measurement.locked.json) · [Manifest quality](../../data/benchmark/issue205/quality-inputs.lock.json) · [Đối chiếu #224](https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7888083973) · [Bàn giao C5](https://github.com/Q-Anh2610/SE2026-T03/issues/205#issuecomment-7898866533)

## Quality text Anh–Việt

Chạy tuần tự Anh rồi Việt trong validation, sau đó Anh rồi Việt trong test. HTTP page 1, limit 12, filters rỗng, timeout 30 giây, không retry. Recall tính macro theo query với relevance ≥ 1. nDCG@10 dùng relevance nhị phân. Mỗi nhóm ngôn ngữ và split được báo riêng.

| Split | Ngôn ngữ | Query | Recall@5 | Recall@10 | nDCG@10 |
| --- | --- | ---: | ---: | ---: | ---: |
| Validation | Anh | 6 | 62,30% | 71,33% | 82,66% |
| Validation | Việt | 6 | 5,21% | 13,54% | 10,17% |
| Test | Anh | 9 | 48,65% | 65,37% | 67,92% |
| Test | Việt | 9 | 0,00% | 0,00% | 0,00% |

Toàn bộ request trả HTTP 200, `mock=false`, đúng versions và search event có trong PostgreSQL. Không có query trả kết quả rỗng. Top 10 có asset liên quan ở 2/6 query Việt validation và 0/9 query Việt test. Kết quả áp dụng cho bộ query và cấu hình đã khóa. Lượt này đo quality text, latency text/ảnh và hành vi E2E ảnh.

## Latency HTTP text và ảnh

Mỗi modality có 5 cold, 5 warm-up và 100 warm, chạy một client tuần tự theo lịch pin. Mỗi mẫu cold dùng một tiến trình API mới và bản sao Qdrant cùng fingerprint. Timer monotonic bao trọn HTTP đến hết response body. Khởi động đến health được ghi riêng, gồm cả nạp CLIP và probe khởi động. Toàn bộ 220 request trả HTTP 200 và 220 search event được đối chiếu với PostgreSQL.

| API | Cold p50 / p95 (ms) | Warm-up p50 / p95 (ms) | Warm p50 / p95 (ms) | Start → health p50 / p95 (s) | Warm success/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Text | 374,2 / 418,0 | 217,7 / 440,0 | 204,0 / 277,2 | 25,5 / 29,3 | 4,58 |
| Ảnh | 558,7 / 588,2 | 489,7 / 787,9 | 384,8 / 565,0 | 22,9 / 23,2 | 2,42 |

p50/p95 dùng nearest-rank. Với 5 mẫu cold, p95 là giá trị lớn nhất quan sát được. Cold ở đây đo lần tìm kiếm đầu của tiến trình API mới, trong khi PostgreSQL và cache hệ điều hành có thể đã ấm. Throughput là tốc độ một client tuần tự trên máy đo.

## E2E qua UI và reverse proxy

Production build của frontend tại source đo chạy qua Vite preview reverse proxy. Fixture pin 1.000 ID, checksum ảnh JPEG từ gói #199, metadata bộ lọc và versions hai API. Chạy một worker Playwright và không retry.

| Cấu hình | Stack C5 thật | Lỗi phụ thuộc cô lập | Tổng đạt |
| --- | ---: | ---: | ---: |
| Chrome desktop 1280×900 | 12/12 | 2/2 | 14/14 |
| Chrome giả lập Pixel 7 | 12/12 | 2/2 | 14/14 |
| Tổng | 24/24 | 4/4 | 28/28 |

Các ca kiểm list đủ 1.000 ID, tìm kiếm text và ảnh, phân trang, AND filters, trạng thái rỗng, mở chi tiết và quay lại. Các ca feedback kiểm cả hai nhãn, xác nhận 10 feedback và 28 search event trong PostgreSQL, đồng thời kiểm từ chối asset ngoài trang kết quả. Bốn ca 503 dùng API thật với dependency tìm kiếm được tắt có chủ đích và xác nhận request ID cùng thông báo lỗi trên UI. Phạm vi trình duyệt là Chrome desktop và mobile emulation.

## Lệnh và bằng chứng

Các runner trên máy đo đọc gói private đã xác minh. Chạy từ worktree source đã pin với môi trường Python của backend. Ba dòng dưới đây ghi tên lệnh thực tế với đường dẫn runner được rút gọn.

```powershell
rtk proxy <python-backend> -B -u -X utf8 <work>/run_issue205_c5_quality.py
rtk proxy <python-backend> -B -u -X utf8 <work>/run_issue205_c5_latency.py
rtk proxy <python-backend> -B -u -X utf8 <work>/run_issue205_c5_e2e.py
```

Runner dùng API thật qua Uvicorn một tiến trình trên `127.0.0.1:18705`. Runner E2E build bằng `tsc --noEmit` và `vite build`, sau đó chạy `playwright test --config playwright.config.cjs` hai lượt qua proxy `127.0.0.1:18706`. Cấu hình nguồn và cách đưa PostgreSQL test cùng Qdrant private vào runtime nằm trong runbook. [Runbook C5](https://github.com/Q-Anh2610/SE2026-T03/blob/e364e35b4c7aec0381c6f896147d9eb0301b785d/docs/guides/issue205-c5-api-runtime.md)

Phản hồi HTTP gốc, metrics từng query, lịch latency, báo cáo Playwright, fixture và log nằm trong ba thư mục bàn giao riêng. Manifest bằng chứng liệt kê thư mục, hash từng artifact, hash runner và kết quả đầy đủ để reviewer đối chiếu. Repo lưu báo cáo và manifest. [Manifest bằng chứng K3](../evidence/issue205-k3-results-20261221.json)

Đây là lượt K3 riêng cho C5 CLIP. W8/K2, E5/RRF và quality ảnh có phạm vi khác. Các kết quả K3 đã sẵn sàng cho review trên [Draft PR #219](https://github.com/Q-Anh2610/SE2026-T03/pull/219).
