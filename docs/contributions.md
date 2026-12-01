# Đóng góp thực tế

Chỉ ghi phần có bằng chứng; local tests, CI, review và merge được theo dõi riêng.

| Tuần | Thành viên | Issue/PR | Kết quả + kiểm thử | Review/hỗ trợ | Blocker/tải tuần tới |
|---|---|---|---|---|---|
| W6–W7 | Nguyễn Văn Duy (@nvndy27) | [#151](https://github.com/Q-Anh2610/SE2026-T03/issues/151), [PR #155](https://github.com/Q-Anh2610/SE2026-T03/pull/155) | [Bằng chứng UI](evidence/w6-search-navigation.md). Sau khi đồng bộ `develop` tại `5dd0918` (merge `c97f539`): lint/typecheck/build đạt, 606/606 tests, 52/52 Playwright tests; E2E dùng fixture/HTTP giả lập. | Điều hướng, reset/focus, skip link, keyboard/screen reader cơ bản, bố cục 320 CSS px và hướng dẫn frontend được ghi trong evidence. User test xác nhận Back khôi phục truy vấn `glb`; ảnh và giới hạn browser/version được ghi rõ. | PR #155 Ready for review; chờ review độc lập, approval và merge. |
| W8 | Lê Thị Linh Chi (@LLC536) | [#161](https://github.com/Q-Anh2610/SE2026-T03/issues/161), [#162](https://github.com/Q-Anh2610/SE2026-T03/pull/162) merge 1751e61, [#163](https://github.com/Q-Anh2610/SE2026-T03/pull/163) merge b89e523; phần demo mới ở nhánh test/161-search-demo, chưa có PR tại lúc cập nhật | [Bàn giao phiên bản](guides/issue161-w8-retrieval-handoff.md), [tổng kết](evaluation/issue161-retrieval-summary.md), [demo](guides/issue161-search-demo.md), [evidence 01/12](evidence/issue161-demo-20261201.json). Trên 281f50b: 390 regression passed với fixture encoder/DB test thật; CLIP CPU offline HTTP text/image/empty 3/3 đạt, 3/3 persistence audit + log correlation, hai index copy 200 points/fingerprint giữ nguyên; 207 reference files unchanged | [Review encoder/search #149](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7258268126), [Quỳnh Anh tiếp nhận](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7275685643); [review evidence benchmark #165](https://github.com/Q-Anh2610/SE2026-T03/pull/165#issuecomment-7309904339). Ghi đúng evidence UI của Khuê/Duy qua #159/#164, không nhận là lượt Chi chạy | Runtime gate đã đạt, #147/#149 closed; còn công bố/review binding demo mới, CI/approval/merge PR mới và cập nhật #161. #150/#165, main/release do owner điều phối riêng |

301 fixture tests và verifier frozen/local inputs ngày 30/11 thuộc nền fb9d0b2;
390 regression và model HTTP demo ngày 01/12 thuộc 281f50b, không cộng thành suite.
Runner lúc đo ở ngoài checkout, user báo dirty=false; commit công bố sau không
được gán ngược cho phép đo. [Status](evidence/issue161-w8-status.md) phân biệt phần
local đã đạt với CI/review/merge mới chưa xảy ra. Không ghi cả M7/release hoàn tất.
