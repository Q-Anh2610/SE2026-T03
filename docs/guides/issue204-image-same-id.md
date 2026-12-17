# Tái lập benchmark ảnh same-ID — Issue #204

Phép đo K2 dùng 200 asset `home-interior-clear-200-v3` của baseline sau PR
#200. Mỗi query là PNG render từ GLB đúng UID của một asset. Ground truth là
`target_asset_id` đã khóa với relevance 2. ID khác có relevance 0 theo quy
tắc same-ID, kể cả khi hình dạng tương tự. [Issue #204](https://github.com/Q-Anh2610/SE2026-T03/issues/204),
[quy tắc gán nhãn](../evaluation/benchmark-labeling.md).

## Khóa dữ liệu và chống rò rỉ

- Từ manifest 200 asset, lọc `source=objaverse`, metadata `license=by`, có
  tác giả, định dạng GLB, `1–150000` faces. Trong 129 asset thỏa điều kiện,
  xét 30 đầu khi sắp theo `SHA256("204:" + asset_id)`. Lấy đúng GLB ánh xạ từ
  UID trong catalog của Ai2, tối đa 8 MiB mỗi file và ngân sách 96 MiB cho
  nhóm GLB. Tải thực tế 30 file, tổng 63.512.844 bytes. Mỗi dòng manifest
  giữ link nguồn Sketchfab, tác giả/license, URL Ai2 theo revision và SHA-256
  của GLB. [Catalog Objaverse đã pin](https://huggingface.co/datasets/allenai/objaverse/blob/898361cfae852fdb13e7cc50f93f3236f88827c6/object-paths.json.gz).
- Render 512×512 từ mesh gốc bằng Chrome headless/SwiftShader và Three.js
  `0.170.0`. Azimuth lấy từ hash `SHA256("204:camera:" + source_id)`, elevation
  23°, nền và ánh sáng cố định. Codex đối chiếu trực quan 30 cặp với preview,
  loại 4 render tối hoặc mất đặc điểm nhận diện. Lấy 15 ảnh hợp lệ đầu theo
  thứ tự đã định. Kiểm SHA-256 của mọi PNG với cả 200 preview đã xác minh;
  loại dHash 64-bit có khoảng cách Hamming ≤3 đến bất kỳ preview hoặc query
  đã nhận. Loại mesh trùng hash và chỉ giữ một view cho mỗi ID. Các ID thiếu
  ảnh hợp lệ vẫn là ứng viên retrieval và không xuất hiện trong mẫu số query.
- Gán split trước chạy bằng thứ tự `SHA256("204:split:" + target_asset_id)`.
  Sáu ID đầu vào validation, chín ID còn lại vào test. Hit@1/5/10 dùng đúng
  target trước hoặc tại K. Báo số hit và mẫu số từng split, lấy test làm kết
  quả chính. Nếu một split có lỗi khi query, giữ số lỗi và lượt đã quan sát,
  để trống metric của split đó cho đến khi có lượt đầy đủ.
- Giữ 200 ứng viên CLIP index #89, cosine exact, filters `{}`, cutoff 200,
  model và processor đúng pin. Gọi `ImageSearchService.search_image` của sản
  phẩm, xác minh mỗi ranking có đúng 200 ID và version. Báo top 10 và rank
  của target trong toàn bộ 200 ứng viên. Công bố riêng khỏi W8 image similarity.
  [Evidence index CLIP #89](../evidence/issue89-clip-image-index-manifest.json).

| Artifact | SHA-256 raw |
| --- | --- |
| [Manifest query/nhãn/split](../../data/benchmark/issue204-image-same-id-v1.json) | `aefe95add4c420db01b729b8fab2a3dd2c0983a8c549a709b2c738b154a27297` |
| [Policy và index pins](../../evaluation/configs/issue204-image-same-id-v1.json) | `151edaaed06bd099bc66546c649b70ccb92de99123f04d0f0ce43ded7809d6ab` |
| `issue204-image-same-id-v1-queries.zip` ngoài Git, 1.292.361 bytes, 16 mục trong `SHA256SUMS` | `3ac044247a515379c14c03805a7fe8b28a12bd22a3a63c31b0230d4982f600ab` |

## Dựng lại đầu vào và chạy

1. Từ [bàn giao #87/#114](issue203-setup-handoff.md#2-nhận-đúng-gói-và-pin),
   chuẩn bị thư mục input có `source.json`, `ready.json`, 200 `previews/` và
   thư mục CLIP reference chứa `index-manifest.json`, `qdrant/`. Chuẩn bị CLIP
   cache đúng revision. Benchmark chỉ mở bản sao tạm, kiểm SHA-256 của storage
   trước/sau và dùng `local_files_only=True`.
2. Nhận ZIP đã khóa, kiểm hash toàn gói và `SHA256SUMS`, rồi dùng thư mục
   `query_images/` trong gói. Bản local nằm dưới `data/runtime/issue204-authoring/`
   ở checkout đã chuẩn bị ảnh. Để kiểm tra lại quy trình render, tải đúng 15
   URL `mesh_url`, đặt tên `<source_id>.glb` và kiểm `mesh_sha256`. Dùng Node
   24.18.1, Three.js 0.170.0, Playwright 1.64.0 và Chrome 158.0.8127.109.
   Lượt render lại đối chiếu được 14/15 PNG. Ảnh UID `26354cd6800744289bc1754cab8dbd4b`
   lệch SHA-256 dù giữ cùng phiên bản công cụ. Tái lập đúng benchmark dùng
   toàn bộ PNG trong ZIP đã kiểm thay vì thay thế ảnh lệch. Giữ nguyên
   attribution trong manifest khi bàn giao ảnh hoặc mesh.

   ```powershell
   rtk proxy npm.cmd install --prefix $renderTools --no-save --no-package-lock --ignore-scripts three@0.170.0
   rtk proxy node scripts/render_issue204_views.cjs data/benchmark/issue204-image-same-id-v1.json $meshDir $queryDir "$renderTools/node_modules/three" $playwrightDir $chromeExe
   ```

   `$queryDir` phải là thư mục chưa tồn tại. `$playwrightDir` trỏ vào package
   `frontend/node_modules/playwright` đã cài theo lockfile. Script kiểm SHA-256
   của GLB và PNG. Nếu render thất bại, giữ `render.json` để đối chiếu.
3. Checkout source SHA của lượt muốn tái lập. Từ repo root, dùng Python venv
   có requirements dự án, với `$indexedInput` và `$indexRoot` đã chuẩn bị ở
   bước 1, `$queryDir` chứa đủ PNG và `$resultFile` mới.

   ```powershell
   $manifestSha = 'aefe95add4c420db01b729b8fab2a3dd2c0983a8c549a709b2c738b154a27297'
   rtk proxy $python -B scripts/run_issue204_image_same_id.py --manifest-sha256 $manifestSha --query-dir $queryDir --indexed-input $indexedInput --index-root $indexRoot --output $resultFile
   ```

   Fixture tests chạy qua `rtk proxy $python -B -m pytest -c evaluation/pytest.ini evaluation/tests/test_image_same_id.py -q -p no:cacheprovider`.
   Chúng kiểm ví dụ Hit@K biết trước, split/nhãn, provenance, preview bị
   dùng lại và mẫu số khi lỗi. Đầu ra thật ghi model/index/config versions,
   source SHA và từng ranking để tính lại các metric.
