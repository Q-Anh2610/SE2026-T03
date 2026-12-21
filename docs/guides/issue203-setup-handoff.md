# Bàn giao setup bản 200 asset — Issue #203

Runbook tra cứu đầu vào và bằng chứng cho [Test Plan #203](../evaluation/issue203-test-plan.md).
Dùng Docker mặc định để kiểm hạ tầng, stack CLIP thật để kiểm UI/API/DB
và benchmark frozen khi cần tái lập #128/#150.
Demo laptop có [overlay riêng](offline-demo-v1.md).

## 1. Chọn checkout và môi trường

1. Chọn SHA trong Test Plan theo lượt muốn đối chiếu. Ví dụ `6838392` cho tag
   `v1.0.0`, `7b5e5d6` cho main đã vá count timeout, `0d18ab6` cho source sau
   #200. Ghi kết quả `rtk git rev-parse HEAD` và `rtk git status --short`.
   Với hash raw, dùng checkout có EOL đúng [`.gitattributes`](../../.gitattributes)
   và kiểm hash từ file đã checkout. Ghi riêng SHA của harness hoặc hash/diff
   nếu lượt kiểm dùng thay đổi local.
2. Dùng project Compose, cổng loopback, PostgreSQL DB/volume và Qdrant
   volume/collection riêng cho lượt chạy. Tạo `.env` từ mẫu ở checkout đó.
   Giữ mật khẩu DB và admin key trong cấu hình local. Tên dịch vụ, image và
   pin lấy từ Compose/Dockerfiles của SHA đã chọn. Dùng [lock frontend](../../frontend/package-lock.json),
   [requirements backend](../../backend/requirements.txt) và
   [requirements dev](../../backend/requirements-dev.txt) của chính checkout.
3. Chạy Compose config/build/up và verifier theo [runbook W7](docker-clean-setup-w7.md).
   Cột mốc hạ tầng là migration exit 0/revision `0004` và bốn dịch vụ healthy.
   Compose mặc định dùng search/feedback mock. Để nghiệm thu stack semantic,
   xác minh handoff ở mục 2–3 rồi chạy [preparation và E2E](e2e-search-w7.md)
   với `docker-compose.search.yml`, search text/image service thật và feedback
   PostgreSQL. Kiểm `/openapi.json` trên proxy và so với runtime backend.
4. Với benchmark, dùng [runbook #167](evaluation-reproducibility-w8.md) và
   [protocol #150](performance-w7.md). Runtime E2E dùng collection test mới.
   Benchmark cần reference storage CLIP/E5 đúng pin, chỉ mở trên bản sao tạm.

## 2. Nhận đúng gói và pin

Nguồn gửi ở cuối mỗi dòng cung cấp cách nhận hoặc attachment và thông tin
đối chiếu. Tải về thư mục bàn giao riêng. ZIP evidence phục vụ review, các
gói đầu vào phục vụ setup.

| Gói / người bàn giao | SHA-256 raw và nội dung cần kiểm | Nguồn nhận |
| --- | --- | --- |
| `issue87-clip200-handoff-20261111-eebfc0b2.zip` · Chi → Khuê | `b8f59e32baaa010200cfb6cdbca33e78430f727a4ef3367bae857a4c0b1f3d6d`, 3.471.237 bytes. Input/source/ready, 200 preview, metadata seed, ảnh diagnostic và bản sao Qdrant CLIP `issue89-clip-preflight-76d5d2c095b6`. | Gói gửi qua email. Liên hệ Chi để nhận đúng bản nếu thiếu. [Thông tin gửi](https://github.com/Q-Anh2610/SE2026-T03/issues/87#issuecomment-6789172331), [Khuê xác nhận hash](https://github.com/Q-Anh2610/SE2026-T03/issues/87#issuecomment-6791027519). |
| `issue114-local-inputs-pinned-v1.zip` · Chi | `289b3b9b0851a92a14ee2181257e794cf5b8fe757b3e4cdd9b4675c6e015e371`, 144.330 bytes. Bảy file local manifests/input/corpus đúng frozen config. Đối chiếu đường dẫn và hash từng file theo inventory. | [Attachment và inventory #114](https://github.com/Q-Anh2610/SE2026-T03/issues/114#issuecomment-7013264280). |
| `issue114-qdrant-storage-handoff-v1.zip` · Chi | `9bf6cfa67179387e249d9089af54e66564de81b201f9f60f4238a1b387235ee4`. Hai reference storages, có `meta.json` và `collection/.../storage.sqlite`, file manifest, checker và README. Kiểm 200 points/index và fingerprint trên bản sao tạm. Weights/cache cần chuẩn bị riêng. | [Attachment và README #114](https://github.com/Q-Anh2610/SE2026-T03/issues/114#issuecomment-7013928983), [receipt readiness của Khuê](https://github.com/Q-Anh2610/SE2026-T03/issues/114#issuecomment-7017540863). |
| `issue149-negative-feedback-evidence.zip` · Khuê | `69f15829b994214feb9907634cb018945d6c06114a8febaffe05c7f8060abaab`, 29.840 bytes. Patch harness và evidence UI âm/full W7. | [Báo cáo và ZIP #149](../evidence/issue149-negative-feedback-ui.md). |
| `issue169-huyen-independent-smoke.zip` · Huyền | `3625d862fb799c4b827286d76d47ba18539206cc7cb590a1c32cf1ccf54536c8`, 73.881 bytes. 9 checksum nội bộ và 7 Git blob hashes khớp candidate `b0e17b0`. | [Attachment #169](https://github.com/Q-Anh2610/SE2026-T03/issues/169#issuecomment-7454390525), [receipt Khuê](https://github.com/Q-Anh2610/SE2026-T03/issues/169#issuecomment-7458726057). |
| `issue170-main-393c54e-20261209-795900f6-evidence.zip` · Khuê | `2670f9e3360e13137eb75a599a9985081b6da1a8d206b8c5b8ac6d6b2acb2a60`, 233.072 bytes. Có 47 mục checksum và báo cáo riêng cho lượt 503, subset và full, kèm audit/receipts. | [Attachment #170, lượt main đầu](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7542005768). |
| `issue170-main-6838392-20261211-b23eeef0-evidence.zip` · Khuê | `73a14382b44d1e3c83e953806d6ffaf1c5f11379f86f49104b08982f52643fc6`, 172.614 bytes. 48 checksum, evidence đúng SHA tag `v1.0.0`. | [Attachment #170, lượt tag](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7624364245). |
| `issue170-main-7b5e5d6-20261212-fc1c4530-evidence.zip` · Khuê | `05e612749e64c6759e5358f36c782f97907029867668a88497c60d6780180636`, 177.499 bytes. 53 checksum, JUnit, E2E, audit, source/runtime proof và lệnh. | [Attachment #170, lượt sau vá](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7651037795). |

| Thành phần | Pin phải đối chiếu |
| --- | --- |
| Dataset runtime/benchmark | `home-interior-clear-200-v3`, 200 IDs. [Source manifest](../../data/manifests/objaverse_200.json) raw SHA-256 `9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd`. Ready #87 dùng trong #169/#170: `050ebe41f3a33dec671a879b165ee3ecf68b914c20f5f1b62051a643d11143b3`. Ready thích nghi #138 dùng ở #173/#174: `0293c2dd4929f7b202225dbaf70ec52c800b8042b33cc2ef5352fefd99cf23da`. Ghép với đúng manifest/receipt cho lượt tương ứng. [Binding #169](../release/issue169-candidate-readiness.md), [binding #174](../evidence/issue174-local-verification-20261211.md). |
| Model HTTP text/ảnh | `openai/clip-vit-base-patch32@3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`, 512D, `clip-slow-processor-rgb-l2-v1`, Cosine/L2. Text `clip-text-exact-all-filtered-v1-k200`, ảnh `image-exact-all-filtered-rgb-v1-k200`. Collection/index version của từng lượt lấy từ preparation, manifests và response versions trong evidence. [Pin retrieval](issue161-w8-retrieval-handoff.md). |
| Reference CLIP/E5 của #128/#150 | Index `issue89-clip-preflight-76d5d2c095b6` và `issue91-e5-metadata-1588f4dc33fbe62609d8`. E5 `intfloat/multilingual-e5-small@614241f622f53c4eeff9890bdc4f31cfecc418b3`, 384D, mask-mean FP32/L2, query/passage prefixes. Corpus raw SHA-256 `66efd87e34447c23b4171e13ac77d78a9c193519141d0dd6a31985c01e65b4f5`. Đối chiếu collection, named vector, payload/vector fingerprint và hash manifest. [Chi tiết bindings](issue161-w8-retrieval-handoff.md). |
| Protocol W6/W7 | Frozen config `w6-clip-e5-rrf-k20-candidate200-v1`, raw SHA-256 `1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5`. Text RRF k=20, weights 1/1, windows/cutoff 200, filters `{}`. Luồng ảnh CLIP riêng. Protocol #150 raw SHA-256 `6425907e03d67b5481df3f6477eef57b82ea15f48a5d7080e74395e3998e2e36`. Query/qrels và manifests của split nằm trong [guide #167](evaluation-reproducibility-w8.md). |

## 3. Xác minh trước khi dùng

1. So đúng tên, size (nếu có) và SHA-256 của ZIP trước khi giải nén. Ví dụ
   sau chạy trong PowerShell 7 với ZIP #169 ở thư mục hiện tại.

   ```powershell
   $archive = 'issue169-huyen-independent-smoke.zip'
   $expected = '3625d862fb799c4b827286d76d47ba18539206cc7cb590a1c32cf1ccf54536c8'
   if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $expected) {
       throw "SHA-256 mismatch: $archive"
   }
   ```

2. Giải nén sang thư mục mới. Dùng `sha256sum -c` với file
   `CHECKSUMS.sha256`, `SHA256SUMS.txt` hoặc `SHA256SUMS` tương ứng của gói, từ thư mục chứa các đường
   dẫn tương đối trong bảng. Trên PowerShell, dùng `Get-FileHash -Algorithm SHA256`
   đối chiếu từng đường dẫn trong bảng. Với manifest JSON, đối chiếu path,
   byte count và SHA-256 theo inventory, đúng số mục công bố và đủ file. Với
   source proof, so hash Git blobs của checkout theo SHA trong receipt. Raw
   bytes khác do LF/CRLF vẫn là hash mismatch, dù nội dung đọc giống nhau.
3. Với #87, kiểm đủ 200 ID nhất quán giữa source/ready/metadata, checksum và
   decode từng preview. Dùng bước kiểm gói mặc định của script seed nếu cần,
   chỉ áp dụng seed vào DB `test_*` riêng. Dùng `scripts/prepare_w7_e2e.py`
   theo [runbook E2E](e2e-search-w7.md) để nạp CLIP offline, encode 200/200,
   tạo suite-input và index cho chính lượt chạy. Chạy audit READ ONLY trên
   DB test và collection của report đã tạo.
4. Với #114, đặt inputs đúng đường dẫn theo inventory sau khi kiểm hash. Dừng
   nếu đích đã có nội dung khác. Kiểm frozen tracked pins trước, sau đó kiểm
   local inputs bằng lệnh sau từ repo root. Với storage, kiểm file đầy đủ,
   dừng process nguồn trước khi sao chép và mở bản sao theo README trong ZIP.

   ```powershell
   $frozen = '1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5'
   rtk proxy backend/.venv/Scripts/python.exe -B scripts/verify_issue114_frozen_config.py --repo . --expected-sha256 $frozen
   rtk proxy backend/.venv/Scripts/python.exe -B scripts/verify_issue114_frozen_config.py --repo . --expected-sha256 $frozen --local-inputs
   ```

   Cần `frozen_config_verified` và `local_inputs_verified=true` ở lượt thứ hai.
   Sau đó kiểm processor/tokenizer/weights nạp được offline đúng revision,
   bằng checker trong gói #114. Dùng `HF_HUB_OFFLINE=1`,
   `TRANSFORMERS_OFFLINE=1` và cache đã chuẩn bị. Readiness thành công ghi
   `dependencies_verified_without_queries`, mỗi index đủ 200 points và
   fingerprint đối chiếu đúng, reference bytes giữ nguyên. Khi chạy benchmark,
   dùng output mới và protocol tương ứng. [Điều kiện #128/#150](evaluation-reproducibility-w8.md).
5. Receipt ghi SHA/dirty/diff, người chạy, OS/CPU/RAM/tool versions, Docker
   image/digest, source/ready hashes, model/config/index/collection, project/DB
   test, cache tái sử dụng, command và exit code. Giữ log, receipts và storage
   ngoài Git, dẫn report đã lọc trong PR. Ghi cả lượt lỗi và phạm vi audit.

## 4. Mức cô lập đã ghi nhận và các bước còn thiếu bằng chứng

| Lượt | Người chạy, máy, cache và phạm vi |
| --- | --- |
| W7 Docker #148 | Khuê trên Windows `10.0.26300`, Engine 29.6.1/Compose 5.3.0, base `3a0e601` + diff local. Chi dựng độc lập trên Windows `10.0.26200`, Engine 29.8.2/Compose 5.6.0, clean `b85a793`, volumes mới rồi lặp trên volumes cũ. Docker/dependency cache có thể được dùng lại. Model/dataset chưa được nạp. [Report W7](../evidence/issue148-docker-clean-setup-20261127.md). |
| W7 integration/E2E | #146 Quỳnh Anh/Codex trên Windows 11, checkout LF và volumes mới, cache build/image có thể được dùng lại, hạ tầng mock. #149 Khuê trên Windows, Python 3.13.15/Node 24.18.1/Chrome, runtime `2cd0e5a` và harness local, dùng CLIP offline/cache sẵn, snapshot200, index `issue149-20261128T161923Z-e7bdf801` trên Qdrant server riêng. [#146](../evidence/issue146-integration-readiness.md), [#149](../evidence/issue149-negative-feedback-ui.md), [manifests](issue161-w8-retrieval-handoff.md). |
| W8 #169 | Khuê/Codex trên Windows `10.0.26300`, Ryzen 7 5800HS/7.41 GiB, Engine 29.6.1. Checkout riêng `2c245ae`, project/DB/volumes mới, cache npm/HF/OS tái sử dụng, index `issue149-20261206T044840Z-80521416`. Huyền chạy Docker trên máy Windows của mình, Codex hỗ trợ preparation/E2E/audit tại clean `b0e17b0`, Engine 29.9.2/Compose 5.6.1, preview/cache CLIP dùng lại, collection mới. Lượt Huyền độc lập với tác giả, dùng máy và cache sẵn của Huyền. [Khuê](../release/issue169-candidate-readiness.md), [Huyền](https://github.com/Q-Anh2610/SE2026-T03/issues/169#issuecomment-7454390525). |
| W8 release/main #170 | Khuê/Codex: clean `393c54e` trên Windows `10.0.26300`, Ryzen 7 5800HS/7.41 GiB, dùng HF/npm/image/OS cache và host venv. Lượt tag `6838392` dùng stack riêng, cache CLIP và ready gốc. Lượt vá `7b5e5d6` dùng cùng máy/cache có sẵn, project/DB/volume/collection mới. Mỗi lượt giữ index/receipt riêng trong ZIP. [Main đầu](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7542005768), [tag](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7624364245), [main vá](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7651037795). |
| W6 quality / W7 performance | Khuê dùng Windows/Python 3.13.15, cache CLIP/E5 offline và bản sao reference. Raw #128 thiếu tên CPU cụ thể và SHA tại lúc chạy. #150 run2 ghi Windows `10.0.26300`, Ryzen 7 5800HS, base `281f50b` + diff local, 33 source hashes, CPU seed 0, torch threads 4/4. Cold là process mới, OS/disk cache không được flush. [Provenance từng lượt](../evaluation/issue167-w8-evaluation-report.md#2-nguồn-bằng-chứng-và-provenance). |
| Laptop offline #207 | Codex chuẩn bị cho Quỳnh Anh, tag `6838392`, dùng lại dependency/frontend images, CLIP cache và volumes riêng sao chép khi project nguồn đã dừng. Overlay preview/mapping DB chỉ ở laptop. Hook Python và trình duyệt chặn outbound theo phạm vi report, Wi-Fi vẫn bật. [Bằng chứng laptop](../evidence/issue207-offline-v1-demo.md). |

| Bước chưa tái lập trong phạm vi hồ sơ | Blocker / đầu vào cần khi thực hiện |
| --- | --- |
| Benchmark có model từ checkout #167 | `--local-inputs` exit 2 vì thiếu `data/processed/issue89/clip-preflight-76d5d2c095b6/index-manifest.json`. Lượt đó dừng trước weights/live Qdrant. Nhận đúng gói #114/cache/reference từ Chi, chạy lại preflight nếu cần benchmark mới. Tracked pins và audit archive đã có kết quả riêng. [Evidence #167](../evidence/issue167-w8-evaluation-checks.md). |
| E2E mới trên source của PR #200 | PR ghi Docker Engine local đang tắt, chưa có E2E trên `6550813`. Nếu cần xác nhận runtime tại `0d18ab6`, cần Docker đang chạy, inputs #87/CLIP cache đúng pin và stack test riêng. Các lượt #170 trên SHA cũ dùng làm bằng chứng kế thừa. [PR #200](https://github.com/Q-Anh2610/SE2026-T03/pull/200). |
| Cold-cache hoặc dựng trên host vừa cài | Hồ sơ đã có checkout/project sạch và lượt người khác tác giả, nhưng các lượt có cache sẵn hoặc khả năng dùng lại Docker cache. Muốn kiểm cold-cache cần host/VM mới và receipt cài đặt, tải images/packages/model và nhận inputs đã xác minh. |
| Demo offline từ source ZIP trên laptop khác | Mapping ảnh/overlay và script Start-Demo/Stop-Demo của laptop nằm ngoài Git. Nhận cùng checklist và gói cấu hình từ người chuẩn bị laptop, hoặc dựng lại theo [hướng dẫn offline](offline-demo-v1.md). Hồ sơ chưa có checksum công bố cho gói laptop, cần pin riêng khi bàn giao gói. |
| Bản thuần setup với đúng #87 nhưng chỉ có #138 | Ready #138 có SHA khác #87 dù giữ cùng 200 IDs/preview. Nhận lại #87 để tái lập binding của #169/#170. Lượt #174 chứng minh stack chạy với ready đã thích nghi và index riêng. [Giới hạn binding #174](../evidence/issue174-local-verification-20261211.md). |

Ghi rõ blocker mới bằng path, hash kỳ vọng/thực tế và bước dừng. Bằng chứng ở
đây phục vụ #203 và là nguồn tham chiếu cho protocol tiếp theo. Review/tiếp nhận
#203 theo [quy trình nhánh](../BRANCHING.md).
