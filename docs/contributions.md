# Đóng góp thực tế

Chỉ ghi phần có bằng chứng; tài liệu này không xác nhận đóng góp của các thành
viên chưa được tổng hợp. Local tests, CI, review và merge là các bước riêng.

| Tuần | Thành viên | Issue/PR | Kết quả + kiểm thử | Review/hỗ trợ | Blocker/tải tuần tới |
|---|---|---|---|---|---|
| W8 | Lê Thị Linh Chi (@LLC536) | [#161](https://github.com/Q-Anh2610/SE2026-T03/issues/161); [PR #162](https://github.com/Q-Anh2610/SE2026-T03/pull/162), head `e45aad9`, đã được Quỳnh Anh Approve và merge vào develop tại `1751e61`; phần demo tiếp tục ở #161 | [Bảng retrieval/model/index](guides/issue161-w8-retrieval-handoff.md), [tổng kết](evaluation/issue161-retrieval-summary.md), [demo guide](guides/issue161-search-demo.md), [status/inventory](evidence/issue161-w8-status.md). Verifier frozen config/local inputs đạt; 301 fixture tests passed trên nền fb9d0b2, 0 failed/errors/skipped; chưa smoke model/demo W8 | Kế thừa [review encoder/search của Chi](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7258268126) và [Quỳnh Anh tiếp nhận](https://github.com/Q-Anh2610/SE2026-T03/issues/149#issuecomment-7275685643); ghi nhận [Duy kiểm UI đúng SHA 2cd0e5a](https://github.com/Q-Anh2610/SE2026-T03/pull/159#issuecomment-7278034570), không tự nhận các lượt runtime của Khuê/Duy | PR tài liệu đã merge, 6/6 check runs trên head thành công; chờ source runtime được tích hợp vào develop, source/index demo cuối và demo thực tế; UI Không phù hợp còn thiếu, formal review #159 chờ Ready; không nhận thay release nhóm |

Các kết quả W6/W7 và timing được liên kết làm căn cứ kế thừa trong #161, không
tính như lượt chạy/PR mới của W8. [Review #162](https://github.com/Q-Anh2610/SE2026-T03/pull/162#pullrequestreview-6113903954) và [merge commit](https://github.com/Q-Anh2610/SE2026-T03/commit/1751e6193bb1b6b5abbdb6391fb11bf640b1969e) xác nhận bàn giao tài liệu.
Kiểm đầu vào demo mới: [200 preview/hash và giới hạn readiness](evidence/issue161-demo-input-preflight-20261130.json); chưa chạy model hoặc demo, chưa đánh dấu cả M7/release hoàn tất.
