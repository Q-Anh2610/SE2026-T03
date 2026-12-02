# W7/M6 — Tích hợp và chuẩn bị phát hành W8 (#146)

Cập nhật **02/12/2026**: đã tiếp nhận các bàn giao W7 và ghép develop
`dafdafdf6d1c42e7b7fffb96a28ceefdace38eff` vào nhánh
`chore/146-release-integration-readiness` của PR #154, không có conflict.
Kết quả mới ở [báo cáo #146](../evidence/issue146-integration-readiness.md).
Các lượt 28/11 và 01/12 giữ nguyên như lịch sử, không gán phép đo cũ cho SHA mới.
PR này chuẩn bị tích hợp vào develop; release PR, main và tag thuộc W8.

## Đầu vào đã tiếp nhận

| Phần / phụ trách | Issue / PR / tài liệu | Trạng thái và phạm vi |
|---|---|---|
| API docs — Quỳnh Anh | [#145](https://github.com/Q-Anh2610/SE2026-T03/issues/145), [#153](https://github.com/Q-Anh2610/SE2026-T03/pull/153), [guide](../guides/api-reproducibility-w7.md) | Đã đóng/merge; Duy review client, Khuê review setup/bằng chứng |
| Dữ liệu — Huyền | [#142](https://github.com/Q-Anh2610/SE2026-T03/issues/142), [#143](https://github.com/Q-Anh2610/SE2026-T03/pull/143) | Đã đóng/merge; sample có provenance/attribution, không thay candidate 200 |
| Index/search — Chi | [#135](https://github.com/Q-Anh2610/SE2026-T03/issues/135), [#144](https://github.com/Q-Anh2610/SE2026-T03/pull/144), [guide](../guides/issue135-w7-rebuild.md) | Đã đóng/merge, Khuê tái lập độc lập. Rebuild này không thay binding W6 của benchmark #150 |
| Docker — Khuê | [#148](https://github.com/Q-Anh2610/SE2026-T03/issues/148), [#152](https://github.com/Q-Anh2610/SE2026-T03/pull/152), [runbook](../guides/docker-clean-setup-w7.md) | Đã đóng/merge; kiểm hạ tầng tách khỏi semantic/E2E |
| API/runtime — Quỳnh Anh, Chi/Khuê/Duy phối hợp | [#147](https://github.com/Q-Anh2610/SE2026-T03/issues/147), [#159](https://github.com/Q-Anh2610/SE2026-T03/pull/159) | Đã đóng/merge tại `0a61806`; chứa lifecycle/warm-up và timing retrieval. Không merge chồng bản sửa #160 |
| E2E — Khuê, Duy/Chi/Quỳnh Anh review | [#149](https://github.com/Q-Anh2610/SE2026-T03/issues/149), [#156](https://github.com/Q-Anh2610/SE2026-T03/pull/156), [#164](https://github.com/Q-Anh2610/SE2026-T03/pull/164), [report](../evidence/issue149-negative-feedback-ui.md) | #149 đã đóng; #164 merge tại `281f50b`. UI âm 4/4, full 20/20 và audit READ ONLY đạt trên runtime `2cd0e5a`; không gọi là lượt chạy mới trên develop |
| Hiệu năng — Khuê, Chi/Quỳnh Anh review | [#150](https://github.com/Q-Anh2610/SE2026-T03/issues/150), [#165](https://github.com/Q-Anh2610/SE2026-T03/pull/165), [report](../evaluation/issue150-w7-performance.md) | Đã đóng/merge tại `5dd0918`; 178/178 service calls, có raw/provenance/protocol và giới hạn. Không phải benchmark HTTP/UI |
| UI — Duy, Khuê/Chi review | [#151](https://github.com/Q-Anh2610/SE2026-T03/issues/151), [#155](https://github.com/Q-Anh2610/SE2026-T03/pull/155), [evidence](../evidence/w6-search-navigation.md) | Đã đóng/merge tại `dafdafd`; có user testing thật, sửa filter category đúng hoa/thường và navigation. 606 component tests + 52 Playwright fixture tests thuộc bàn giao của Duy |

E2E #149 kiểm UI/API/PostgreSQL/Qdrant thật trên runtime đã ghi; benchmark #150
kiểm service CPU/local Qdrant; UI #151 có user testing và kiểm kỹ thuật riêng.
Không cộng các suite hoặc dùng fixture thay bằng chứng model thật.

## Benchmark khóa và cách tái lập

- Config `w6-clip-e5-rrf-k20-candidate200-v1`, raw SHA-256
  `1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5`.
- Snapshot `home-interior-clear-200-v3`, **200 candidates**, source SHA-256
  `9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd`.
- Protocol v1 SHA-256
  `6425907e03d67b5481df3f6477eef57b82ea15f48a5d7080e74395e3998e2e36`.
- CLIP index `issue89-clip-preflight-76d5d2c095b6`; E5 index
  `issue91-e5-metadata-1588f4dc33fbe62609d8`; revisions/preprocessing theo freeze.
- Khuê đo run2 trên base `281f50b`, **dirty=true trước commit công bố**;
  commit công bố `9ed2283`, HEAD #165 `46aecf9`. Không gán phép đo cho SHA merge.
- 6 cold calls (6 fresh processes), 10 warm-up, 162 measured warm calls,
  0 lỗi. Warm text CLIP+E5/RRF: p50/p95 **1579.2682/1897.4766 ms**;
  image CLIP: **254.4324/320.7342 ms**. Đây là số đo của Khuê.
- CPU/Qdrant local, concurrency=1; không gồm HTTP/nginx/DB events/UI.
  HTTP API vẫn baseline CLIP, không gọi API là RRF hoặc suy SLA/tải concurrent.

Tái lập theo [runbook #150](../guides/performance-w7.md): cần cache model offline,
local manifests/corpus/query images và hai reference storages **đúng bindings**.
Không thay bằng index 354 hoặc rebuild #135 để vượt gate; không sửa frozen hashes.

```powershell
rtk proxy backend/.venv/Scripts/python.exe -B scripts/verify_issue114_frozen_config.py --repo . --expected-sha256 1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5 --local-inputs
rtk proxy backend/.venv/Scripts/python.exe -B -m pytest -c backend/pytest.ini evaluation/tests backend/tests/unit/test_issue114_frozen_config.py backend/tests/unit/test_rrf.py -q -p no:cacheprovider
rtk proxy backend/.venv/Scripts/python.exe -B scripts/run_issue150_performance.py --output evaluation/results/issue150-w7-reproduction-new --work-root data/runtime/issue150/work --acknowledge-frozen-benchmark
```

Dùng tên output mới mỗi lượt; dừng nếu checker không đạt. Byte policy theo
`.gitattributes` và runbook. Raw bytes khác không được gọi là hash khớp chỉ vì
nội dung khớp sau đối chiếu xuống dòng trong bộ nhớ. Không normalize artifact lịch sử.
Tests fixture và tính lại raw report không thay thế chạy model thật.

## Phần chuẩn bị #146

- [x] Đối chiếu owner, đầu vào #142/#135/#148/#145/#147 và PR đã merge.
- [x] Tiếp nhận E2E #149, benchmark #150 và UI/user testing #151, ghi source/giới hạn.
- [x] Ghép develop sau bàn giao vào đúng nhánh #154, giữ runtime của develop.
- [x] Cung cấp lệnh tái lập/prerequisite và raw/provenance benchmark đã nghiệm thu.
- [x] Giữ repro/bằng chứng lỗi cũ, phân biệt vấn đề đã sửa và rủi ro cần theo dõi.
- [x] Lập checklist W8 với CI/review/demo và quyền phát hành riêng.

Kiểm chứng local mới được ghi trong [báo cáo](../evidence/issue146-integration-readiness.md).
Máy này thiếu manifest CLIP đúng binding; chưa chạy lại model benchmark.
Việc tiếp nhận báo cáo #150 đã nghiệm thu không tự xác nhận một lượt model mới
trên máy Quỳnh Anh. Khuê review readiness #154 và phạm vi tiêu chí tái lập trước
khi cập nhật checklist/đóng #146; CI/approval của HEAD mới vẫn là bước riêng.

## Blocker và giới hạn cần theo dõi

| Điểm | Repro / bằng chứng và ưu tiên | Owner / bước tiếp |
|---|---|---|
| Proxy OpenAPI — đã sửa | Lượt 28/11 trả HTML cho `/openapi.json`; [#158](https://github.com/Q-Anh2610/SE2026-T03/pull/158) đã sửa. Smoke mới kiểm JSON bằng backend spec | Quỳnh Anh/Khuê; không ghi thành blocker còn mở |
| Cold-start — đã tích hợp, còn giới hạn | #147/#159 đóng/merge; giữ lỗi `0210600` và [review timing của Chi](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7258268126). Một lượt đạt không chứng minh root cause/SLA mọi máy | Quỳnh Anh/Chi/Khuê nếu tái hiện; giữ timeout/retry/provenance thực tế |
| Local reproduction — gate môi trường | Checkout sạch thiếu `data/processed/issue89/clip-preflight-76d5d2c095b6/index-manifest.json`; checker dừng trước khi nạp model. Đây không phải lỗi sản phẩm | Quỳnh Anh/Khuê bàn giao đúng cache/manifests/storage nếu cần chạy model độc lập; không tải/rebuild tự động |
| Phạm vi benchmark | #150 service-only, RRF text khác API baseline; n=3 cold/type, p95=max, OS cache/background load không kiểm soát | Khuê/Chi; đo HTTP hoặc máy khác cần protocol/report riêng |
| Release candidate W8 | Chưa chọn commit release hoặc có CI/review/demo của candidate W8 | Quỳnh Anh/Khuê và cả nhóm chốt trong W8; không tự phát hành từ #146 |

## Checklist readiness W8 — xác nhận trong nhiệm vụ phát hành

Đối chiếu trigger/check names, ruleset thực tế và cách xác minh đúng SHA theo
[runbook CI release W8 — #168](../guides/release-ci-w8.md).

- [ ] Chọn commit develop dự kiến phát hành, ghi các PR đã tích hợp.
- [ ] Đối chiếu bàn giao W7 với đúng candidate, kiểm lại phần bị ảnh hưởng.
- [ ] Thành viên khác tác giả dựng/smoke trên checkout/môi trường sạch, ghi cache/mức cô lập.
- [ ] UI text/image/filters/detail/feedback đạt trên stack thật ở cấu hình công bố.
- [ ] Proxy OpenAPI và lỗi chặn luồng demo chính được kiểm trên candidate.
- [ ] Benchmark tái lập có hashes/config/index/model/dataset và giới hạn; không tune theo test.
- [ ] Blocker ưu tiên cao đã xử lý; việc hoãn có owner/lý do/ảnh hưởng cụ thể.
- [ ] CI/required checks đạt trên HEAD mới, review khác tác giả, xử lý trao đổi chặn.
- [ ] API/setup, SRS/architecture và đóng góp W8 khớp phạm vi đã làm.
- [ ] Cả 5 thành viên hiểu và demo phần mình, nêu giới hạn thực tế.
- [ ] Khi được giao riêng: Quỳnh Anh/Khuê điều phối PR develop → main, người khác review,
  merge commit theo [quy trình nhánh](../BRANCHING.md).
- [ ] Sau release được giao: kiểm thử main và tag `v1.0.0` theo ROADMAP W8.

Các ô W8 không tự tích từ việc nhận bàn giao W7 hoặc smoke mock của #146.
