# Bằng chứng chuẩn bị tích hợp W7 — Issue #146

> Cập nhật 02/12/2026: nhánh #154 đã nhận develop `dafdafd`, gồm #164/#165/#155.
> Các lượt 28/11 và 01/12 bên dưới giữ nguyên như lịch sử. Kết quả mới và
> trạng thái bàn giao hiện tại ở mục cuối; không gán phép đo cũ cho SHA mới.

Lượt chuẩn bị ngày 28/11/2026 (Asia/Bangkok), nhánh
`chore/146-release-integration-readiness`; base develop
`213472bdeff7b6eef9b9f7ac6c54c79099831589` (merge #153/#145).
Đây là phần làm trước, **chưa nghiệm thu toàn #146 hoặc phát hành**.

## Phần đã thực hiện

- Đọc README/ROADMAP, hướng dẫn API #145, Docker #148, rebuild #135 và quy trình
  release; đối chiếu GitHub và các bàn giao hiện có, không chỉ dựa vào ô tick.
- Xác nhận #145 đã merge, có Duy review client và Khuê review setup/bằng chứng
  trên [PR #153](https://github.com/Q-Anh2610/SE2026-T03/pull/153).
- Ghi bảng đầu vào #142/#135/#148 đã sẵn sàng, #149/#150/#151 còn chờ tại
  [readiness W7/W8](../release/w7-integration-readiness.md).
- Lập checklist W8, tách readiness khỏi quyền mở/merge release PR hoặc tag.
- Tạo checkout detached riêng từ đúng base để kiểm chứng, giữ nhánh của người
  dùng và .env/DB/index đang dùng nguyên trạng.

Không sửa backend/frontend runtime, nginx/Compose, frozen config, dataset,
manifest/hash lịch sử hoặc active index. Không thực hiện benchmark hoặc nhận
phần E2E/hiệu năng của Khuê thành việc đã hoàn thành trong #146.

## Raw pins và checkout

Checker trên checkout local với `--local-inputs` dừng ở
`raw_hash_mismatch:data/benchmark/queries.csv`; chưa kiểm hết local inputs.
Git status sạch không bảo đảm raw bytes giống artifact đã khóa khi Git tự
chuẩn hóa xuống dòng:

| Bytes | SHA-256 / quan sát |
|---|---|
| Git blob HEAD:queries.csv | e202a0dc62406826ec29a2946d489c359a222133e6c530a9954832760d965470; 0 CRLF |
| File local hiện có | 80e7de4db77929bc79c87ddb1da1bdb1f101832d39a2fd3c6549ec8db7ae30b9; 74 CRLF |

Đối chiếu trong bộ nhớ cho thấy file local chuyển CRLF→LF thì bằng blob Git;
không ghi phép chuyển đó lên file, không sửa hash đã khóa để bỏ qua gate.
`.gitattributes` hiện quy định text/eol=lf cho queries.csv và frozen config.

Checkout tạm tạo bằng `git -c core.autocrlf=false worktree add --detach ...`
từ đúng base, dirty=false. Checker repo pins tại đó đã đạt trước build Docker:

```powershell
python scripts/verify_issue114_frozen_config.py --repo <checkout-sạch> --expected-sha256 1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5
```

Đây là kiểm raw pins trong Git, **không** xác nhận local inputs/weights/storage
đã đủ, không mở Qdrant, không chạy retrieval hoặc benchmark. Khi #150 bàn giao,
cần kiểm thêm local inputs đúng byte hashes và binding theo protocol owner.

## Docker và smoke tích hợp

**Đạt phần hạ tầng/API mock; chưa nghiệm thu semantic/E2E/benchmark.**
Source chạy từ checkout detached sạch của base ở đầu báo cáo. Không build từ
working tree đang sửa tài liệu. Mỗi lượt tạo .env từ mẫu với password local
ngẫu nhiên không in ra log, ports loopback riêng, project UUID và volumes mới.
Không dùng DB/volumes của project phát triển hoặc tải weights/dataset.

| Lượt | Kết quả |
|---|---|
| 20261128-137e845b81 | Compose config/build/up đạt, bốn services healthy. Verifier PowerShell 5.1 không resolve được Get-FileHash nên dừng trước HTTP checks; giữ report failed, không coi lượt này đạt verifier |
| 20261128-99795272fd | Chạy nguyên verifier bằng PowerShell 7.6.9: initial và repeat đều infrastructure_verified; toàn quy trình partial_integration_verified |

Lượt đầu build dependencies/image; lượt sau dùng lại build/image cache nhưng
checkout và volumes mới. Không gọi đây là máy vật lý mới. `pip check` trong
build đạt. Môi trường Windows 11 build 26200, Docker Engine 29.8.2, Compose
5.6.0; verifier nguyên repo hỗ trợ PowerShell 5.1/7, lượt đạt dùng `pwsh`.
Không bỏ checks hoặc sửa verifier để vượt lỗi cmdlet ở môi trường đầu.

Lượt đạt từ `2026-11-28T12:12:06.154610+00:00` đến
`2026-11-28T12:13:42.609542+00:00`; source dirty=false trước/sau smoke:

- PostgreSQL, Qdrant, backend, frontend healthy; migration container exit 0,
  revision 0004/head. UI HTML có React root, backend và proxy liveness đạt.
- GET assets qua nginx đọc DB thật/mock=false, items rỗng đúng DB/volumes mới.
  Qdrant ready và 0 collection; đây không phải bằng chứng index semantic đã có.
- HTTP text/image search qua nginx trả 200/mock=true. POST feedback thủ công
  qua nginx trả 201/storage=memory; **không đi qua bước frontend đọc OpenAPI**,
  nên không chứng minh feedback UI hoạt động. Validation trả 400/INVALID_REQUEST.
- Chạy `compose up` lần hai trên cùng volumes rồi nguyên verifier lần hai:
  vẫn đạt. Không seed fixture/metadata/index vào DB/Qdrant để ép passed.
- Đã kiểm sau dọn: cả hai project không còn containers/volumes, cả hai worktree
  được remove thành công. Images/build cache được giữ lại; không prune chung.

### Repro proxy runtime OpenAPI

Đã kiểm bằng HTTP trên project riêng từ đúng base, không còn chỉ là nhận xét
tĩnh như lượt #145:

| Request | Quan sát |
|---|---|
| GET backend-origin/openapi.json | 200, JSON có paths |
| GET frontend-origin/openapi.json | 200, Content-Type text/html, có React root, không phải JSON |

Đối chiếu feedback-client.ts: client fetch path này trước khi POST, còn nginx
đưa vào SPA fallback. Ưu tiên cao đối với nghiệm thu feedback UI cùng origin;
chưa chạy browser E2E để ghi tác động người dùng ở lượt này. Chưa sửa nginx/
client và chưa tự đăng comment/issue. Bàn giao repro sang #147, phối hợp
Khuê/Duy và nhận xác nhận E2E sau sửa ở #149.

### Tái lập và artifact

Dùng checkout mới từ commit đã ghi, kiểm dirty status, tạo .env theo
[runbook #148](../guides/docker-clean-setup-w7.md); đặt bốn host ports trống và
password riêng. Từ checkout đó, chọn project mới do lượt chạy sở hữu:

```powershell
docker compose -p issue146-local -f docker-compose.yml config --quiet
docker compose -p issue146-local -f docker-compose.yml up --build -d --wait --wait-timeout 180
pwsh -NoProfile -File scripts/verify_docker_stack.ps1 -ProjectName issue146-local
```

Chạy up/verifier lần hai để kiểm dùng lại volumes; gọi health/assets, text/image
mock/feedback thủ công theo [guide API](../guides/api-reproducibility-w7.md).
Đối chiếu `/openapi.json` trên cả backend/frontend origins bằng curl. Khi dọn,
chỉ dọn project/volumes do chính lượt này tạo theo runbook; không prune chung.
Nếu dùng worktree tạm, kiểm absolute path nằm trong thư mục tạm riêng và xóa
.env của lượt chạy trước khi remove worktree; không force-remove thay đổi khác.

[Bằng chứng JSON nhỏ](issue146/clean-integration-20261128.json) có checks,
source hashes, image IDs, môi trường, raw report hashes của cả lượt fail/pass
và xác nhận dọn. Đã loại .env, credentials, logs và absolute worktree path.
SHA-256 JSON:
`4166a6aacec1b656f39fcbe598e3b2451aebfa7fef1add68a2bdb9881b1fadf2`.
Raw reports/logs giữ riêng ngoài Git ở
`data/processed/issue146/<run ID>/`; verifier báo issue 148 vì được tái sử dụng
nguyên bản, không đổi bằng chứng lịch sử #148. Bản JSON bổ sung thuộc #146.

Đã đối chiếu initial/repeat: source hashes và image IDs khớp. Kiểm tra cuối
`git diff --check`, whitespace, link file Markdown và JSON evidence đạt;
Git diff không chứa thay đổi runtime, frozen config hoặc data. Không thêm unit
tests cho thay đổi tài liệu; Docker/verifier/HTTP probes là kiểm chứng thực tế
ở lượt này, không mượn số tests của #145 để báo thành kết quả #146.

## Việc còn chờ

| Đầu ra | Người bàn giao | Điều kiện bổ sung |
|---|---|---|
| E2E #149 | Khuê, phối hợp Duy/Quỳnh Anh | PR/commit, UI/API/DB/vector store thật, reports/traces an toàn và lỗi còn mở |
| Hiệu năng #150 | Khuê, phối hợp Chi | Command, model/index/config/snapshot/hashes, máy, cold/warm, p50/p95 và giới hạn |
| UI #151 | Duy | User testing, PR đã merge và bằng chứng responsive/accessibility trên UI đã tích hợp |
| Proxy runtime spec | Quỳnh Anh triage #147, phối hợp Khuê/Duy | Tái hiện, PR sửa đúng owner, regression và #149 xác nhận feedback UI |
| Chốt #146 | Quỳnh Anh/Khuê | Đồng bộ develop sau các PR, kiểm lại phần bị ảnh hưởng và cập nhật readiness |

GitHub tại lượt rà: #149/#150/#151 còn mở, chưa có comments bàn giao mới;
#151 có kết quả local mô tả trong issue. Không khẳng định chưa ai làm local,
chỉ ghi chưa có đủ bằng chứng tích hợp. Giữ các mục chờ chưa tích, không đóng #146.

CI/review của nhánh #146 chưa thực hiện; không mượn checks/approval của #153
để coi thay đổi này đã qua CI/review. Không mở release PR hoặc tạo tag.

## Cập nhật sau merge runtime #159 — 01/12/2026

### Source và bàn giao đã đối chiếu

- Nhánh #154 `chore/146-release-integration-readiness`, HEAD trước ghép `d18b2a0`,
  nhận origin/develop `0a61806cc2b2f6d8aacc8ad10f6cd91ac61d40b6` bằng merge
  --no-commit. Auto-merge README thành công, không có conflict cần sửa tay.
  Chưa commit/push lần cập nhật này; không sửa runtime từ develop.
- [#145](https://github.com/Q-Anh2610/SE2026-T03/issues/145) và
  [#147](https://github.com/Q-Anh2610/SE2026-T03/issues/147) đã đóng;
  [#159](https://github.com/Q-Anh2610/SE2026-T03/pull/159) đã được Duy Approve,
  CI đạt và merge tại `0a61806`. Proxy #158 và harness #156 đã có trong develop.
- [Khuê bàn giao trên runtime `2cd0e5a`](https://github.com/Q-Anh2610/SE2026-T03/pull/159#issuecomment-7257804476):
  full 16/16, text-first 1/1, image-first 1/1, giữ timeout 15 giây/retries=0;
  full audit READ ONLY 22 events + 6 receipts, mỗi ca riêng 2 events, index 200
  points/fingerprint không đổi. Đây là số đo của Khuê, không phải lượt agent chạy
  mới hoặc phép chạy trên commit merge develop.
- [Duy xác nhận UI trên `2cd0e5a`](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7284116130)
  và [Chi review timing/source/evidence](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7258268126).
  [Quỳnh Anh chấp nhận bằng chứng API/DB trong phạm vi bàn giao](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7275685643).
- [#164](https://github.com/Q-Anh2610/SE2026-T03/pull/164), commit `2441a5a`:
  Khuê mở rộng harness/auditor UI Không phù hợp, báo riêng 4/4 và full 20/20,
  audit 4 UI receipts âm ở lượt riêng; full 26 UI events + 10 receipts.
  Runtime vẫn pin `2cd0e5a`; hai lượt này không phải hai ca cold-start riêng.
  PR còn Draft/chưa merge, #149 vẫn mở chờ review/nghiệm thu tổng thể.

Giữ lỗi timeout lịch sử tại request `930a6852-49e2-4cec-b82c-a7ea219b418c` và
các trace/proxy repro cũ. Không biến việc đóng #147 hoặc một lượt E2E đạt thành
cam kết root cause/SLA hoặc toàn bộ M6 đã hoàn thành.

### Kiểm chứng mới của #146

Lượt dựng/smoke mới dùng checkout detached sạch LF từ chính develop `0a61806`,
project Compose UUID, ports loopback và volumes mới. Không dùng .env, DB/index
hoặc project Docker môn học khác; không tải model/dataset. Image/dependency cache
có thể được dùng lại, không gọi đây là máy vật lý mới.

Kết quả **partial_integration_verified**, từ `2026-11-30T17:37:20.480594+00:00`
đến `2026-11-30T17:41:23.245619+00:00` (ngày 01/12 UTC+7):

- Frozen Git inputs checker đạt, config `w6-clip-e5-rrf-k20-candidate200-v1`
  khớp raw SHA-256 đã khóa. Không xác nhận local inputs/model/index hoặc benchmark.
- Compose config/build/up đạt; bốn services healthy, migration exit 0,
  revision 0004/head. Verifier PowerShell 7.6.9 đạt initial và repeat trên cùng
  volumes; source hashes/image IDs khớp, checkout dirty=false trước/sau.
- Proxy `/openapi.json` trả 200/application-json, bằng backend spec, không còn
  SPA HTML ở route này; SPA fallback/UI HTML/liveness vẫn đạt.
- Assets qua proxy đọc PostgreSQL thật, mock=false và rỗng đúng DB mới.
  Search text/image trả 200/mock=true, feedback 201/storage=memory; validation
  trả 400/INVALID_REQUEST. Qdrant ready, 0 collections. Chưa browser/semantic E2E.
- Đã dọn đúng project `issue146-20261201-74471e858d`: không còn containers/volumes,
  worktree tạm được remove thành công; images/build cache giữ lại, không prune chung.

[JSON evidence nhỏ đã lọc](issue146/clean-integration-20261201.json), SHA-256:
`20d316365298802c2a18acc874b5c30ebc8a16ca896bac2a5cd0e67ca9a18e6a`.
Report giữ source hashes, image IDs, checks và hashes raw JSON. Env/password,
logs và absolute worktree path không đưa vào Git. Raw reports/logs giữ local
ngoài Git tại `data/processed/issue146/20261201-74471e858d/`.

Không sửa verifier/runtime/Compose để làm smoke đạt. Lượt này kiểm lại chính
hướng dẫn/product source từ develop sau #159, không dùng kết quả E2E của Khuê
như phép chạy của #146 và không thay report lịch sử ngày 28/11.

### Những phần vẫn cần bàn giao

- **#150 — Khuê:** chưa có report/PR bàn giao benchmark tại lần đối chiếu này.
  Cần commands, frozen config/snapshot/index/model versions, máy/môi trường,
  số lượt, cold/warm, p50/p95 và giới hạn; API CLIP và frozen E5/RRF phải ghi
  đúng phạm vi. Timings của E2E không thay kiểm khả năng tái lập benchmark.
- **#151/#155 — Duy:** vẫn ghi chưa có user testing với người tham gia thật;
  #155 còn Draft/chưa merge. Kết quả kỹ thuật/UI của #149 không thay user testing.
- **#149/#164:** review coverage UI âm và tổng hợp nghiệm thu theo source thực tế;
  chưa dùng merge harness hoặc runtime để tự đóng #149.
- Sau các bàn giao/tích hợp còn lại, cập nhật snapshot và kiểm lại phần bị ảnh
  hưởng; nhờ Khuê review readiness #154. Không bắt lặp nguyên bộ E2E đã đạt nếu
  không có thay đổi hoặc điểm kiểm chứng mới.

Giữ #146 và PR #154 mở/Draft. Các tiêu chí benchmark và readiness tổng thể
chưa được tích; không mở release PR, merge develop → main hoặc tag release.

## Cập nhật sau các bàn giao cuối W7 — 02/12/2026

### Source và trạng thái hiện tại

Nhánh PR #154 `chore/146-release-integration-readiness`, HEAD trước ghép
`2f29253622e825247505e3fe145518da951f437b`, nhận origin/develop
`dafdafdf6d1c42e7b7fffb96a28ceefdace38eff` bằng merge `--no-commit --no-ff`.
Không có conflict. Chưa commit/push lần cập nhật này; code sản phẩm, tests và
artifacts kế thừa nguyên develop. Phần chỉnh mới của #146 chỉ là README,
readiness và báo cáo/evidence; không sửa runtime, protocol hoặc frozen inputs.

- **#149 đã đóng**, [PR #164](https://github.com/Q-Anh2610/SE2026-T03/pull/164)
  đã merge tại `281f50b56f556a1feb0e5340793878740644e493`.
  [Report UI âm](issue149-negative-feedback-ui.md) ghi 4/4 ca riêng và full
  20/20, audit READ ONLY lần lượt 4 events + 4 receipts âm và 26 UI events +
  10 receipts (4 UI true, 4 UI false, 2 direct API false), index 200 không đổi.
  Runtime vẫn là `2cd0e5a`; không gộp hai suite hoặc gọi là phép chạy trên SHA merge.
- **#150 đã đóng**, [PR #165](https://github.com/Q-Anh2610/SE2026-T03/pull/165)
  đã merge tại `5dd091819ddd8577c3030b0f63312524211360ac`, HEAD `46aecf9`.
  [Report](../evaluation/issue150-w7-performance.md) và
  [runbook](../guides/performance-w7.md) đã có raw/provenance/protocol cùng
  lệnh tái lập. Khuê thực hiện 178/178 calls, 0 lỗi: 6 cold, 10 warm-up và
  162 measured warm. Text dùng CLIP+E5/RRF service, image dùng CLIP, CPU/local
  Qdrant; không phải phép đo HTTP API baseline/DB/UI. Base khi đo `281f50b`,
  dirty=true trước commit công bố `9ed2283`; không đổi provenance sang `46aecf9`
  hoặc SHA merge. Chi/Quỳnh Anh đã review theo phạm vi trên PR; không nhận là
  họ đã tự chạy lại benchmark model thật.
- **#151 đã đóng**, [PR #155](https://github.com/Q-Anh2610/SE2026-T03/pull/155)
  đã merge tại `dafdafd`, HEAD `28c1077`. [Bằng chứng của Duy](w6-search-navigation.md)
  có user testing thật: query `ghế`, category đúng case `Nội thất`, detail,
  rồi query `glb` và Back khôi phục query. Phạm vi người dùng thử được ghi riêng;
  draft chưa gửi khi điều hướng là kiểm kỹ thuật, không nhận là user testing.
  606 component tests và 52 Playwright fixture tests là kết quả của Duy;
  không biến chúng thành lượt semantic E2E mới của #146.

### Kiểm chứng mới từ checkout sạch

Lượt `20261202-59cdf0e490`, từ `2026-12-02T08:55:00.971936+00:00` đến
`2026-12-02T09:02:00.427820+00:00` (**15:55–16:02 Asia/Bangkok**), dùng checkout
detached sạch LF từ `dafdafd`. Project Compose, ports loopback và volumes mới;
.env riêng từ mẫu với password ngẫu nhiên không đưa vào Git. Images/build cache
có thể được dùng lại; không coi đây là máy vật lý mới.

| Kiểm tra vừa chạy | Kết quả / giới hạn |
|---|---|
| Frozen Git inputs checker | Exit 0, raw config SHA-256 đúng freeze; chưa xác nhận local models/index |
| Evaluation/frozen/RRF/auditor regression | **144 passed, 0 failed, 0 skipped**, pytest summary 144.80 s; dùng fixture, không inference model |
| Tính độc lập raw benchmark #150 | 8 workers/PIDs, 178 calls thành công, 6 cold + 10 warm-up + 162 warm; counts/query sets từng pass, nearest-rank p50/p95, min/max và throughput khớp report |
| Source/protocol review | Protocol raw SHA khớp; 33 source files: **5 raw matches + 28 khớp nội dung sau đối chiếu LF/CRLF trong bộ nhớ**; không ghi ngược hoặc gọi cả 33 là raw matches |
| Compose config/build/up | Đạt; PostgreSQL/Qdrant/backend/frontend healthy, migration exit 0, revision 0004/head |
| Verifier initial và repeat | Cả hai `infrastructure_verified`; cùng source hashes/image IDs, dùng lại đúng volumes của lượt chạy |
| Proxy OpenAPI/SPA/health | `/openapi.json` trả 200 JSON bằng backend spec; SPA HTML/fallback và liveness vẫn đạt |
| HTTP API smoke | Assets đọc PostgreSQL thật, mock=false và rỗng đúng DB mới; text/image 200/mock=true; feedback 201/storage=memory; invalid text 400/INVALID_REQUEST |
| Dọn môi trường | 0 containers/volumes của project còn lại; worktree tạm đã remove, dirty=false trước/sau; không prune chung |

Lệnh regression chạy từ repo root của checkout sạch, bằng venv backend hiện có
của máy; không cài dependencies mới:

```powershell
rtk proxy <python-venv-backend> -X utf8 -B -m pytest -c backend/pytest.ini evaluation/tests backend/tests/unit/test_issue114_frozen_config.py backend/tests/unit/test_rrf.py backend/tests/unit/test_w7_e2e_audit.py -q -p no:cacheprovider
```

Dựng/smoke dùng nguyên Compose và `pwsh -NoProfile -File
scripts/verify_docker_stack.ps1 -ProjectName <project-riêng>`, initial/repeat theo
phần tái lập ở trên. Runtime: PowerShell 7.6.9, Docker Engine 29.8.2, Compose
5.6.0. Không sửa script/verifier/Compose để vượt kiểm tra.

Warm p50/p95 tính lại từ raw: text **1579.2682/1897.4766 ms** (126 samples),
image **254.4324/320.7342 ms** (36 samples). Cold first-call p50/p95: text
**1938.1063/2055.1407 ms**, image **494.4457/522.3577 ms** (3 samples/type).
Đây là tái tính dữ liệu đã công bố, không phải latency đo lại trên máy này.
Review không truy cập original storages/weights của Khuê và không thay thế
audits tại thời điểm đo. Không gộp run1 partial vào run2 hoặc sửa artifact lịch sử.

[JSON evidence mới](issue146/clean-integration-20261202.json), SHA-256:
`03374a968327cb13be0c8131734042c1bf6148b18bf9442d1ec6388233f42f07`.
Giữ checks, source/image hashes, raw report hashes, regression và raw review;
không có .env/password, raw logs hoặc absolute worktree path. Raw JSON/logs/
JUnit nằm ngoài Git tại `data/processed/issue146/20261202-59cdf0e490/`.
Hai JSON lịch sử 28/11 và 01/12 không thay đổi.

### Gate local inputs và nghiệm thu #146

Checker `--local-inputs` trên checkout sạch dừng với:

```json
{"status":"blocked","reason":"missing_dependency:data/processed/issue89/clip-preflight-76d5d2c095b6/index-manifest.json","models_loaded":false,"benchmark_executed":false,"test_authorized":false}
```

Trên working copy chính, checker dừng sớm hơn ở raw-hash mismatch `queries.csv`
do bytes xuống dòng đã ghi trong lịch sử. Không sửa queries, pins hoặc artifacts
để vượt gate; checkout sạch LF giúp tách lỗi bytes khỏi thiếu local binding.
Không tự tải dataset/model, thay index 200 bằng index 354, hoặc dùng rebuild #135
thay binding W6. Nếu cần lượt model độc lập trên máy Quỳnh Anh, Khuê/Chi bàn giao
đúng local manifest/corpus/query images/reference storages và cache offline, rồi
chạy nguyên [runbook #150](../guides/performance-w7.md) với output mới.

| Tiêu chí #146 | Bằng chứng hiện tại |
|---|---|
| Dựng/smoke checkout sạch | Đạt ở lượt mới `dafdafd`, initial/repeat và HTTP probes; chỉ phạm vi hạ tầng/mock đã ghi |
| Benchmark tái lập, provenance/giới hạn | Đã nhận phép đo thật/runbook/raw đã nghiệm thu #150 và đối chiếu lại arithmetic/source. **Chưa chạy model độc lập tại máy này** vì thiếu local binding; giữ rõ khác biệt khi review tiêu chí, không tự tích chỉ từ fixture tests |
| Blocker có repro/ưu tiên/issue | Proxy #158 và cold-start #147/#159 có lịch sử/bằng chứng; gate local reproduction là thiếu môi trường, không phải bug sản phẩm; owner/bước tiếp trong readiness |
| Checklist W8 CI/review/demo | Đã lập tại [readiness](../release/w7-integration-readiness.md); các gate release giữ chưa tích |

Phần tài liệu và kiểm tra tích hợp khả dụng của #146 đã cập nhật xong; không còn
ghi #149/#150/#151 là đầu vào chưa bàn giao. Nhờ Khuê review #154, gồm cách chấp
nhận bằng chứng tái lập #150 cho tiêu chí #146. Không tự đóng issue, chuyển Draft,
hoặc coi checks/approval của các PR đầu vào là CI/review của HEAD mới #154.
Nếu yêu cầu model rerun độc lập trên máy này, giữ gate đó mở đến khi đủ inputs.
Chưa mở release PR, merge develop → main hoặc tạo tag.
