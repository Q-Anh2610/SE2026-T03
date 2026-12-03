# Demo retrieval W8: text, image và giới hạn - #161

Owner Chi, phối hợp Quỳnh Anh/Khuê/Duy. **Đã thực hiện HTTP demo ngày 01/12/2026**
trên `281f50b56f556a1feb0e5340793878740644e493`, nhánh `test/161-search-demo`,
working tree sạch theo output người dùng. [Evidence](../evidence/issue161-demo-20261201.json)
ghi 3/3 ca đạt và audit; đây là demo backend HTTP, browser UI kế thừa #164 riêng.

## Source, môi trường và kết quả

Gate “chỉ chạy sau khi runtime vào develop” đã đạt: [#159](https://github.com/Q-Anh2610/SE2026-T03/pull/159)
merge `0a61806`, [#164](https://github.com/Q-Anh2610/SE2026-T03/pull/164) merge `281f50b`.
[#147](https://github.com/Q-Anh2610/SE2026-T03/issues/147) và
[#149](https://github.com/Q-Anh2610/SE2026-T03/issues/149) hiện đã đóng.
Không gán lượt cũ của Khuê/Duy trên `2cd0e5a` thành lượt mới trên merge commit.

Windows/Python 3.13.7, CLIP CPU offline đúng revision đã khóa, Torch intraop=2,
interop=1. PostgreSQL 17 container mới dùng tmpfs/localhost; local Qdrant gồm hai
bản sao độc lập 200 points. Startup 12.509 s gồm warmup; hai adapter service ready,
mock=false. Settings ghi rõ feedback=database nhưng lượt này không gọi feedback.

| Ca thực hiện | Request/event ID | Kết quả và giải thích |
|---|---|---|
| Text: `a blue chair with wooden legs for a reading corner` | request `edb5036f-115b-4769-85c9-c7e218afd2c7`; event `e3fe97e2-7102-4b07-adcd-cc9cc63aa51f` | HTTP 200, 6/200 results, clip_text_to_preview, cosine; prompt tự viết trước demo, không lấy held-out hay yêu cầu top ID cố định |
| Image: preview của objaverse_0060af6f4da24224a4770eea54685ecf | request `0b4d5b0a-a858-4c13-b71e-21216f94b2f4`; event `92be7a3b-3847-438a-941c-5abf678a73af` | HTTP 200, 6/200 results, clip_image_to_preview; license by, author 3thAN03; ảnh đã indexed, chỉ là self-match diagnostic |
| Empty: cùng prompt, category `__issue161_no_such_category__` | request `36c02220-1eef-483f-b75f-50230d176ed8`; event `2d72b048-cfa9-4920-8bc3-03743379d46e` | HTTP 200, results=[], total=0; category vắng trong source, không phải model nhận biết query ngoài miền |

SHA-256 ảnh query:
`703ab241bbc1800eb70ee9a08898954be0090655383e3a9263b3da840ca37358`.
Versions text/image lần lượt `clip-text-exact-all-filtered-v1-k200` và
`image-exact-all-filtered-rgb-v1-k200`; cùng model/index/snapshot trong evidence.
Ba event đều được audit qua kết nối PostgreSQL mới READ ONLY, khớp query/filter,
versions và result IDs. Ba request ID nối log request.completed có API/retrieval
phases. Không cộng spans lồng nhau thành latency hoặc suy SLA từ ba quan sát.

## Kịch bản giải thích khoảng 5 phút

1. Giới thiệu SHA, snapshot200 và versions. Runtime này là CLIP baseline; W6
   evaluation CLIP+E5/RRF k20 được giải thích riêng từ ADR/report đã khóa.
2. Trình bày prompt và response text thật: query -> CLIP 512D L2 -> cosine Qdrant,
   filter metadata trước ranking -> dedup -> top200 -> phân trang. Score là cosine.
3. Trình bày ảnh query/hash/license và response image. Giải thích RGB/crop và
   preview similarity; đây là ảnh trong index, không chứng minh ảnh chưa thấy hoặc hiểu mesh.
4. Trình bày empty do category sentinel. Chỉ rõ không có score threshold/OOD
   detection; query ngoài miền vẫn có thể trả các asset xếp hạng.
5. Nối request ID -> phase log -> committed event; mở binding/manifest và hashes.
   Nêu giới hạn tiếng Việt, dataset nội thất nhỏ, preview/metadata và phạm vi UI riêng.

Không chọn/tune theo 42 text/12 image held-out, không đổi k/weights/model hoặc
tolerance theo kết quả demo. Không mô tả ba ca API là desktop/mobile browser demo.
[#164](https://github.com/Q-Anh2610/SE2026-T03/pull/164) cung cấp UI Phù hợp/Không phù hợp,
Khuê full 20/20 và Duy độc lập 4/4 ca âm; giữ source/harness và audit của từng lượt.

## Tái lập bằng helper hiện có

[Runner](../../scripts/verify_issue161_demo.py) là bản byte-identical của file
đã được người dùng chạy ngoài checkout; hash nằm trong evidence. Nó gọi
`verify_text_search_api.verify` và `verify_image_search_api.check_image_http`, không
gọi helper main có Git. Runner chặn subprocess Git và mặc định chỉ preflight;
model chạy khi người dùng thêm `--run-model`. Không có dependency mới.

Gói local dùng cho lượt thực tế nằm ngoài repo và gồm:

- `connection.json`: host=127.0.0.1, port của DB test riêng, database bắt đầu test_,
  user và env_file trỏ file credentials riêng. Không commit connection/env hoặc in URL mật khẩu.
- [binding.json](../evidence/issue161-demo-20261201/binding.json): source/status do
  người dùng cung cấp, module hashes, provenance reference và 207 protected hashes.
- `package/inputs/source.json`, `ready.json`, `previews/`: bản sao byte-identical
  của input #89, nguồn SHA 9dcc0afd…, ready SHA 050ebe41…, 200 preview đã kiểm checksum.
- `package/inputs/text-ready.json`: mỗi ready row thêm `checksum` bằng
  `preview_sha256`, giữ metadata/path/preview_sha256. Serialize JSON ensure_ascii=False,
  indent=2, allow_nan=False và newline LF cuối file. SHA nằm trong binding.
- `package/text-index-manifest.json`: [manifest text demo mới](../evidence/issue161-demo-20261201/text-index-manifest.json).
  `package/image-index-manifest.json` là [manifest #89](../evidence/issue89-clip-image-index-manifest.json)
  nguyên bytes. Manifest ảnh giữ policy smoke k10; request HTTP thực sự dùng k200.
- `package/text-qdrant` và `package/image-qdrant`: hai bản sao của cùng reference
  không có writer, không mang lock đang dùng. Không mở storage reference bằng client.

Không dùng index #60/#76 snapshot354 hoặc giả định runtime path của Khuê có trên
máy Chi. Không chạy prepare_w7_e2e/rebuild/reindex, đổi .env repo hay dọn stack.
Binding demo mới chỉ áp dụng source và package đã ghi, còn chờ review của PR
bàn giao này; không dùng làm binding benchmark hoặc thay reference frozen W6.
Source mới cần record source/status và hashes mới, không tái dùng provenance cũ.

Người dùng tự kiểm Git và đặt `W8_DEMO_RUN` là đường dẫn gói local đã chuẩn bị;
script yêu cầu DB/index/cache sẵn sàng. Các lệnh dưới là hướng dẫn replay, không
phải lượt mới đã chạy trên commit công bố runner:

```bash
backend/.venv/Scripts/python.exe -B -X utf8 scripts/verify_issue161_demo.py --repo . --run "${W8_DEMO_RUN:?Đặt đường dẫn gói demo test riêng}"
backend/.venv/Scripts/python.exe -B -X utf8 scripts/verify_issue161_demo.py --repo . --run "${W8_DEMO_RUN:?Đặt đường dẫn gói demo test riêng}" --run-model
```

Runner mở server HTTP localhost cổng tự chọn và schema UUID riêng, migrate 0004,
seed metadata200 vào **schema test** rồi chạy regression và ba ca demo. Ba ca demo
timeout15 s/retries0; helper regression dùng timeout riêng 60/90 s, không gán thành
timeout UI. Invalid input 400, missing collection 503 và event failure 500 là ca
kiểm chủ đích; helper phục hồi và kiểm response200 tiếp theo. Cuối lượt đóng server,
client và xóa đúng schema UUID của helper; không dừng/xóa container hoặc volume.

Mỗi lần model tạo thư mục `http-<UTC>-<UUID>` mới trong gói local; giữ response từng
ca ngay cả khi HTTP bất ngờ, readiness, selected request log, audit và report cuối.
Nếu thất bại, giữ report/repro; không retry âm thầm hoặc sửa hashes để ép đạt.
Chưa chạy browser UI, separate-restart cold-first, full E2E hoặc benchmark trong runner.

## Công bố và checklist

Raw reports/JUnit/ảnh/cache/weights/index/credentials nằm ngoài repo; evidence
gọn ghi SHA/size của raw artifacts, manifest/binding mới được công bố để review.
Sau khi liên kết commit/PR, hai tiêu chí smoke/demo #161 có bằng chứng để tích;
phần binding mới review chờ reviewer. CI, approval và merge của PR mới cập nhật
riêng. Không đóng #161 hoặc ghi cả M7/release xong chỉ từ local pass.
