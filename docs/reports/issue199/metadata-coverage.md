# Coverage metadata và phân bố category nguồn — Issue #199

Snapshot: `home-interior-1000-v1`; số record: 1.000.

SHA-256 assets.json: `7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73`.

## Phương pháp

Thống kê offline trên manifest đã chốt, không sửa metadata. Reviewer: AI assistant.

- missing: không có key.
- null: có key nhưng giá trị là null.
- empty: chuỗi rỗng/chỉ whitespace hoặc list/dict rỗng.
- present: các giá trị còn lại; số 0 và false vẫn được tính có giá trị.
- List không rỗng được tính present; không suy ra từng phần tử đều hữu ích.
- Coverage chỉ phản ánh có giá trị, không xác nhận đúng nội dung.

## Coverage

| Trường | Có giá trị | Missing | Null | Empty | Coverage |
|---|---:|---:|---:|---:|---:|
| asset_id | 1000 | 0 | 0 | 0 | 100.0% |
| source | 1000 | 0 | 0 | 0 | 100.0% |
| source_id | 1000 | 0 | 0 | 0 | 100.0% |
| source_url | 1000 | 0 | 0 | 0 | 100.0% |
| author | 1000 | 0 | 0 | 0 | 100.0% |
| license | 1000 | 0 | 0 | 0 | 100.0% |
| name | 1000 | 0 | 0 | 0 | 100.0% |
| description | 727 | 0 | 0 | 273 | 72.7% |
| tags | 793 | 0 | 0 | 207 | 79.3% |
| category | 828 | 0 | 172 | 0 | 82.8% |
| thumbnail_path | 1000 | 0 | 0 | 0 | 100.0% |
| model_path | 0 | 0 | 1000 | 0 | 0.0% |
| formats | 1000 | 0 | 0 | 0 | 100.0% |
| face_count | 1000 | 0 | 0 | 0 | 100.0% |
| checksum | 0 | 0 | 1000 | 0 | 0.0% |
| ingestion_status | 1000 | 0 | 0 | 0 | 100.0% |
| model_version | 0 | 0 | 1000 | 0 | 0.0% |
| index_version | 0 | 0 | 1000 | 0 | 0.0% |

## Phân bố category nguồn

Đếm đúng chuỗi nguồn; không trim, dịch, gộp hoặc thay bằng nhãn curation. Chuỗi được biểu diễn bằng JSON để nhìn rõ whitespace nếu có.

- Số giá trị category nguồn khác nhau, không rỗng: 10.
- Số record không có giá trị category: 172.

| Category nguồn | Số record | Tỷ lệ trên 1.000 |
|---|---:|---:|
| "furniture-home" | 491 | 49.1% |
| "architecture" | 141 | 14.1% |
| "electronics-gadgets" | 64 | 6.4% |
| "art-abstract" | 42 | 4.2% |
| "food-drink" | 33 | 3.3% |
| "cultural-heritage-history" | 25 | 2.5% |
| "fashion-style" | 23 | 2.3% |
| "animals-pets" | 7 | 0.7% |
| "cars-vehicles" | 1 | 0.1% |
| "characters-creatures" | 1 | 0.1% |

## Giới hạn

- Category nguồn có thể thiếu, rộng hoặc không phản ánh chính xác đối tượng trong preview; không coi đây là ground truth.
- Số giá trị category khác nhau không chứng minh các lớp độc lập hoặc dữ liệu cân bằng.
- Không dùng category nguồn thay reviewed_category_vi.
- Metadata có giá trị không chứng minh model đã tải, DB đã nạp, asset searchable hoặc model/index version đã được triển khai.
- Checksum trong metadata không được hiểu thành checksum preview; preview được kiểm qua mapping riêng.
- Không suy ra chất lượng retrieval hoặc benchmark từ thống kê này.
