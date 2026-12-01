# E2E UI Không phù hợp và audit dữ liệu — Issue #149

Owner E2E: Đoàn Thị Minh Khuê. Phối hợp/review UI: Nguyễn Văn Duy (@nvndy27); API/DB và nghiệm thu tích hợp: Vũ Nguyễn Quỳnh Anh (@Q-Anh2610).

## Source và phạm vi

- Runtime sản phẩm: **2cd0e5aa88330c2b5d3c4f0ceb4460556f075d9e** của [PR #159](https://github.com/Q-Anh2610/SE2026-T03/pull/159), entrypoint Uvicorn sản phẩm; 85 file backend app trong container khớp hashes đã pin. Frontend product source không đổi giữa runtime và base harness.
- Harness: branch **test/149-negative-feedback-e2e**, base **b89e5236995e5464e37d8cad21fe9cfeda8a6e02**; diff local **chưa commit khi đo**. Không gán SHA base thành SHA của harness đã sửa. Hash bytes của bốn file đã chạy trong provenance.
- Bổ sung UI click **Không phù hợp** cho text/image × desktop 1280×900/mobile 390×844; vẫn giữ các ca Phù hợp. Kiểm payload event/asset/relevance=false, receipt HTTP 201/storage=postgresql/mock=false và UI “Đã lưu đánh giá.”.
- Auditor thêm --require-ui-negative, chỉ chấp nhận đủ bốn ca UI đạt ở lần chạy duy nhất, receipt có trong HTTP observations; đối chiếu DB event/query type/result IDs/versions/asset/relevance. Guard từ chối API-only, thiếu mobile hoặc receipt chưa quan sát; tương thích report lịch sử khi bỏ cờ. Không đổi API/schema/model/index/dependencies hay mã sản phẩm.

## Môi trường và lệnh

Windows, Node v24.18.1, Python virtualenv 3.13.15; Chrome qua Playwright, Docker Linux, stack test riêng issue149-w7. CLIP openai/clip-vit-base-patch32 revision 3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268, offline, OMP/MKL=4; snapshot home-interior-clear-200-v3, cùng 200 assets/points và query image pin trước đây.

Docker Desktop được khởi động lại; Compose khởi động các service hiện có, migration service hoàn tất. Không chuẩn bị/seed/rebuild/upsert lại dữ liệu/index. Hai lượt mới dùng cùng backend process; đây không phải hai ca cold-start sau restart riêng. Kết quả các restart trước trên 2cd0e5a vẫn giữ [trong bàn giao #159](https://github.com/Q-Anh2610/SE2026-T03/pull/159#issuecomment-7257804476).

Lệnh tái lập từ checkout có dependencies/config/input theo [runbook](../guides/e2e-search-w7.md):

```powershell
rtk proxy npm.cmd run build
rtk proxy npm.cmd run lint
rtk proxy <configured-python> -B -m pytest backend/tests/unit/test_w7_e2e_preparation.py backend/tests/unit/test_w7_e2e_audit.py -q -p no:cacheprovider
rtk proxy npm.cmd run test:stack -- --grep 'UI negative feedback'
rtk proxy npm.cmd run test:stack
rtk proxy <configured-python> -B scripts/audit_w7_e2e.py --report <report-of-this-run> --input <suite-input.json> --qdrant-url http://127.0.0.1:6439 --output <fresh-audit.json> --require-ui-negative
```

Lượt này dùng config tạm chỉ đổi testDir/output paths và import Playwright để dùng worktree cùng dependencies đã kiểm manifest/lock; giữ assertions, **timeout HTTP UI 15.000 ms, retries=0**, 1 worker, không skip/xfail/mock/intercept. Hai output directories riêng, không ghi đè evidence cũ.

## Kết quả thực tế

| Kiểm tra | Kết quả | Thời gian | Audit |
|---|---|---:|---|
| Build/typecheck | đạt | — | frontend production build |
| Lint | đạt | — | ESLint |
| Unit guards chuẩn bị/audit | **12 passed** | 36,02 s | 3 guards mới từ chối evidence UI thiếu |
| Riêng UI Không phù hợp | **4 passed / 0 failed / 0 skipped / 0 flaky** | 29.305 s | **4 events + 4 receipts UI âm**, READ ONLY |
| Full desktop/mobile | **20 passed / 0 failed / 0 skipped / 0 flaky** | 58.157 s | **26 events + 10 receipts**, READ ONLY; 4 UI true + 4 UI false + 2 direct API false |

Auditor mở kết nối PostgreSQL mới sau mỗi lượt, SET TRANSACTION READ ONLY và SHOW transaction_read_only=on; receipts đối chiếu theo ID, không chỉ counts. Dữ liệu full có 26 UI search events được audit và 2 direct API search events thêm trong counts; receipt trực tiếp vẫn đối chiếu DB event/asset.

| Counts | Trước | Sau | Chênh lệch |
|---|---:|---:|---:|
| assets | 200 | 200 | 0 |
| search_events | 204 | 236 | 32 |
| feedbacks | 40 | 54 | 14 |

Qdrant **200 points**, vector config và fingerprint canonical toàn bộ point IDs + payloads + vectors trước/sau giống nhau: **ea834d830f2c850c9b754373b868037fe775e034a2a8803f05f4f45ed31ec310**. Không thay index để làm test đạt.

## Receipts UI âm — lượt riêng

| Project | Query | Feedback ID | Search event ID | Asset ID |
|---|---|---|---|---|
| stack-desktop | text | `5c9f5b8f-fbf6-46ed-9389-d911b619887b` | `ef00cf49-b011-4e81-bd2a-8db4ca2c0f1f` | `objaverse_a0fa677edd6a417f869d7dcf224484c4` |
| stack-desktop | image | `f647b484-02c3-48b3-9d88-49329a8e3eda` | `4b190ef7-2a14-4d3c-840d-90df00901c56` | `objaverse_0060af6f4da24224a4770eea54685ecf` |
| stack-mobile | text | `07f8f0ad-b4da-434e-985b-283177459c66` | `4263f8e3-90c5-40e2-998b-b6d070098340` | `objaverse_a0fa677edd6a417f869d7dcf224484c4` |
| stack-mobile | image | `4c1dc24e-6c79-40fa-a7c6-10d0a7822af2` | `4e4ec541-bacc-4200-a186-af94d0d0c255` | `objaverse_0060af6f4da24224a4770eea54685ecf` |

Mỗi receipt trên có relevance=false, storage=postgresql, mock=false và khớp DB mới READ ONLY. Lượt full có bốn receipts UI âm độc lập khác, lưu trong persistence report của full; không gộp ca trùng thành suite 24 ca.

## Giới hạn và bàn giao

- Khuê thực hiện các lượt mới; nhờ **Duy** review selectors, payload và xác nhận coverage nút Không phù hợp. Không ghi nhận đó là lượt độc lập của Duy hoặc suy ra Approve từ kết quả local.
- Runtime vẫn là source #159; chưa biến kết quả thành chạy trên develop đã merge. Quỳnh Anh chủ trì review/tích hợp #159 và chốt tiêu chí #149; chưa đóng #147/#149/M6 hoặc kết luận cold-start ổn định/SLA.
- Giữ [lượt lỗi 0210600](https://github.com/Q-Anh2610/SE2026-T03/pull/159#issuecomment-7256415734) và các trace lịch sử. Không chạy unit tests song song với E2E. Tải nền/cache host không được kiểm soát; không phải benchmark.
- Raw Playwright reports/logs ở thư mục runtime đã ignore; gói bàn giao chỉ có report/patch, provenance hashes, audit và phase logs đã lọc. Không có .env/credentials, weights, bulk data, database dumps, screenshots hoặc traces.

## Bằng chứng đã công bố

- [Bàn giao tại Issue #149 và yêu cầu Duy review](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7285243507).
- [ZIP patch và evidence](https://github.com/user-attachments/files/35629840/issue149-negative-feedback-evidence.zip), 29.840 bytes, 9 entries; SHA256 `69f15829b994214feb9907634cb018945d6c06114a8febaffe05c7f8060abaab`.
- Giữ nguyên provenance của phép đo trên diff local trước commit. Commit công bố chứa phần harness/auditor đã kiểm chứng; việc tạo commit không đổi kết quả thành một lượt chạy mới hoặc CI của commit đó.
- Phase logs được thu từ thời điểm runner bắt đầu; file log của lượt full chứa cả request của lượt riêng trước đó. Các report Playwright và audit được tách riêng theo lượt.
