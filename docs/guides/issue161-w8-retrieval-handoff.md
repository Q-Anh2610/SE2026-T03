# W8: bàn giao retrieval/model/index - Issue #161

Owner: Lê Thị Linh Chi (@LLC536). Cập nhật ngày 01/12/2026 (UTC+7).
[Issue #161](https://github.com/Q-Anh2610/SE2026-T03/issues/161).
[Inventory 30/11](../evidence/issue161-artifact-inventory.json) giữ nguyên phạm vi
lịch sử; [evidence 01/12](../evidence/issue161-demo-20261201.json) ghi lượt mới.

## Source và mức bằng chứng

| Phạm vi | Source/SHA đã xác nhận | Cách sử dụng |
|---|---|---|
| Tài liệu W8 #162 | Nền `fb9d0b2`, head `e45aad9`, merge `1751e61` | 301 fixture tests và verifier cũ; [#162 đã merge](https://github.com/Q-Anh2610/SE2026-T03/pull/162) |
| Cập nhật input/gate #163 | Head `ce63a6b`, merge `b89e523` | Preflight 200 preview trước model; [#163 đã merge](https://github.com/Q-Anh2610/SE2026-T03/pull/163) |
| Runtime #159 | Head `d1a892f6823fd3e911d33defe6abe56d46ec3d44`, merge `0a61806cc2b2f6d8aacc8ad10f6cd91ac61d40b6` | [Đã merge](https://github.com/Q-Anh2610/SE2026-T03/pull/159); evidence runtime cũ của Khuê/Duy vẫn thuộc `2cd0e5a`, không gán sang SHA mới |
| Coverage UI âm #164 | Head `3cb23c3`, merge `281f50b56f556a1feb0e5340793878740644e493` | [Đã merge](https://github.com/Q-Anh2610/SE2026-T03/pull/164); 4 ca âm và full 20/20 của Khuê giữ provenance harness/runtime riêng |
| Source smoke/demo mới của Chi | `281f50b56f556a1feb0e5340793878740644e493`, nhánh `test/161-search-demo`, dirty=false khi chạy | 390 regression với encoder fixture + DB test thật; CLIP offline HTTP text/image/empty đạt. Source/status lấy từ output Git người dùng, runner đặt ngoài checkout |
| Timing riêng của Chi | `830189ec16559332dd9f2148eb6af7bf97a42e3d` | Đã tích hợp qua #159; không tạo PR timing trùng |
| #160 | `20f16f01007fa90fd93543ca59bd4175505fde16`, còn Open/Draft | Quỳnh Anh xử lý trạng thái PR sau #159; không tích hợp chồng warmup/lifecycle |
| main/release | Ref `e051e59` chỉ là quan sát cũ 30/11 | Không dùng làm source demo mới; release/M7 do nhóm điều phối |

Người dùng tự fetch và tạo nhánh từ origin/develop tại `281f50b`; xác nhận
working tree sạch trước/sau lượt chạy. Runner được thực thi ngoài checkout;
việc công bố runner/tài liệu sau đó không biến phép đo thành lượt chạy trên
commit tương lai. Hash source modules được kiểm trước/sau trong evidence mới.

Gate Chi đã chọn được đáp ứng: runtime #159 đã tích hợp vào develop trước demo.
[#147](https://github.com/Q-Anh2610/SE2026-T03/issues/147) và
[#149](https://github.com/Q-Anh2610/SE2026-T03/issues/149) hiện đã đóng.
[Duy đã xác nhận UI dương trên 2cd0e5a](https://github.com/Q-Anh2610/SE2026-T03/pull/159#issuecomment-7278034570);
[#164](https://github.com/Q-Anh2610/SE2026-T03/pull/164) bổ sung Không phù hợp,
gồm bốn ca text/image × desktop/mobile và audit. Đây là evidence của Khuê/Duy,
không phải Chi chạy browser UI trong lượt HTTP ngày 01/12.

## Retrieval thực sự được gọi

| Luồng | Implementation và nguồn | Cấu hình hiệu lực |
|---|---|---|
| HTTP text khi `APP_TEXT_SEARCH_SOURCE=service` | `CLIPTextSearchAdapter` -> `TextSearchService` -> `search_by_vector`; nguồn `clip_text_to_preview` | `clip-text-exact-all-filtered-v1-k200`, cửa sổ kết quả tối đa 200 |
| HTTP image khi `APP_IMAGE_SEARCH_SOURCE=service` | `CLIPImageSearchAdapter` -> `ImageSearchService` -> `search_by_vector`; nguồn `clip_image_to_preview` | `image-exact-all-filtered-rgb-v1-k200`, tối đa 200 |
| Text evaluation W6 | `ExperimentalFusionService`, CLIP preview + `E5MetadataSearchService` | `w6-clip-e5-rrf-k20-candidate200-v1`; RRF k=20, weights 1/1, source windows/cutoff 200, filters `{}` |
| Image evaluation W6 | `ImageSearchService`, CLIP reference candidate200 | `image-exact-all-filtered-rgb-v1-k200`; không có E5/RRF trong luồng ảnh |
| Cấu hình mặc định/Compose thường | Search và feedback mock phát triển | Không dùng để chứng minh semantic search thật; `/healthz` chỉ là liveness |

Nguồn code: [text bootstrap](../../backend/app/services/text_search_runtime.py),
[image bootstrap](../../backend/app/services/image_search_runtime.py),
[vector retrieval](../../backend/app/search/vector_search.py),
[settings](../../backend/app/core/config.py), [frozen config](../../evaluation/configs/issue114-w6-retrieval.frozen.json).
Sáu module encoder/retrieval/bootstrap của candidate đã được đọc qua GitHub Contents
API tại SHA cố định và lưu hashes riêng trong [inventory](../evidence/issue161-artifact-inventory.json).
Đối chiếu source đó thấy bổ sung timing spans và warmup cố định `warmup`/ảnh RGB
224x224 ở bootstrap; các pin/normalization/ranking nêu ở đây giữ nguyên. Đây là
review source, không phải lượt chạy candidate trên máy Chi.

Baseline exact đếm rồi query **toàn bộ points khớp filters**, kiểm payload,
dedup max score/asset, sắp score giảm dần rồi asset_id tăng dần, sau đó cắt 200.
Không diễn giải 200 là giới hạn Qdrant fetch trước filters. Filters AND áp dụng
trước top K: category/license/format và khoảng face_count; metadata thiếu không
khớp điều kiện tương ứng. Không score threshold, không fallback mock khi service lỗi.
HTTP phân trang trong cửa sổ này (limit 1-50); `score_type=cosine`, không phải
phần trăm chính xác. RRF dùng rank từ 1, khử lặp ở lần đầu rồi đánh rank liên tục,
missing source góp 0, tính tie bằng Fraction rồi asset_id; lỗi dependency phải báo lỗi.

## Pins encoder và preprocessing

| Thuộc tính | CLIP (runtime text/image và evaluation) | E5 (metadata evaluation) |
|---|---|---|
| Model | `openai/clip-vit-base-patch32` | `intfloat/multilingual-e5-small` |
| Model/processor/tokenizer revision | `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268` | `614241f622f53c4eeff9890bdc4f31cfecc418b3` (model/tokenizer) |
| Dimension / similarity | 512 / Cosine, L2 | 384 / Cosine, L2 |
| Preprocessing version | `clip-slow-processor-rgb-l2-v1` | `e5-fast-right-truncate512-mask-mean-fp32-l2-v1` |
| Text | Trim 1-500 ký tự; truncate 77 tokens theo checkpoint | Trim 1-500 ký tự; `query: ` / `passage: `; fast tokenizer, padding/right truncate 512 |
| Ảnh / pooling | Slow processor `use_fast=false`, RGB; resize shortest edge 224, center crop 224, rescale 1/255 và mean/std đúng processor manifest | Attention-mask mean FP32, L2; corpus chưa chứa prefix |
| Decode ảnh query | JPEG/PNG <=5 MiB, mỗi chiều <=4096; frame đầu, stored pixels, không tự xoay EXIF | N/A |
| Input dữ liệu | `home-interior-clear-200-v3`, 200 assets; source SHA `9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd` | Cùng 200 IDs; recipe `e5-metadata-passage-v1-draft`; corpus SHA `66efd87e34447c23b4171e13ac77d78a9c193519141d0dd6a31985c01e65b4f5` |

E5 ghép name/description/tags/category theo recipe và giữ provenance; không thay
corpus bằng caption mới. [CLIP encoder](../../backend/app/embedding/clip_encoder.py),
[E5 encoder](../../backend/app/embedding/e5_encoder.py),
[E5 corpus manifest](../../evaluation/configs/issue114/e5-corpus-manifest.json)
và frozen config chứa processor mean/std, serialization và đầy đủ input bindings.

## Index reference, rebuild và runtime evidence

| Vai trò | Version | Collection / named vector | Manifest nguồn |
|---|---|---|---|
| W6 CLIP reference | `issue89-clip-preflight-76d5d2c095b6` | `issue89_image_previews` / `clip_bdd84b49a263010b` | [#89 manifest](../evidence/issue89-clip-image-index-manifest.json) |
| W6 E5 reference | `issue91-e5-metadata-1588f4dc33fbe62609d8` | `issue91_e5_metadata` / `e5_0c0cbdfd79bca607` | [frozen E5 manifest](../../evaluation/configs/issue114/e5-index-manifest.json) |
| W7 CLIP rebuild của Chi | `issue135-20261126T140828Z-c593def6-clip` | `issue89_image_previews` / `clip_da7c4f9a11b611a5` | [rebuild CLIP](../evidence/issue135-rebuild-20261126T140828Z-c593def6/clip/index-manifest.json) |
| W7 E5 rebuild của Chi | `issue91-e5-metadata-1588f4dc33fbe62609d8` | `issue91_e5_metadata` / `e5_0c0cbdfd79bca607` | [rebuild E5](../evidence/issue135-rebuild-20261126T140828Z-c593def6/e5/index-manifest.json), khác timestamp/provenance/hash reference |
| Index runtime Khuê dùng cho #149/#159 | `issue149-20261128T161923Z-e7bdf801` | `issue149_7419c6ca20524df5998c7f2d3e185935` / `clip_4950398e01fd826d` | [text](../evidence/issue149/text-index-manifest.json), [image](../evidence/issue149/image-index-manifest.json); 200 points, cùng CLIP space |
| Index demo W8 trên máy Chi | `issue89-clip-preflight-76d5d2c095b6`, hai bản sao riêng 200 points | `issue89_image_previews` / `clip_bdd84b49a263010b` | [Binding demo](../evidence/issue161-demo-20261201/binding.json), [text manifest mới](../evidence/issue161-demo-20261201/text-index-manifest.json), image manifest #89 giữ nguyên bytes |

Các index trên cùng snapshot200; bộ 354 assets là snapshot khác, không thay lẫn.
Manifest #89 giữ config smoke k10 lịch sử; evaluation/runtime dùng policy k200
riêng, không sửa raw manifest. Version E5 trùng không làm manifest rebuild thành
cùng artifact reference. Corpus manifest SHA là
`d069a0f126812e39785a6395aec5e0c03195abbe596abb5a2e3aecc7a5d6f922`.

SHA-256 raw frozen config:
`1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5`.

Các version policy nguồn trong evaluation W6: CLIP
`clip-text-exact-all-filtered-v1-k200`, E5
`e5-metadata-exact-all-filtered-maskmean512-l2-v1-k200`. Report held-out #128
ghi fusion service `experimental-fusion-v1-4f51ac0f1b059492` và RRF
`rrf-v1-60eb3c31b7172bdc`; đây là provenance của lượt #128, không tự trở thành
`versions.config_version` của response HTTP baseline.

[Inventory W8](../evidence/issue161-artifact-inventory.json) ghi SHA từng file đã
đọc, gồm manifests/pins, raw benchmark report và source modules; đây không phải
binding mới cho benchmark hoặc quyền activate runtime.

W7 giữ [reference-map pending gốc](../evidence/issue135-rebuild-20261126T140828Z-c593def6/reference-map.json)
và [10 checksum gốc](../evidence/issue135-rebuild-20261126T140828Z-c593def6/CHECKSUMS.sha256).
Review mapping đã PASS theo [xác nhận của Khuê](https://github.com/Q-Anh2610/SE2026-T03/pull/144#issuecomment-7222502276),
không sửa `review_status`, `benchmark_binding_reviewed` hay authorization trong JSON
lịch sử. Consumer binding mới phải được version hóa và review trong phạm vi riêng.

## Binding demo 01/12 và kết quả đã chạy

Demo dùng bản sao CLIP reference W6, không dùng index rebuild W7 hoặc collection
#149 của Khuê. Image manifest #89 giữ nguyên k10 lịch sử; HTTP image thực sự gọi
policy k200. Text có manifest mới `clip-text-index-manifest-v1` và policy k200;
`text-ready.json` chỉ thêm alias `checksum=preview_sha256` cho helper text hiện có.
Source, metadata, preview, vector, namespace và version index giữ nguyên. Các hash
input/manifest mới và provenance producer cũ được ghi trong binding, không sửa pins W6.
Binding demo mới **chờ reviewer của phần bàn giao này xác nhận**; không coi review
mapping W7 trước đây là review cho binding mới hoặc quyền benchmark mới.

Fingerprint cả hai bản sao trước/sau:
`4286b4822b58d9b0458ee501dbd2998107b45c82a818511277bdd7868a43e743`;
200 points mỗi bản. 207 file reference/input/frozen giữ nguyên hash. Không build
vector, không truy vấn held-out, không bật E5/RRF. Chi chạy model CPU offline;
text/image/empty đều HTTP 200, 3/3 event khớp qua kết nối mới READ ONLY và 3/3
request ID nối log phases. [Demo guide](issue161-search-demo.md) giải thích phạm vi.

## Đọc tiếp và điều kiện hoàn tất

- [Tổng kết quyết định, kết quả và giới hạn](../evaluation/issue161-retrieval-summary.md).
- [Demo text/image và empty state](issue161-search-demo.md).
- [Kiểm chứng W8, blockers và checklist](../evidence/issue161-w8-status.md).
- [Đóng góp thực tế của Chi](../contributions.md).

Chỉ chốt bản bàn giao cuối sau khi nhóm xác nhận source/runtime/index demo,
kiểm chứng phù hợp và ghi bằng chứng thực tế. PR vào develop, CI, review của người
khác, merge và phát hành do nhóm thực hiện theo quyền riêng.
