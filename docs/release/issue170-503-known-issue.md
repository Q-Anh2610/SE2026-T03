# Known issue 503: chấp nhận tồn đọng có điều kiện — #170/#174

## Trạng thái hiện hành — 16/12/2026

[v1.0.0 đã phát hành](v1.0.0.md) ngày 11/12 tại `6838392` và vẫn giữ giới hạn
503 của bản gốc. Sau phát hành, #191/#192 đưa bản vá count retry lên main
`7b5e5d6`. Khuê đã [kiểm main mới](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7651037795),
Quỳnh Anh [READY API/persistence](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7654370559),
Chi [READY retrieval/model/index](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7654526559).
[Khuê đã chốt #170](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7654837892).
#174 cũng đã đóng. Không còn chờ tiếp nhận các lượt này.

Main sau #200 là `0d18ab6`, kế thừa bản vá. Tag v1.0.0 không chứa bản vá và
không bị di chuyển. Chưa có release v1.0.1 tại ngày đối chiếu.

Giữ phân biệt giữa nguyên nhân trực tiếp ReadTimeout đã tái hiện và nguyên
nhân hạ tầng gây chậm chưa được xác định. Một lần đọc lại count có giới hạn
không bảo đảm mọi lỗi 503 đã hết. Nếu xuất hiện lỗi mới, lưu bằng chứng và xử
lý đúng phần bị ảnh hưởng. Các mục bên dưới giữ quá trình điều tra theo ngày,
các câu chờ review/merge/phát hành tại mốc cũ không thay trạng thái hiện hành.

Trạng thái ngày **11/12/2026**: Quỳnh Anh đã
[chốt chấp nhận tồn đọng có điều kiện tại #170](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7618557164)
trong phạm vi bản nộp **baseline 200 đã kiểm**. Protocol hữu hạn đã kết thúc;
không yêu cầu chạy thêm để tiếp nhận bằng chứng. Quyết định này không xác nhận
nguyên nhân 503 đã được sửa hoặc cho phép tạo tag trước khi kiểm main.

## Quan sát gốc và ảnh hưởng còn lại

[Lượt kiểm main 393c54e](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7542005768)
có request `be5694f1-c506-4379-9dbf-d638755fb475` trả HTTP 503 /
`SEARCH_UNAVAILABLE` ở phase `qdrant_count` của image search. Giữ nguyên
lượt đầu 19/20, subset kiểm lại 4/4 và full kiểm lại 20/20.

Nguyên nhân và tần suất lỗi chưa xác định; tìm ảnh vẫn có thể trả 503 và
gián đoạn thao tác trước feedback. Không có kết luận mới về tải đồng thời,
xác suất lỗi, latency/SLA hoặc nguyên nhân từ snapshot CPU/RAM. Diagnostics
đã có để ghi request-ID/category/phase khi phát sinh lỗi mới.

## Protocol đã thực hiện và bằng chứng được tiếp nhận

- [Protocol được Quỳnh Anh chốt](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7613609898):
  tối đa 10 request ảnh tuần tự, giữ config/timeout/retry/assertions,
  dừng nếu gặp 5xx; không rebuild/reset index hoặc kéo dài budget.
- [Chi bàn giao](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7617085978)
  đúng **10 request, 10 HTTP 200, 0 HTTP 5xx, retries=0** trên develop
  `56fd6fd14568255a05f24081dbc20d3f748ff36e`; ảnh/filters của ca lỗi,
  `filters={}`, page=1, limit=12; đủ 10 X-Request-ID ghép completion logs.
- Audit do Chi thực hiện qua PostgreSQL mới READ ONLY xác minh 10 event mới:
  query hash, filters, versions và result IDs khớp. DB từ 200 assets/28 events/
  10 feedbacks thành **200/38/10**; không có feedback mới. Qdrant giữ 200 points.
- Giữ containers/images/volumes và collection của lượt develop trước; có
  start lại containers cũ sau khi Engine tắt, không recreate/rebuild/reset.
  Ready hash `050ebe41f3a33dec671a879b165ee3ecf68b914c20f5f1b62051a643d11143b3`.
  Đây là binding develop của Chi, **không phải collection lịch sử của ca lỗi main**.
- [Khuê đã review và tiếp nhận](https://github.com/Q-Anh2610/SE2026-T03/pull/188#issuecomment-7618428945),
  [bàn giao tại #170](https://github.com/Q-Anh2610/SE2026-T03/issues/170#issuecomment-7618470763):
  tự kiểm ZIP **66493 bytes**, SHA-256
  `8355c8e1063ab63ef06611922bd601d62ce46a240b87b4d18b897e5cf006d3ca`,
  **45/45 checksums**; 10 response–log extract–audit event nhất quán, binding
  và 7 source hashes backend khớp theo phạm vi review đã công bố.

Review của Khuê là đối chiếu archive/source, không phải kết nối lại DB máy Chi
hoặc tự thu raw logs. Lượt 10 request là HTTP image có mục tiêu, không cộng vào
UI/feedback E2E coverage hoặc thay kiểm main mới. Không tái hiện lỗi trong
budget không chứng minh đã sửa lỗi gốc; không gộp với các suite của Chi/Khuê/
Quỳnh Anh hoặc binding ready `0293c2dd…23da` của lượt local bổ sung.

## Quyết định, owner và mốc đánh giá lại

**Căn cứ chấp nhận:** các lượt chức năng và protocol hữu hạn không tái hiện
lỗi, Khuê đã tiếp nhận evidence, diagnostics đã có. Chỉ áp dụng trong phạm vi
baseline 200 và giữ rủi ro đã nêu rõ; không tuyên bố lỗi đã được sửa.

| Trách nhiệm | Owner |
|---|---|
| Theo dõi/phân tích retrieval và Qdrant khi có dấu hiệu mới | Chi — `@LLC536` |
| API/logging, tiếp nhận kết quả và quyết định phát hành | Quỳnh Anh — `@Q-Anh2610` |
| Review evidence và kiểm đúng SHA main trước tag/release | Khuê — `@doanminhkhue25` |

**Mốc đánh giá lại:** kiểm SHA main sau tích hợp diagnostics, **trước tag/release**.
Nếu 5xx tái hiện, giữ raw/request-ID/category/phase, dừng chốt nghiệm thu để
đánh giá lại; không rerun nhằm lấy pass hoặc tự mở rộng budget. Trách nhiệm
theo dõi khi tái hiện không phải một nhiệm vụ hiện tại phải chạy cho đủ checklist.

## Hoàn tất PR tài liệu và các bước phát hành còn lại

- [x] Chi hoàn thành/bàn giao protocol; Khuê tiếp nhận gói 10 request.
- [x] Quỳnh Anh chốt disposition và điều kiện theo dõi tại #170.
- [x] Quyết định, bằng chứng và giới hạn được ghi trong tài liệu PR #188.
- PR #188 có thể chuyển Ready for review; cần checks trên commit mới nhất,
  approval chính thức của thành viên khác và merge vào develop theo quy trình.
  Không chờ tag hoặc kiểm main mới để merge PR tài liệu này.
- Kiểm main mới/CI, tiếp nhận hồ sơ demo #173 và tạo tag/release trên SHA main
  được nghiệm thu vẫn thuộc phần phát hành #174. Chưa đánh dấu các bước đó đạt,
  chưa đóng #170/#174 hoặc M7 từ bản ghi này.

## Điều tra bổ sung — 12/12/2026

Đã tái hiện HTTP 503 tại qdrant_count trên runtime main 6838392 với observer
transport tạm: xác nhận `httpx.ReadTimeout` ở mốc 5 giây. Qdrant ghi count
HTTP 200 sau mốc client timeout. [Bằng chứng và bản sửa phục hồi](../evidence/issue170-count-timeout-recovery.md)
phân biệt nguyên nhân trực tiếp của lần mới với nguyên nhân hạ tầng còn chưa rõ.

Bản sửa thử thêm một lần đọc count chỉ khi gặp đúng ReadTimeout, có ghi nhận
retry; lỗi kéo dài vẫn trả 503 và không ghi event. Đây là thay đổi có chủ đích
của sản phẩm, không phải chạy lại baseline để che lỗi. Các báo cáo ngày 09–11/12
giữ nguyên lịch sử. v1.0.0 chưa chứa bản sửa; không thay tag hoặc tự coi đã
sửa toàn bộ nguyên nhân 503 từ lần kiểm này.

Kiểm local bản sửa: 1361 unit tests và 8 PostgreSQL integration tests đạt;
stack trên code ecad649 đạt 24 request ảnh có khoảng nghỉ và 20/20 semantic
E2E, kèm persistence audit. Ở mốc kiểm local trước PR #191, bản sửa chưa có
CI/review/merge/phát hành. CI/review/merge và tiếp nhận main sau đó đã hoàn tất
như mục trạng thái hiện hành, còn tag/release v1.0.0 giữ nguyên.
Độ trễ hạ tầng bên dưới vẫn chưa được xác định; count retry được kiểm có kiểm
soát, còn hai lượt runtime sau sửa không phát sinh timeout cần retry.
