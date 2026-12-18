# Dataset card — Objaverse interior subset

## 1. Mục đích và phạm vi

Dataset phục vụ semantic search cho thư viện 3D assets nội thất và đồ gia dụng, sử dụng preview ảnh và metadata. Không mặc định toàn bộ mesh/model 3D đã được tải hoặc kiểm chứng.

Người phụ trách: Trịnh Thị Thu Huyền (@TrinhHuyen05).

Các công việc liên quan:

- Kiểm chứng dữ liệu W4: #92 và PR #94.
- Corpus metadata và đối chiếu DB–payload W5: #101 và PR #102.
- Sample setup/smoke W7: #142 và PR #143.
- Snapshot mở rộng 1.000 asset: #199 và PR #213.

Bằng chứng của từng snapshot và từng lần kiểm chứng được ghi riêng; không coi kết quả lịch sử là một lượt kiểm mới.

## 2. Nguồn dữ liệu và license

Nguồn dữ liệu là Objaverse, kèm metadata và liên kết nguồn của từng asset.

Thông tin truy vết gồm:

- `asset_id`: định danh trong hệ thống.
- `source`, `source_id`: nguồn và định danh gốc.
- `source_url`: liên kết trang nguồn.
- `author`, `license`: tác giả và token license theo metadata nguồn.

Các file annotations giữ metadata nguồn; manifest chứa record đã chuẩn hóa. Provenance và curation đi kèm ghi thông tin chuẩn bị dữ liệu, preview, checksum và quyết định lựa chọn.

License của repository không mặc định áp dụng cho mọi asset. License database không thay thế license riêng của từng object. Khi sử dụng hoặc bàn giao, giữ attribution, license notices và các điều kiện tương ứng với từng asset.

Với snapshot `home-interior-1000-v1`, phạm vi sử dụng đã xác nhận là nội bộ học tập/nghiên cứu, phi thương mại. Attribution, license URL và giới hạn được ghi trong `attribution.csv`, `SOURCE_NOTICE.md` và bằng chứng đi kèm gói.

## 3. Các snapshot

### home-interior-clear-200-v3

- Số lượng: 200 asset.
- Manifest: `data/manifests/objaverse_200.json`.
- Phạm vi: candidate cho benchmark text hiện có, benchmark ảnh v1 và thử nghiệm text E5/RRF tại #91.

SHA-256 bytes của manifest:

`9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd`

### home-interior-354-v1

- Số lượng: 354 asset.
- Manifest: `data/manifests/home-interior-354-v1/assets_354.json`.
- Thành phần: giữ nguyên 200 record mốc và bổ sung 154 asset.
- Phạm vi: snapshot mở rộng phục vụ retrieval W4.

SHA-256 bytes của manifest:

`93f65237ca51060aad75f0f672b2b16f76c89a64dce64d7473791f428e944614`

Bộ 200 là tập con của bộ 354. Hợp hai bộ có 354 asset, không phải 554.

### home-interior-setup-sample-v1-draft

- Mục đích: sample 5 asset phục vụ setup/smoke, không thay thế candidate 200 hoặc snapshot 354.
- Nguồn: `data/manifests/objaverse_200.json`, snapshot `home-interior-clear-200-v3`.
- Quy tắc chọn: 5 asset đầu theo asset_id tăng dần.
- Selection recipe: `asset-id-sorted-prefix-v1-draft`.
- Trạng thái lựa chọn: `sample_selection_confirmed`.
- Script: `scripts/prepare_dataset_sample.py`; chỉ hỗ trợ `count=5`.
- SHA-256 của `assets.json`: `382edf90aaa35cb02bd2b60deba403aa54a5b0f8f4bd2d3560c679b2ea0b4a6d`.

Tên sample và recipe chứa `draft` được giữ để truy vết bản đã xác nhận; không tự đổi tên chỉ vì trạng thái lựa chọn đã được xác nhận.

Bằng chứng W7 tại #142/PR #143 ghi nhận kiểm checksum/decode đủ 5 preview và đối chiếu độc lập 5/5 của Đoàn Thị Minh Khuê (@doanminhkhue25). Đây là bằng chứng W7, không phải lượt tải hoặc kiểm chứng mới của W8.

Generator chạy offline chỉ xuất metadata/provenance/attribution/checksum; không xác nhận preview đã được tải hoặc quyền phân phối ảnh.

Hướng dẫn: [dataset-sample-142.md](guides/dataset-sample-142.md).

### home-interior-1000-v1

#### Thành phần và trạng thái

- Công việc: #199, PR #213.
- Số lượng: 1.000 asset, gồm 354 baseline giữ nguyên và 646 bổ sung.
- Trạng thái: đã kiểm chứng kỹ thuật, đóng gói và được ba bên xác nhận tiếp nhận theo phạm vi riêng; review/merge và nghiệm thu tổng thể theo dõi riêng.
- Phạm vi sử dụng: nội bộ học tập/nghiên cứu, phi thương mại.
- Selection recipe: `archive-cc-internal-research-representatives-v1`.
- Source revision Objaverse: `556637099bf4fa79ea7b239d0d9c328b8a2e9ac8`.
- Source commit chuẩn bị inventory: `6550813eeebf4dbf3f3bd18a673a45c3170512d1`.
- Artifact: `assets.json`, `candidate-ids.txt` và `snapshot-manifest.json` trong gói bàn giao.
- Reviewer của lượt rà dữ liệu và thống kê coverage: AI assistant; không ghi nhận human review.

SHA-256 của `assets.json`:

`7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73`

SHA-256 của `candidate-ids.txt`:

`8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64`

Manifest được ghi UTF-8 không BOM, LF, indent=2, có newline cuối file và sắp theo asset_id.

#### Kiểm chứng và lựa chọn

Đã kiểm 1.000 record hợp lệ theo SourceAdapter, 1.000 asset IDs và 1.000 cặp source/source_id duy nhất. Đủ 1.000 preview local đạt kiểm SHA-256, giới hạn ảnh, verify và decode.

Hai lần build tạo assets.json, candidate-ids.txt và snapshot-manifest.json giống nhau từng byte. Thay đổi thứ tự input không làm thay đổi output.

Danh sách được chọn từ pool provisional 1.006 record. School_Bench vẫn trả HTTP 404 khi kiểm tra lại và được bỏ khỏi phiên bản này. Bốn nhóm preview gần giống giữ một asset_id đại diện mỗi nhóm, bỏ năm ID còn lại. Đủ sáu trường hợp có lý do và mapping đại diện trong exclusions.csv; không loại vĩnh viễn hoặc kết luận các mesh đồng nhất.

Frozen manifest 200/354 và manifest provisional 1.006 giữ nguyên hash.

#### License và attribution

| Token license nguồn | Số asset |
|---|---:|
| by | 850 |
| by-nc | 114 |
| by-sa | 22 |
| by-nc-sa | 12 |
| cc0 | 2 |
| Tổng | 1.000 |

20 cảnh báo license được xử lý cho phạm vi nội bộ đã xác nhận bằng bằng chứng archive đúng revision, annotation từng object và preview đã lưu. Token license nguồn và cảnh báo API lịch sử được giữ nguyên.

Căn cứ phiên bản license được ghi tại [dataset card Objaverse đúng revision nguồn](https://huggingface.co/datasets/allenai/objaverse/blob/556637099bf4fa79ea7b239d0d9c328b8a2e9ac8/README.md). Attribution, license URL, điều kiện sử dụng và giới hạn được ghi trong attribution.csv, SOURCE_NOTICE.md và evidence/license-resolution-002/ của gói.

Không suy rộng kết quả sang material phiên bản mới hoặc xác nhận quyền phân phối rộng.

#### Coverage metadata

Đã thống kê offline trên đúng assets.json có SHA-256 nêu trên, không sửa metadata hoặc tự gán category.

Quy tắc đếm:

- missing: không có key.
- null: có key nhưng giá trị là null.
- empty: chuỗi rỗng/chỉ whitespace hoặc list/dict rỗng.
- present: các giá trị còn lại; số 0 và false vẫn được tính có giá trị.
- List không rỗng được tính present; không suy ra mọi phần tử đều hữu ích.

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

Mỗi hàng có tổng present/missing/null/empty bằng 1.000.

Coverage phản ánh có giá trị trong metadata nguồn, không xác nhận nội dung chính xác. face_count có giá trị không chứng minh đã kiểm hình học. formats có giá trị không chứng minh các file model tương ứng đã được tải.

checksum trong metadata đều null; checksum preview được lưu và kiểm qua mapping riêng, không điền vào trường checksum model.

#### Phân bố category nguồn

Đếm đúng chuỗi nguồn; không trim, dịch, gộp hoặc thay bằng nhãn curation. Chuỗi được biểu diễn bằng JSON để nhìn rõ whitespace nếu có.

- Số giá trị category nguồn khác nhau, không rỗng: 10.
- Có giá trị category: 828 record.
- Không có giá trị category: 172 record, đều là null.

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

Tổng số record có category và không có category bằng 1.000. Các nhãn nguồn ngoài furniture-home được giữ nguyên để truy vết, không tự đổi thành nhãn nội thất.

Category nguồn có thể rộng, thiếu hoặc không phản ánh chính xác đối tượng nhìn thấy trong preview; không coi đây là ground truth. Phân bố này không chứng minh dữ liệu cân bằng hoặc các lớp độc lập. Không dùng category nguồn thay reviewed_category_vi.

Chi tiết: [báo cáo coverage](reports/issue199/metadata-coverage.md) và [JSON bằng chứng](evidence/issue199-metadata-coverage.json).

#### Gói và xác nhận tiếp nhận

- Tên gói: `issue199-home-interior-1000-v1.zip`.
- SHA-256 ZIP: `909ca80fadfb6082ec09515f26fc267ee0cbc263fc72d940e77ff32b075d02ad`.
- [ZIP snapshot](https://github.com/user-attachments/files/36454232/issue199-home-interior-1000-v1.zip).
- [ZIP_SHA256SUMS.txt](https://github.com/user-attachments/files/36454256/ZIP_SHA256SUMS.txt).
- [Comment bàn giao](https://github.com/Q-Anh2610/SE2026-T03/issues/199#issuecomment-7778763788).

Lê Thị Linh Chi (@LLC536) đã kiểm gói, schema, mapping và preview; xác nhận tiếp nhận đầu vào kỹ thuật cho index riêng C5. [Xác nhận](https://github.com/Q-Anh2610/SE2026-T03/issues/199#issuecomment-7779230283).

Vũ Nguyễn Quỳnh Anh (@Q-Anh2610) đã kiểm gói, schema, định danh và preview; xác nhận tiếp nhận đầu vào PostgreSQL tại #201. [Xác nhận](https://github.com/Q-Anh2610/SE2026-T03/issues/199#issuecomment-7794188383).

Đoàn Thị Minh Khuê (@doanminhkhue25) đã kiểm gói, snapshot version, hashes và tập IDs; xác nhận tiếp nhận cho kế hoạch đánh giá #205. [Xác nhận](https://github.com/Q-Anh2610/SE2026-T03/issues/199#issuecomment-7798928842).

Các xác nhận tiếp nhận giới hạn theo phạm vi kiểm đã ghi; không thay formal approval của PR, duyệt ngữ nghĩa thủ công toàn bộ asset hoặc thẩm định quyền sử dụng pháp lý.

Hai bên API/DB và retrieval đã so đầu ra lưu trong build-run1/build-run2, chưa chạy lại exporter. Công cụ tái xuất/rules còn tham chiếu đầu vào local lịch sử; chưa ghi nhận quy trình tái xuất độc lập hoàn chỉnh từ ZIP.

Snapshot mới chưa tự có benchmark labels. Việc bàn giao không xác nhận hoàn thành nạp PostgreSQL, build/activate index, đối chiếu DB–payload hoặc benchmark.

Tài liệu:

- [Contract](contracts/interior-snapshot-1000-199.md).
- [Báo cáo bàn giao](reports/issue199/snapshot-1000-handoff.md).
- [Guide nhận và kiểm chứng gói](guides/interior-snapshot-1000-199.md).

### Quy tắc sử dụng

Các snapshot không tự thay thế nhau trong cùng một phép đánh giá. Không dùng index 354 hoặc index 1.000 để báo kết quả benchmark có candidate universe 200.

Không ghi đè snapshot đã bàn giao. Nếu thay đổi thành phần hoặc nội dung dữ liệu, cần version mới, changelog và đối chiếu lại các bên sử dụng.

Hash bytes phụ thuộc nội dung và định dạng file. Không tự coi các file khớp nội dung JSON nhưng khác serialization là có cùng SHA-256.

## 4. Metadata và giá trị thiếu

Manifest gồm 18 trường:

| Nhóm | Trường |
|---|---|
| Định danh và provenance | `asset_id`, `source`, `source_id`, `source_url`, `author`, `license` |
| Nội dung | `name`, `description`, `tags`, `category` |
| Tài nguyên và thuộc tính | `thumbnail_path`, `model_path`, `formats`, `face_count`, `checksum` |
| Trạng thái và version | `ingestion_status`, `model_version`, `index_version` |

Giá trị thiếu được giữ theo schema hiện có. Không tự tạo mô tả, license, category hoặc thuộc tính hình học để lấp dữ liệu thiếu.

Category nguồn được phân biệt với nhãn curation. Không tự dùng reviewed_category_vi thay cho category của filters.

Các trường trạng thái trong source manifest không tự chứng minh trạng thái hiện tại của PostgreSQL hoặc Qdrant.

### Coverage metadata của bộ 200

| Trường | Số asset có nội dung |
|---|---:|
| name | 200/200 |
| description | 120/200 |
| tags | 135/200 |
| category | 130/200 |

Coverage trên được tính từ manifest nguồn của bộ 200, không phải kết quả đánh giá chất lượng passage hoặc retrieval. Không dùng bảng này thay cho thống kê bộ 1.000 tại mục 3.

## 5. Kiểm tra chất lượng và giới hạn

### Bằng chứng lịch sử bộ 354

Bằng chứng W4 tại #92/PR #94 ghi nhận:

- Asset IDs và cặp source/source_id duy nhất.
- Có 354 preview decode được và 354 checksum ảnh duy nhất.
- Có 67 nhãn reviewed_category_vi, không thiếu nhãn.
- Có 30 nhãn chỉ chứa 1–2 asset.
- Nhãn có độ chi tiết khác nhau; chưa coi là 67 lớp độc lập.
- Dữ liệu chưa cân bằng danh mục.

Rà preview bằng AI ghi nhận 12 cặp được xem phóng lớn: 11 keep_both, 1 uncertain; chưa đề xuất loại asset trong lượt đó.

Rà bằng AI không phải xác nhận human review. Không trùng checksum ảnh không chứng minh các mesh độc lập.

Chi tiết:

- [Visual review](reports/issue92/visual-review.md).
- [Category coverage](reports/issue92/category-coverage.md).
- [Báo cáo audit](reports/issue92/audit.md).

### Giới hạn bộ 1.000

- Có 273 description rỗng, 207 tags rỗng và 172 category null.
- Category nguồn có phân bố không đều và không phải nhãn ngữ nghĩa đã được chuẩn hóa.
- Quyết định chọn/bỏ và các trường hợp gần giống được ghi riêng; không tuyên bố dedup hình học.
- Kiểm checksum/decode không tự xác nhận chất lượng mô hình 3D hoặc tính chính xác toàn bộ metadata.
- Kết quả review bằng AI và kiểm chứng kỹ thuật của thành viên được phân biệt.
- Coverage, counts và thống kê license không chứng minh chất lượng retrieval hoặc benchmark.

## 6. Dữ liệu đánh giá

### Benchmark ảnh

- Version: `home-interior-image-v1`.
- Candidate snapshot: `home-interior-clear-200-v3`, 200 asset.
- Query: 20 similarity, 0 same_id.
- Split: 8 validation, 12 test, chia theo query group.
- Qrels: 4.000 cặp query–asset.

Cấu hình, hashes và trạng thái khóa: `data/benchmark/image_benchmark_v1.yaml`.

Không suy ra khả năng tìm đúng cùng asset ID từ bộ chỉ có similarity. Preflight index, nhãn và split không tự thay thế kết quả benchmark.

### Benchmark text

Benchmark text có cấu hình riêng: `data/benchmark/manifest.yaml`.

Trong phạm vi thử nghiệm W5 tại #91, tập dùng để lựa chọn cấu hình là 28 validation query tiếng Anh trên candidate 200. Không dùng 42 test query để chọn passage, model hoặc tham số fusion.

Artifact query canonical W5 đã được đính chính và khóa qua [PR #109](https://github.com/Q-Anh2610/SE2026-T03/pull/109), với raw SHA-256 `e202a0dc62406826ec29a2946d489c359a222133e6c530a9954832760d965470`.

Giới hạn provenance của baseline lịch sử vẫn được giữ riêng; phần việc #101 không sửa queries/qrels hoặc chạy lại benchmark.

### Đánh giá snapshot 1.000

Đoàn Thị Minh Khuê (@doanminhkhue25) đã tiếp nhận version và candidate IDs cho kế hoạch #205. Lượt đo quality, latency và E2E sẽ bắt đầu sau khi DB, Qdrant/index và biên bản đối chiếu manifest–DB–index được bàn giao trên cùng snapshot.

Không dùng score candidate200 để mô tả chất lượng bộ 1.000.

### Nguyên tắc

- Không sửa queries/qrels/test đã khóa để phù hợp kết quả mô hình.
- Không dùng nhãn hoặc test queries để tạo metadata passage.
- Không coi category hoặc thứ hạng model là relevance ground truth.
- Ghi rõ snapshot, filters, versions và giới hạn của từng phép đánh giá.

## 7. Corpus metadata E5 — công việc W5

### Nguồn và recipe đã được xác nhận

Corpus sử dụng frozen manifest `data/manifests/objaverse_200.json` của snapshot `home-interior-clear-200-v3`.

Source manifest SHA-256:

`9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd`

Lê Thị Linh Chi (@LLC536) đã review, chạy tái lập tại commit `a85c8fa` của PR #102, xác nhận recipe và tiếp nhận corpus.

[Bằng chứng xác nhận tại #91](https://github.com/Q-Anh2610/SE2026-T03/issues/91#issuecomment-6848528349).

Recipe version giữ nguyên: `e5-metadata-passage-v1-draft`. Tên version chứa draft được giữ để truy vết đúng bản đã tiếp nhận.

### Quy tắc tạo passage

- Thứ tự trường: name → description → tags → category.
- Chuỗi được bỏ khoảng trắng đầu/cuối và gom mỗi dãy whitespace thành một dấu cách; giữ nguyên hoa/thường và ngôn ngữ nguồn.
- Tags được chuẩn hóa, bỏ rỗng, dedup chính xác sau chuẩn hóa, giữ thứ tự xuất hiện đầu tiên và nối bằng `, `.
- Bỏ qua trường thiếu/null/rỗng; từ chối sai kiểu dữ liệu hoặc passage hoàn toàn rỗng.
- Các phần có nội dung được nối bằng LF, không có newline cuối passage.
- Corpus chưa chứa prefix; encoder thêm `passage: ` đúng một lần.
- Không đưa asset ID, license, formats, nhãn curation, qrels hoặc caption sinh thêm vào semantic passage.
- Asset ID được lưu riêng để mapping và truy provenance.

Không âm thầm loại asset có metadata lỗi hoặc passage rỗng. Hash manifest nguồn không phải hash corpus.

### Corpus được tiếp nhận

- Recipe: `e5-metadata-passage-v1-draft`.
- Commit triển khai được bên nhận kiểm chứng: `a85c8fa`.
- Có 200 record, 200 asset IDs duy nhất và 200 passage không rỗng.
- JSONL dùng UTF-8 không BOM, sắp theo asset ID tăng dần, có LF cuối file.
- Hai lần export trên cùng revision và môi trường tạo corpus và manifest khớp bytes.
- Script: `scripts/build_metadata_corpus.py`.
- Output kiểm chứng nằm trong work/, không đưa vào Git.

Corpus SHA-256:

`66efd87e34447c23b4171e13ac77d78a9c193519141d0dd6a31985c01e65b4f5`

Trạng thái exporter là `recipe_confirmed`. Việc cập nhật trạng thái không thay recipe version, serialization hoặc nội dung corpus.

Manifest có thể khác bytes do trạng thái và source commit thay đổi; corpus JSONL phải giữ nguyên SHA-256 nêu trên.

### Kiểm thử và bằng chứng lịch sử

Trước lần cập nhật trạng thái:

- 16 corpus test cases đạt trên môi trường local.
- Toàn bộ ingestion unit tests: 164 passed trong 1,20 giây, exit code 0; đã bao gồm 16 corpus tests.
- Bao phủ thứ tự trường, whitespace, tags/dedup, null/rỗng, sai kiểu dữ liệu, ID trùng/không hợp lệ, sai số lượng, source hash sai và checkout metadata bị thay đổi.
- Kiểm IDs, UTF-8 không BOM, LF, corpus hash và tính độc lập với thứ tự input.
- Pytest dùng thư mục tạm riêng trong work/ vì thư mục mặc định của Windows bị lỗi quyền truy cập.
- Bên nhận đã chạy lại 16 corpus tests và xác nhận hash tại #91.

Sau cập nhật trạng thái:

- Toàn bộ ingestion unit tests: 164 passed trong 1,45 giây; đã bao gồm 16 corpus tests.
- Hai lần export đều có 200 IDs duy nhất, 200 passage không rỗng và status recipe_confirmed.
- Corpus và manifest hai lần export khớp bytes qua cmp.
- Recipe version và corpus SHA-256 giữ nguyên; hash được kiểm độc lập bằng sha256sum.
- Kết quả local được ghi trước commit cập nhật; không thay CI của commit mới.

Kết quả local, kiểm chứng của bên nhận và CI được ghi nhận riêng.

### Phạm vi xác nhận

Xác nhận tại #91 chỉ áp dụng cho recipe/corpus, không tự chứng minh DB–payload đã khớp, index đã build hoặc benchmark đã chạy.

Phần đối chiếu metadata/payload của #101 đã hoàn tất và được tiếp nhận sau khi PR #102 merge; xem mục 8.

Nếu recipe hoặc nội dung thay đổi, cần version hóa, cập nhật hashes/tests và xác nhận lại bên nhận. Việc bàn giao snapshot 1.000 không tự mở rộng corpus E5 lịch sử từ 200 lên 1.000.

Hướng dẫn: [metadata-corpus-101.md](guides/metadata-corpus-101.md).

## 8. PostgreSQL và payload index — công việc W5

Đã chạy audit chỉ đọc ngày 15/11/2026 theo giờ Asia/Bangkok; report ghi UTC `2026-11-14T17:38:45.360709+00:00`.

Phạm vi: candidate 200, PostgreSQL test dựng từ frozen manifest và bản sao storage CLIP/E5 được bàn giao.

- PostgreSQL: test_issue101, schema UUID cô lập, PostgreSQL 18.6, migration 0002; transaction REPEATABLE READ, READ ONLY.
- PostgreSQL, CLIP và E5 đều đủ 200 IDs duy nhất; không có IDs thiếu, ngoài phạm vi hoặc trùng.
- Metadata gốc khớp nguồn và khớp giữa DB với hai payload; không có metadata/compatibility mismatch.
- Mỗi index được kiểm theo model/index version và manifest riêng; không yêu cầu CLIP và E5 cùng version.
- Corpus manifest lịch sử được index pin giữ nguyên, kể cả status draft_recipe_pending_confirmation.
- Hash SQLite của hai bản sao index giữ nguyên trước/sau audit; không seed, upsert, migration hoặc rebuild trong bước audit.

Kết quả chứng minh tính nhất quán tích hợp trên DB test dựng từ manifest và các index được bàn giao, chưa chứng minh DB nghiệp vụ hiện hành đã đồng bộ.

Không có sai lệch nên không phát sinh sửa dữ liệu hoặc cơ chế đồng bộ. Các tiêu chí retry/idempotency của thao tác cập nhật được ghi N/A; không coi chức năng đó đã được triển khai hoặc kiểm thử.

Bằng chứng:

- [Audit JSON](evidence/issue101-metadata-payload-audit-20261115.json).
- [Báo cáo audit](reports/issue101/metadata-payload-audit-20261115.md).

Chuẩn bị DB có ghi dữ liệu được tách khỏi audit chỉ đọc. Schema tạm đã được người chạy báo dọn bằng helper sau khi lưu báo cáo; không xóa database hoặc dữ liệu nghiệp vụ.

PR #102 đã merge vào develop tại commit `f9ed11e`; CI trên head `bc1db7b` đạt và có review APPROVED của Lê Thị Linh Chi (@LLC536).

Xác nhận tiếp nhận sau merge:

- [Lê Thị Linh Chi (@LLC536), phần embedding/retrieval](https://github.com/Q-Anh2610/SE2026-T03/issues/101#issuecomment-6882784095).
- [Vũ Nguyễn Quỳnh Anh (@Q-Anh2610), phần backend/PostgreSQL](https://github.com/Q-Anh2610/SE2026-T03/issues/101#issuecomment-6887242743).

Hai bên tiếp nhận qua đọc và đối chiếu bằng chứng, không ghi nhận đã chạy lại live audit trên máy riêng.

[Issue #101 đã chốt nghiệm thu](https://github.com/Q-Anh2610/SE2026-T03/issues/101#issuecomment-6889563239). Phạm vi và giới hạn lịch sử vẫn giữ nguyên; kết quả không áp dụng thay cho audit snapshot 1.000.

## 9. Nhận dữ liệu và tái lập

Preview bulk và ZIP được nhận qua kênh bàn giao, không lưu toàn bộ trong Git.

### Gói snapshot 1.000

Tải ZIP và ZIP_SHA256SUMS.txt theo liên kết tại mục 3. Lưu hai file cùng thư mục, chạy trong Git Bash:

```bash
sha256sum -c ZIP_SHA256SUMS.txt
```

Sau khi giải nén vào thư mục mới, chạy từ thư mục home-interior-1000-v1:

```bash
sha256sum --quiet -c CHECKSUMS.sha256 \
  && echo "PASS: checksum toan goi"

sha256sum assets.json candidate-ids.txt
```

Đối chiếu hashes với mục 3. Bảng checksum cấp gói gồm 1.041 mục.

Bên nhận dùng package-preview-map.csv; preview_path tính từ gốc gói đã giải nén. preview-map.csv giữ đường dẫn local lịch sử để truy vết.

Kiểm checksum và đọc preview từ gói chạy offline. Tải gói hoặc truy cập nguồn cần mạng. Kiểm toàn vẹn gói không đồng nghĩa đã chạy lại exporter hoặc triển khai DB/index.

Chi tiết: [guide nhận gói](guides/interior-snapshot-1000-199.md).

### Kiểm hash manifest 200/354

Từ repository root:

```bash
sha256sum data/manifests/objaverse_200.json
sha256sum data/manifests/home-interior-354-v1/assets_354.json
```

Đối chiếu với mục 3. Nếu không khớp, kiểm đúng revision và quy ước checkout/newline; không sửa hash tham chiếu để cho qua.

### Tái lập thống kê bộ 354

Từ repository root:

```bash
python docs/reports/issue92/build_coverage.py \
  --repo . \
  --output work/issue92-reproduced
```

Đối chiếu với các báo cáo trong docs/reports/issue92/.

Lệnh trên kiểm và thống kê metadata; không tự kiểm preview local, trạng thái PostgreSQL hoặc payload Qdrant.

Coverage bộ 1.000 được ghi riêng tại [báo cáo #199](reports/issue199/metadata-coverage.md) và [JSON bằng chứng](evidence/issue199-metadata-coverage.json).

## 10. Lưu trữ và thay đổi

Không commit secret, bulk preview, ZIP dữ liệu, model weights, embedding dumps hoặc Qdrant storage.

Mỗi thay đổi dữ liệu cần ghi phạm vi, lý do, version và ảnh hưởng đến corpus/index/benchmark. Không chỉnh dữ liệu đã khóa theo kết quả test.

Cập nhật tài liệu hoặc bổ sung thống kê trên metadata giữ nguyên không tự làm thay đổi snapshot. Nếu thay artifact đã bàn giao, cần ghi thay đổi, tính lại hashes và thông báo bên nhận.

Phối hợp:

- Trịnh Thị Thu Huyền (@TrinhHuyen05): chuẩn bị dữ liệu và bằng chứng.
- Vũ Nguyễn Quỳnh Anh (@Q-Anh2610): schema/định danh và đầu vào PostgreSQL.
- Lê Thị Linh Chi (@LLC536): metadata/preview và đầu vào index.
- Đoàn Thị Minh Khuê (@doanminhkhue25): candidate snapshot và kế hoạch đánh giá.

Tiếp nhận snapshot không tự xác nhận các nhiệm vụ DB/index/đối chiếu/đánh giá tiếp theo đã hoàn thành.