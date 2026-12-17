# Benchmark ảnh same-ID trên candidate200 — Issue #204

Lượt ngày 16/12/2026 do Codex thực hiện cho Issue #204 của Đoàn Thị Minh Khuê.
Service CLIP xử lý đủ 15 query trên snapshot `home-interior-clear-200-v3`.
Split test có 9 query và là kết quả chính. [Issue #204](https://github.com/Q-Anh2610/SE2026-T03/issues/204),
[lệnh tái lập và artifact](../guides/issue204-image-same-id.md).

| Split | Query đạt / tổng | Hit@1 | Hit@5 | Hit@10 |
| --- | ---: | ---: | ---: | ---: |
| **Test** | **9/9** | **3/9 (33,33%)** | **6/9 (66,67%)** | **7/9 (77,78%)** |
| Validation | 6/6 | 3/6 (50,00%) | 4/6 (66,67%) | 5/6 (83,33%) |

Hit yêu cầu đúng asset ID xuất hiện trong K kết quả đầu. Hai query test có
target ngoài top 10 đều là ghế văn phòng. Với `c55d1fbc…`, target đứng hạng
12 và top 1 là một mẫu ghế văn phòng khác. Với `59c1fd83…`, target đứng hạng
13 và top 1 có cùng tên “Office Chair” nhưng khác ID. Raw ghi đủ ID, score
top 10 và rank thật của target trên 200 ứng viên để đối chiếu. [Raw rankings](../../evaluation/results/issue204-image-same-id-v1/raw-results.json).

## Provenance và giới hạn

- Source chạy `af457e9f553e30ca104c395c1285d289253a6f3f`, đã commit manifest,
  nhãn, split và protocol trước khi truy vấn. Git tree tracked sạch trước và
  sau lượt. Seed `204`, filters `{}`, exact cosine, candidate limit `200`,
  config `image-exact-all-filtered-rgb-v1-k200`. [Manifest query](../../data/benchmark/issue204-image-same-id-v1.json),
  [policy và hash](../../evaluation/configs/issue204-image-same-id-v1.json).
- Model `openai/clip-vit-base-patch32@3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`,
  index `issue89-clip-preflight-76d5d2c095b6`. Runner gọi `ImageSearchService`
  trực tiếp và kiểm 200 ID từng ranking. Bản sao Qdrant tạm và reference gốc
  giữ nguyên SHA-256 của storage. Phạm vi đo là chất lượng ranking của service,
  không gồm HTTP, metadata PostgreSQL hay độ trễ người dùng.
- Máy Windows 11 `10.0.26300`, CPU AMD64 Family 25 Model 80, Python 3.13.15,
  torch 2.8.0, transformers 4.57.1, Qdrant client 1.15.1 và Pillow 13.0.0.
  Dùng CLIP cache offline đã có, 4 torch threads và 4 interop threads.
  Lượt chạy từ `2026-12-16T16:40:15.948239Z` đến `2026-12-16T16:40:22.103056Z`.
- Đã sàng lọc 129 asset đủ metadata và loại file theo chính sách, render 30,
  loại 4 ảnh vì hình nhận diện kém, giữ 15 và dừng ở quota. Tất cả PNG chọn
  có hash khác 200 preview đã index, khoảng cách dHash nhỏ nhất là 11/64.
  Ảnh là góc render mới từ chính mesh gốc với nền studio cố định. Mẫu nhỏ và
  thiên về asset GLB có license CC BY, render được theo chính sách. Chưa có
  số liệu từ ảnh chụp độc lập hoặc bối cảnh tự nhiên. Công bố K2 riêng với 20
  query image similarity và 90 query W8.
- Render replay khớp 14/15 PNG, một PNG lệch checksum. Benchmark đọc bản
  khôi phục từ ZIP gốc gồm 15 PNG và manifest đã kiểm 16 mục checksum. Tái
  lập đúng lượt dùng bộ PNG này. Raw JSON có 26.774 bytes, SHA-256
  `f98a7223f3a48d245f13fbfe5342a2f834281dd96f3c55363ba3a1a9e49c3eaa`.

## Kiểm chứng

- `pytest -c evaluation/pytest.ini evaluation/tests` đạt **125/125** với
  `--basetemp` ngắn. Lượt đầu trong sandbox gặp giới hạn độ dài đường dẫn
  Windows ở fixtures lịch sử. Không có thay đổi đối với các bài test đó.
- 77/77 unit tests cho image search, image index manifest và CLIP encoder đạt.
  Các test này dùng fixtures. Lượt đo 15 ảnh dùng CLIP thật và index 200 asset
  đã pin. Tính lại cả sáu giá trị Hit@K từ raw `top_hits` cho hai split cho kết
  quả khớp report.
- `scripts/verify_issue167_evaluation_archives.py` đạt, đối chiếu 54 query,
  178 service calls và 71 protected files. Qrels, split và raw W8 vẫn dùng
  artifact lịch sử. [Phạm vi archive W8](issue167-w8-evaluation-report.md).
