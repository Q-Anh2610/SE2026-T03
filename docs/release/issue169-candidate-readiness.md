# Nghiệm thu kỹ thuật candidate W8 — Issue #169

Ngày 06/12/2026. Phần Khuê, Codex thực thi và hỗ trợ phân tích; không ghi đây là lượt dựng của thành viên độc lập.

**Kết luận:** các kiểm tra kỹ thuật trên runtime candidate đạt sau sửa hai selector của harness. Chưa chấp thuận readiness/release: còn review/tích hợp sửa harness, thành viên khác tác giả hướng dẫn dựng/smoke độc lập và Quỳnh Anh tiếp nhận kết luận. Không đóng #169, không chạy #170 hoặc phát hành tag.

## Candidate và provenance

- [Quỳnh Anh chốt candidate](https://github.com/Q-Anh2610/SE2026-T03/issues/169#issuecomment-7442203798): `2c245aeed6706d57806f8b5522b34fffa5568d73`, sau PR #182; danh sách W8 #171/#176/#179/#175/#178/#181/#182, kế thừa API/DB/retrieval và tooling W7.
- Checkout CI PR #182 `19e72d98cf083e7af40a09d7f36a607b69eadab3` và candidate có cùng tree `8612bd9f20fe3ca3b884a7d9c78e391460f86127`. Bốn run [CI](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/47545927842), [Frontend/API](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/47545927765), [Docker](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/47545927745), [branch policy](https://github.com/Q-Anh2610/SE2026-T03/actions/runs/47545927772) là CI của merge candidate; không gọi là run trực tiếp trên SHA develop.
- Checkout riêng trên nhánh `test/169-rc-acceptance`, clean khi chuẩn bị data và build images. Đối chiếu Git xác nhận backend/app, frontend/src, compose và nginx không đổi so với candidate. Hai selector test được sửa sau lượt lỗi; docs/evidence viết sau tất cả lượt kiểm. CI cũ không tự xác nhận bản sửa harness của #169; PR/CI/review được theo dõi tại Issue.
- [Evidence gọn](../evidence/issue169-w8-rc-checks.json) lưu source hashes, package versions, image IDs, requests, timings, report hashes và cả lượt lỗi.

## Môi trường và đầu vào

- Cùng máy vật lý Windows `10.0.26300`, AMD Ryzen 7 5800HS with Radeon Graphics        , 16 logical CPUs, 7.41 GiB RAM. Node v24.18.1, Chrome 158.0.8127.108, host Python 3.13.15, Docker Engine 29.6.1.
- Project `issue169-20261206-1fed298b`; database `test_issue149_issue169_20261206_1fed298b`; PostgreSQL/Qdrant volumes và collection mới. Frontend nginx http://127.0.0.1:18069, backend http://127.0.0.1:18070, PostgreSQL loopback 15469, Qdrant http://127.0.0.1:16369. Trước khi dựng không có container đang chạy. Cache npm/model và cache hệ điều hành được tái sử dụng; đây không phải máy vật lý mới hay phép đo cold cache.
- Build theo Dockerfiles/lockfiles của candidate; pip check trong image đạt. Image runtime và IDs được ghi trong JSON; image dùng torch CPU 2.8.0+cpu, preparation host dùng torch 2.8.0, transformers 4.57.1, qdrant-client 1.15.1, Pillow 13.0.0.
- Handoff #87 đúng snapshot `home-interior-clear-200-v3`, 200 asset/preview; source SHA-256 `9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd`, ready SHA-256 `050ebe41f3a33dec671a879b165ee3ecf68b914c20f5f1b62051a643d11143b3`. Script hiện có kiểm hash từng preview, source/ready/200 IDs và encoder pin trước encoding.
- CLIP `openai/clip-vit-base-patch32@3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`, dimension 512; encode 200/200, 0 lỗi/bỏ qua, seed 0, batch 8, 4 host torch threads theo script. Collection `issue149_cb7b2717a6ef47639435fc2dd710bf7c`, index `issue149-20261206T044840Z-80521416`; text config `clip-text-exact-all-filtered-v1-k200`, image config `image-exact-all-filtered-rgb-v1-k200`.
- Dùng Qdrant server riêng, không mở SQLite reference bằng client. Đối chiếu trước/sau 216 file vật lý của gói handoff cho thấy raw bytes không đổi, gồm reference index. Frozen tracked pins verifier đạt; không thay W6 config/query/qrels hoặc benchmark. Đây là kiểm thử hành vi API/stack, không đổi binding benchmark RRF.

## Kết quả và các lượt phải giữ riêng

| Kiểm tra | Kết quả / exit code | Giới hạn |
|---|---|---|
| Compose infra/migration, build và full stack | Đạt / 0 | PostgreSQL, Qdrant, backend, frontend healthy; migration exit 0 |
| Frozen tracked pins | Đạt / 0 | Chỉ tracked pins; không tự là kiểm local benchmark index |
| Preparation offline | 200 embedded, 0 failed/skipped / 0 | Metadata/index riêng, không tải weights/dataset |
| Harness nguyên bản trên candidate | **18 đạt / 2 lỗi**, exit 1 | Hai ca text AND filters/empty desktop/mobile dừng ở selector sau detail; giữ report/trace/screenshot |
| Harness sau sửa selector | **20/20 đạt**, exit 0; 64.791 s | Một worker, retries=0, UI expect 15 s, test timeout 90 s giữ nguyên |
| Persistence audit kết nối mới | **26 search events / 10 receipts** khớp / 0 | Transaction READ ONLY, 8 receipts từ UI, đủ 4 UI âm text/image × desktop/mobile |
| Qdrant audit | 200 point, IDs/payload versions khớp | Không upsert khi query/audit; reference bytes không đổi |

Full 20 ca bao phủ OpenAPI JSON qua nginx, text/image retrieval, AND filters, pagination, unique IDs/ranks/versions, detail/back, empty state, feedback Phù hợp/Không phù hợp, invalid limit và ảnh hỏng trên desktop/mobile. HTTP thật, CLIP thật, PostgreSQL và Qdrant server; không route.fulfill hoặc mock encoder. Query image là preview nằm trong index, phù hợp regression hành vi nhưng không là đánh giá relevance độc lập.

Sửa harness tại [search.spec.ts](../../frontend/tests/stack/search.spec.ts): hai locator `summary` với regex chính xác `/^Bộ lọc$/` đổi thành `#search-filters > summary`. Sau detail/back badge làm tên thành “Bộ lọc 5”; report lỗi chỉ rõ chờ click ở dòng 164. Không xóa assertion empty/filters, không skip/xfail, đổi timeout/retry hoặc sửa runtime. Lượt sau giữ cùng DB/collection; không reset dữ liệu để che lỗi. DB audit thấy 200 assets, 56 events và 20 feedbacks, bao gồm các lượt trước; 10 receipts xác minh ở bảng thuộc report cuối, không cộng suite thành 40 test khác nhau.

## Request đầu sau hai lần khởi động riêng

Chỉ dùng warm-up có sẵn trong application lifespan. Mỗi quan sát stop rồi recreate backend/frontend riêng, giữ DB/Qdrant, chờ health của Compose; không gọi search phụ trước request đo, không retry, HTTP client timeout 15.000 ms. Startup wall bên dưới gồm recreate/health wait của Compose, không là chỉ thời gian load model. Request gửi qua nginx, response IDs/versions được đối chiếu và tương quan log server.

| Luồng đầu | Startup wall | Gap sau compose-ready | HTTP wall | Server duration | HTTP / event |
|---|---:|---:|---:|---:|---|
| Text-first | 69.046 s | 401 ms | 2.320 s | 2.168 s | 200; `b9b420f0-884d-466f-b94f-afba7821c553` |
| Image-first | 68.470 s | 439 ms | 2.936 s | 2.855 s | 200; `8fe0b4d2-c452-4ca2-a8be-41211ef6dee4` |

Text raw observer ban đầu exit 1 sau response 200 vì giả định sai rằng server phải giữ request UUID do client gửi. Runtime hiện tự sinh UUID tại request logging; verifier được sửa theo contract và đọc lại response/log của **chính lượt text đó**, không gửi lại request text để thay bằng lượt đạt. File lỗi và helper cũ giữ nguyên trong raw; đối chiếu độc lập exit 0. Request IDs thực nhận: text `df3077ce-a870-418a-98cf-1f9c2d1a6dfb`, image `e43e1a93-c3e6-4795-9270-7033c45ac625`. JSON giữ phase timings; spans lồng nhau không cộng thành tổng latency. Hai quan sát với cache tái sử dụng không chứng minh SLA, concurrency capacity hoặc tốc độ trên máy khác.

## Tái lập và raw artifacts

Theo [runbook stack thật](../guides/e2e-search-w7.md) và [Docker clean setup](../guides/docker-clean-setup-w7.md), checkout SHA đã chốt, ghi dirty status, dùng project/ports/DB `test_issue149_*` rỗng riêng và HF offline/cache đúng revision. Dùng nguyên scripts preparation/audit của candidate; áp dụng diff hai selector trước lượt kiểm lại. Không tái sử dụng volumes/DB/index đang dùng chung.

Các lệnh thực thi local, từ checkout nghiệm thu (helper/config/log nằm ngoài Git):

~~~powershell
rtk proxy powershell -NoProfile -ExecutionPolicy Bypass -File data/runtime/issue169/control.ps1 -Mode pins
rtk proxy powershell -NoProfile -ExecutionPolicy Bypass -File data/runtime/issue169/control.ps1 -Mode infra
rtk proxy powershell -NoProfile -ExecutionPolicy Bypass -File data/runtime/issue169/control.ps1 -Mode prepare
rtk proxy powershell -NoProfile -ExecutionPolicy Bypass -File data/runtime/issue169/control.ps1 -Mode start
rtk proxy powershell -NoProfile -ExecutionPolicy Bypass -File data/runtime/issue169/control.ps1 -Mode cold-text
rtk proxy powershell -NoProfile -ExecutionPolicy Bypass -File data/runtime/issue169/control.ps1 -Mode cold-image
rtk proxy node data/runtime/issue169/verify-cold.mjs
rtk proxy powershell -NoProfile -ExecutionPolicy Bypass -File data/runtime/issue169/control.ps1 -Mode e2e
rtk proxy powershell -NoProfile -ExecutionPolicy Bypass -File data/runtime/issue169/control.ps1 -Mode audit
~~~

Helper gọi `scripts/prepare_w7_e2e.py`, `npm run test:stack` và `scripts/audit_w7_e2e.py --require-ui-negative`; secret chỉ đọc từ .env local, không đưa vào report/Git. Trên máy khác dùng các lệnh công khai và cách truyền env của runbook; helper local chứa paths/config riêng, không là dependency sản phẩm được commit.

- Raw root: `data/runtime/issue169/20261206-1fed298b/` trong checkout nghiệm thu; có logs/metadata từng mode, cold JSON/backend logs, original report cùng 8 file backup screenshot/trace/context, patch và report audit. Giữ cả lỗi nguyên bản. Sau kiểm chứng đã stop riêng project test (exit 0), giữ containers/volumes và raw evidence; chưa xóa hoặc reset dữ liệu.
- Preparation: `data/runtime/issue149/20261206T044840Z-80521416/`, có manifests, source/ready/previews và suite-input. Final Playwright report: `frontend/test-results/stack-report.json`; hashes ở evidence JSON.
- Không chạy lại benchmark quality/performance W6/W7, không retune model/index/RRF, không sửa dữ liệu hoặc raw results đã khóa.

## Gate còn lại

- [ ] Review/tích hợp diff hai selector, chạy CI phù hợp cho source mới; công bố SHA mới nếu candidate thay đổi và đối chiếu phần phải kiểm lại.
- [ ] Thành viên khác tác giả hướng dẫn dựng/smoke độc lập, ghi người chạy và bằng chứng thật. Checkout mới trên cùng máy của tác giả không thỏa gate này; chưa có xác nhận người thực hiện.
- [ ] Quỳnh Anh/owner review readiness và tiếp nhận; các demo/xác nhận đóng góp còn lại giữ theo #173/#174.
- [ ] Release PR develop → main, kiểm #170 và quyết định tag do nhóm thực hiện sau các gate. Không tự suy “ready”, đóng Issue hoặc phát hành từ kết quả local này.
