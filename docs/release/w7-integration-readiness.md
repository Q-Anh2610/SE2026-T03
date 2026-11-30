# W7/M6 — Tích hợp và chuẩn bị phát hành W8 (#146)

Trạng thái ngày 01/12/2026: **đã cập nhật runtime, còn chờ benchmark và user testing**.
Snapshot develop: `0a61806cc2b2f6d8aacc8ad10f6cd91ac61d40b6`
(merge PR #159/#147). Nhánh thực hiện: `chore/146-release-integration-readiness`.
Lượt smoke 28/11 tại `213472b` được giữ như lịch sử; kiểm chứng mới ghi riêng
tại [báo cáo #146](../evidence/issue146-integration-readiness.md).
Không mở release PR, merge develop → main hoặc tạo tag trong #146.

## Đầu vào và bằng chứng đã có

| Phần | Đầu vào hiện có | Trạng thái sử dụng |
|---|---|---|
| API docs — Quỳnh Anh | [#145](https://github.com/Q-Anh2610/SE2026-T03/issues/145), [PR #153](https://github.com/Q-Anh2610/SE2026-T03/pull/153), [guide](../guides/api-reproducibility-w7.md) | Đã merge; Duy review client, Khuê review setup/bằng chứng |
| Dữ liệu — Huyền | [#142](https://github.com/Q-Anh2610/SE2026-T03/issues/142), [PR #143](https://github.com/Q-Anh2610/SE2026-T03/pull/143) | Đã đóng/merge; sample có provenance/attribution, không thay candidate 200 |
| Index/search — Chi | [#135](https://github.com/Q-Anh2610/SE2026-T03/issues/135), [PR #144](https://github.com/Q-Anh2610/SE2026-T03/pull/144), [guide](../guides/issue135-w7-rebuild.md) | Đã đóng/merge; có tái lập độc lập của Khuê. Không tự dùng rebuild làm binding benchmark mới |
| Docker — Khuê | [#148](https://github.com/Q-Anh2610/SE2026-T03/issues/148), [PR #152](https://github.com/Q-Anh2610/SE2026-T03/pull/152), [runbook](../guides/docker-clean-setup-w7.md) | Đã đóng/merge; bằng chứng hạ tầng tách khỏi semantic/E2E |
| API/runtime — Quỳnh Anh, phối hợp Chi/Khuê/Duy | [#147](https://github.com/Q-Anh2610/SE2026-T03/issues/147), [PR #159](https://github.com/Q-Anh2610/SE2026-T03/pull/159) | #147 đã đóng; #159 đã Approve/merge tại `0a61806`, chứa warm-up/lifecycle #160 và timing retrieval của Chi |
| E2E — Khuê | [#149](https://github.com/Q-Anh2610/SE2026-T03/issues/149), [#156](https://github.com/Q-Anh2610/SE2026-T03/pull/156), [bàn giao runtime](https://github.com/Q-Anh2610/SE2026-T03/pull/159#issuecomment-7257804476) | Harness #156 đã merge. Runtime `2cd0e5a`: full 16/16, text-first 1/1, image-first 1/1 và audit READ ONLY đạt; chưa gán thành lượt chạy sau merge develop |
| Feedback UI âm — Khuê, Duy review | [PR #164](https://github.com/Q-Anh2610/SE2026-T03/pull/164), [bàn giao](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7285573487) | Khuê báo 4/4 UI âm, full 20/20 và audit đạt trên runtime `2cd0e5a`; #164 còn Draft, chờ review/merge và nghiệm thu #149 |
| Hiệu năng — Khuê | [#150](https://github.com/Q-Anh2610/SE2026-T03/issues/150) | **Chờ** báo cáo cold/warm, p50/p95, cấu hình/máy và lệnh tái lập |
| UI — Duy | [#151](https://github.com/Q-Anh2610/SE2026-T03/issues/151), [PR #155](https://github.com/Q-Anh2610/SE2026-T03/pull/155), [xác nhận runtime](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7284116130) | Đã xác nhận text/image-first, desktop/mobile và Phù hợp trên `2cd0e5a`; #155 còn Draft, **chờ user testing thật và tích hợp phần UI** |

Đây là snapshot GitHub lúc rà soát; issue mở không có nghĩa chưa làm local.
Không lấy kết quả fixtures hoặc báo cáo W6 để tự tích mục E2E/hiệu năng W7.

Đầu vào evaluation phải giữ nguyên config
`w6-clip-e5-rrf-k20-candidate200-v1`, raw SHA-256
`1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5`,
snapshot `home-interior-clear-200-v3`, source SHA-256
`9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd`.
Pins/index binding chi tiết theo [protocol rebuild](../guides/issue135-w7-rebuild.md)
và [báo cáo benchmark W6](../evaluation/issue128-w6-test-benchmark.md).
HTTP API hiện tại vẫn là baseline CLIP/cosine; không gắn nhãn RRF cho smoke API.
Image Docker #148 dùng torch `2.8.0+cpu`; protocol #135 pin chuỗi `2.8.0`.
Không tự coi image hạ tầng đã đạt gate môi trường benchmark/rebuild nghiêm ngặt.

## Phần #146 làm trước và phần còn chờ

- [x] Đối chiếu đầu vào đã merge, owner và liên kết hướng dẫn/bằng chứng.
- [x] Lập bảng bàn giao và checklist W8 theo ROADMAP/quy trình Git hiện có.
- [x] Đã chạy và tổng hợp smoke hạ tầng/API mock trên checkout sạch ở
  [báo cáo #146](../evidence/issue146-integration-readiness.md); không coi đó là E2E semantic.
- [x] Nhận kết quả #149 và đối chiếu với đúng commit/cấu hình/data/index;
  phân biệt source runtime `2cd0e5a`, merge #159 và phần harness #164 còn chờ.
- [ ] Nhận kết quả #150 và kiểm khả năng tái lập theo config/snapshot đã khóa.
- [ ] Nhận PR UI #151 đã merge và kết quả user testing thực tế.
- [x] Nhận develop `0a61806` vào nhánh #154; lần merge local tự ghép được,
  giữ nguyên runtime từ develop. Chưa commit/push lần cập nhật này.
- [x] Smoke mới trên checkout sạch develop `0a61806`: config/build/up, verifier
  initial/repeat, proxy OpenAPI JSON, assets DB và search/feedback mock đạt;
  [evidence riêng](../evidence/issue146/clean-integration-20261201.json).
- [ ] Kiểm lại phần bị ảnh hưởng sau bàn giao/tích hợp #150/#151;
  không tự coi snapshot hiện tại là bản release cuối.
- [ ] Chốt readiness với Khuê; cập nhật nghiệm thu #146 theo bằng chứng mới.

Smoke hạ tầng/mode mock có thể làm ngay; chưa xác nhận toàn stack semantic,
feedback PostgreSQL qua UI hoặc benchmark chỉ từ việc containers healthy.
Các mục nghiệm thu tổng của #146 giữ chưa hoàn thành đến khi có đủ bằng chứng.

## Các điểm cần theo dõi

| Điểm | Bằng chứng/phạm vi | Owner và bước tiếp |
|---|---|---|
| Proxy runtime OpenAPI — đã xử lý | Repro lỗi ở lượt #146 ngày 28/11 giữ nguyên; bản sửa [#158](https://github.com/Q-Anh2610/SE2026-T03/pull/158) đã vào develop. #149 có feedback UI thật và audit sau sửa | Không coi đây là blocker còn mở. Smoke mới kiểm lại JSON qua backend/nginx; kết quả riêng, không sửa report lịch sử |
| Cold-start — đã tích hợp, giới hạn còn theo dõi | #159 đã merge, #147 đóng theo phạm vi các ca được kiểm chứng. Giữ lượt lỗi `0210600` và [review số đo của Chi](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7258268126) | Quỳnh Anh phối hợp Chi/Khuê nếu tái hiện; không tuyên bố instrumentation đã chứng minh root cause, ổn định mọi máy hoặc SLA |
| UI âm / nghiệm thu E2E | Khuê có 4/4 + full 20/20/audit trên runtime #159; #164 và #149 chưa nghiệm thu tổng thể | Duy review coverage/evidence; Khuê tổng hợp, Quỳnh Anh chốt theo source thực tế. Không yêu cầu lặp nguyên bộ chỉ để lặp bằng chứng đã đạt |
| Raw bytes inputs đã khóa | Checker trên checkout local dừng ở raw_hash_mismatch:queries.csv; bytes CRLF khác blob Git LF dù Git status sạch | Không sửa hash/frozen data. Dùng checkout sạch LF, kiểm raw pins trước benchmark; kết quả checker mới ghi riêng |
| Semantic Docker binding | Docker mặc định search/feedback mock; API CLIP/cosine không tự chuyển sang frozen E5/RRF | Khuê/Chi đối chiếu server collection/manifest/model cache, binding và phạm vi thật khi #149/#150 bàn giao |
| Benchmark tái lập W7 | Có harness/báo cáo W6, nhưng chưa nhận đầu ra #150 | Khuê bàn giao command/report/provenance; giữ nguyên frozen config và không tune từ test |

Không tự gán lỗi chưa tái hiện là lỗi sản phẩm đã xác nhận; không tự sửa nginx,
client, frozen config hoặc active index trong phần chuẩn bị #146 này.

## Bàn giao cần bổ sung

**Khuê — #149/#150:** #149 đã bàn giao runtime/E2E/audit; còn review/tích hợp #164
và nghiệm thu tổng thể. #150 cần command/report/provenance, số mẫu, cold/warm,
p50/p95, throughput nếu hỗ trợ và giới hạn. Ghi rõ API baseline hay frozen fusion
service. Các timings first request trong E2E không thay báo cáo benchmark #150.

**Duy — #151:** PR/merge commit, ghi nhận user testing, kết quả responsive/
accessibility và các vấn đề còn lại. #149 cần chỉ rõ UI build nào đã được kiểm.

**Chi/Huyền nếu có thay đổi đầu vào:** xác nhận pins/source/provenance và mapping
artifact trước khi dùng; không cần dựng lại phần đã nghiệm thu chỉ để đủ checklist.

**Quỳnh Anh:** cập nhật readiness sau #159, giữ bằng chứng proxy/cold-start cũ;
kiểm lại smoke phần bị ảnh hưởng, chờ #150/#151, nhờ Khuê review #154. Không tự
làm hoặc nghiệm thu thay user testing/benchmark của owner để hoàn tất checklist.

## Checklist readiness W8 — chưa phải quyền phát hành

- [ ] Chọn commit develop dự kiến phát hành; ghi rõ các PR đã tích hợp.
- [ ] Đã nhận đủ #149/#150/#151 và kiểm lại các phần bị ảnh hưởng sau merge.
- [ ] Dựng/smoke theo README trên checkout/môi trường sạch, có người khác tác giả
  kiểm chứng; ghi rõ dùng cache và mức cô lập, không gọi là máy vật lý mới nếu không có.
- [ ] UI text/image/filters/detail/feedback đạt trên stack thật ở cấu hình công bố.
- [ ] Vấn đề proxy OpenAPI đã được xử lý/kiểm chứng hoặc có quyết định phạm vi
  được nhóm chấp nhận; không bỏ qua lỗi chặn luồng demo chính.
- [ ] Benchmark tái lập có hashes/config/index/model/dataset và giới hạn rõ;
  không đổi model/params theo held-out test.
- [ ] Blocker ưu tiên cao đã xử lý; việc hoãn có owner/lý do/ảnh hưởng cụ thể.
- [ ] CI/required checks đạt trên commit mới nhất; có review và xử lý trao đổi chặn.
- [ ] Tài liệu API/setup, SRS/architecture và đóng góp W8 khớp phạm vi đã làm.
- [ ] Cả 5 thành viên hiểu và demo phần mình; ghi giới hạn hệ thống thực tế.
- [ ] Quỳnh Anh/Khuê điều phối release PR develop → main khi được giao riêng;
  reviewer khác approve, merge commit theo [quy trình nhánh](../BRANCHING.md).
- [ ] Sau release được giao: kiểm thử main và tag `v1.0.0` theo ROADMAP W8.

Nhánh nhiệm vụ của #146 chỉ mở PR vào develop. Tất cả mục W8 phía trên là việc
còn phải xác nhận trong giai đoạn phát hành, không tự tick từ smoke local #146.
