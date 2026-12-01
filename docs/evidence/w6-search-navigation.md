# W6 và W7 — Giao diện tìm kiếm của Nguyễn Văn Duy

Ngày kiểm tra 24/11/2026. Nhánh `fix/w6-search-navigation`, nền `develop`
tại `7becbde`.

| Tình huống | Hành vi đã kiểm tra |
| --- | --- |
| Bấm liên kết đến vùng tìm kiếm khi đã có kết quả | Giữ kết quả và bản nháp chưa gửi. Không gọi lại tìm kiếm. |
| Back/Forward giữa các địa chỉ chỉ khác anchor | Giữ kết quả và bản nháp. Thay đổi tham số tìm kiếm vẫn khôi phục trạng thái theo URL. |
| Bấm liên kết về tìm kiếm từ trang chi tiết | Đóng trang chi tiết và giữ danh sách kết quả. |
| Xóa tìm kiếm và bộ lọc từ trạng thái rỗng | Xóa giá trị bộ lọc, đóng vùng lọc và đưa focus về ô tìm kiếm. |

## Kiểm tra local

Từ `frontend/`:

- `npm run test`: 604 test đạt trên 26 file.
- `npm run typecheck`: đạt.
- `npm run test:e2e`: build đạt và 48 test Playwright đạt.
- `git diff --check`: đạt.

Component tests kiểm tra trạng thái và số lần gọi client. Playwright kiểm tra
liên kết và lịch sử trình duyệt trên desktop và mobile bằng dữ liệu fixture.
Hồ sơ này ghi kết quả kiểm tra kỹ thuật tại máy. Phản hồi user testing và
nghiệm thu của nhóm cần có bằng chứng riêng.

## Kiểm chứng lại W6 và bổ sung W7

Ngày 27/11/2026. Đối chiếu frontend của nền `7becbde` với
`origin/develop` tại `3a0e601`, hai phiên bản trùng nhau trong `frontend/`.

| Phạm vi | Kết quả |
| --- | --- |
| W6 điều hướng | Component test kiểm tra bản nháp, dữ liệu đã nhận và số lần gọi client. E2E kiểm tra anchor và Back/Forward. |
| W7 bàn phím | Nhấn Tab rồi Enter trên liên kết bỏ qua điều hướng đưa focus vào nội dung chính và giữ route tìm ảnh. Tab tiếp theo đưa focus đến ô chọn tệp với viền focus hiển thị. |
| W7 màn hình hẹp | Kết quả text và biểu mẫu bộ lọc ảnh ở 320 CSS px vừa chiều rộng viewport. |
| W7 tài liệu UI | [Hướng dẫn frontend](../../frontend/README.md#điều-hướng-bằng-bàn-phím-và-màn-hình-hẹp). |

Từ `frontend/`, `npm run lint` đạt. `npm run test:coverage` chạy 605/605 test
trên 26 file và đạt ngưỡng 95% cho từng file. `npm run test:e2e` build
thành công và chạy 52/52 test trên Chrome với fixture và HTTP giả lập.

## Kiểm tra bổ sung trên Chrome và Orca

- **W6:** Chạy luồng fixture trên Chrome 157 ở viewport 390 và 1280 CSS px.
  Tìm `glb` trả 6 kết quả. Chọn danh mục **Nội thất** còn 3. Sau khi mở chi
  tiết và quay lại, danh mục và thứ tự 3 kết quả được giữ. Sau khi nhập bản
  nháp chưa gửi, liên kết **Khám phá asset** và Back/Forward giữ kết quả,
  danh mục và bản nháp. Đây là kiểm tra kỹ thuật tự động. Chưa có phản hồi
  từ phiên thử với người dùng.
- **W7:** Chạy Chrome 157 có cửa sổ trên Fedora Wayland với Orca 51.1.
  Tab đầu tiên đọc “Đến nội dung chính”. Enter chuyển focus vào `main`
  trên trang tìm ảnh. Tab tiếp theo đọc nhãn ô chọn JPEG/PNG và giới hạn
  ảnh. Khi gửi PNG thử nghiệm, nhật ký Speech Dispatcher xác nhận Orca
  đọc “Đang tìm ảnh…” rồi đọc lỗi dịch vụ với HTTP 503 giả lập.
  Vùng thông báo trạng thái được giữ trong DOM và đặt ngoài vùng
  `aria-busy` để Orca đọc được cập nhật trong lúc tải.

## Chạy lại trước khi tạo PR

Ngày 28/11/2026, từ `frontend/`:

- `npm run lint`: đạt.
- `npm run typecheck`: đạt.
- `npm run test:coverage`: 605/605 tests trên 26 file; coverage statements
  99.24%, branches 98.49%, functions 99.22%, lines 99.88%.
- `npm run test:e2e`: build đạt và 52/52 Playwright tests đạt.
- Playwright dùng fixture/HTTP giả lập; đây không phải kiểm chứng tích hợp
  API/DB/index thật hoặc phiên thử với người dùng.

## Kiểm tra sau khi đồng bộ `develop` — 01/12/2026

Nhánh `fix/151-search-navigation` được đồng bộ với `origin/develop` tại
`39e3f885bd428620f92104b79f9858b10d84d524`; commit đồng bộ là `78bf273`.
Từ `frontend/` trên nội dung sau đồng bộ:

- `npm run lint`: đạt.
- `npm run typecheck`: đạt.
- `npm run test:coverage`: **605/605 tests**, 26 files; statements 99.24%,
  branches 98.49%, functions 99.22%, lines 99.88%.
- `npm run test:e2e`: production build đạt và **52/52 Playwright tests** đạt
  trong 35.3 giây, 2 workers, desktop/mobile.
- `git diff --check` và `git diff --cached --check`: đạt khi giải quyết xung
  đột đồng bộ; không còn unmerged paths.

Playwright dùng fixture và HTTP giả lập. Đây là kiểm tra kỹ thuật do Duy chạy,
không phải phiên user testing với người tham gia thật. Tiêu chí user testing
trong Issue #151 vẫn chưa có bằng chứng và cần để chưa tích; PR #155 tiếp tục
Draft cho đến khi có phản hồi người dùng và review/tích hợp theo quy trình.

## Walkthrough bổ sung của Codex — 01/12/2026

Chạy một lượt UI riêng trên app mock `http://127.0.0.1:5193/` bằng Chrome
157.0.8103.78 ở 1280×900 và 390×844 CSS px:

- Tìm `glb`: 6 kết quả; lọc danh mục **Nội thất**: còn 3.
- Mở chi tiết asset đầu tiên rồi quay lại: giữ đúng 3 kết quả, thứ tự và bộ lọc.
- Nhập bản nháp `bản nháp chưa gửi`, dùng liên kết **Khám phá asset** rồi Back/Forward:
  bản nháp và cả 3 kết quả vẫn còn.
- Không có lỗi JavaScript ở cả hai viewport.

Đây là walkthrough tự chạy bằng Playwright của Codex trên dữ liệu mock. Nó xác
nhận thêm hành vi kỹ thuật nhưng **không phải** phiên user testing với người
tham gia thật và không thay thế tiêu chí đầu tiên của Issue #151.

## Phản hồi bộ lọc duyệt thư viện — 01/12/2026

Duy gửi ảnh tại `?mode=browse&filters_open=1&filter_category=Nội+Thất`. Ảnh cho
thấy danh mục `Nội Thất` đang điền vào form, danh sách `0 / 0`, và empty state
đang gợi ý “Thử mô tả ngắn hơn” dù trang ở chế độ duyệt không có truy vấn.

Codex tái hiện trên mock với Chrome 157: `Nội Thất` (hoa `T`) trả 0 asset;
`Nội thất` (thường `t`, đúng giá trị fixture) trả 3. Bộ lọc dùng exact match
metadata. Đã sửa UI để mô tả category nêu rõ phân biệt hoa/thường, được liên kết
bằng `aria-describedby`; empty state duyệt thư viện giờ hướng dẫn kiểm tra hoặc
đặt lại bộ lọc. Ảnh đầu tiên chưa xác nhận các bước mở chi tiết/quay lại,
bản nháp/Back-Forward hoặc trình duyệt; các ảnh bổ sung và xác nhận Back sau đó
được ghi ở cuối mục này.

Sau sửa, kiểm tra trên app mock ở Chrome 157, 1440×900: route `Nội Thất` vẫn
hiển thị `0 / 0`, helper nêu chính xác quy tắc khớp, và empty state đưa đúng
hướng dẫn cho chế độ duyệt. `npm run lint`, `npm run typecheck`, component test
`SearchPage.test.tsx` (36/36), coverage (606/606, 26 files) và Playwright E2E
(52/52, desktop/mobile) đạt. E2E dùng config tạm để tái sử dụng server 5193 mà
Duy đang mở; file config tạm đã xóa sau khi chạy. Coverage: statements 99.24%,
branches 98.50%, functions 99.22%, lines 99.88%.

### Ảnh user test bổ sung

Duy gửi thêm ba ảnh sau khi dùng đúng casing `Nội thất`:

- Tìm `ghế` với `filter_category=Nội+thất`: 2/2 kết quả.
- Chi tiết `Ghế gỗ đơn giản` (`mock-chair-01`) hiển thị cùng query/filter trong URL.
- Danh sách tìm `glb`: 3/3 kết quả; URL vẫn giữ `filter_category=Nội+thất`.

Các ảnh cho thấy tìm kiếm, bộ lọc exact-case, trang chi tiết và danh sách sau
đó. Duy xác nhận thêm: sau khi tìm `glb`, gửi truy vấn khác rồi bấm **Back** của
trình duyệt thì kết quả `glb` được khôi phục. Đây là user test thật cho luồng
tìm kiếm/bộ lọc/chi tiết và điều hướng quay lại. Giao diện trình duyệt được
nhận diện là Vivaldi theo thanh tab/sidebar (nhận diện qua ảnh; version không
hiển thị). Finding `Nội Thất`/`Nội thất` đã được xử lý bằng helper exact-match
và hướng dẫn empty state. Bản nháp chưa gửi qua **Khám phá asset**/Back/Forward
được xác minh bằng E2E của Codex, không phải user feedback.

## Kiểm tra sau khi đồng bộ `develop` mới nhất — 01/12/2026

Nhánh được merge `origin/develop` tại `5dd0918`; merge commit là `c97f539`.
Sau đồng bộ, từ `frontend/`:

- `npm run lint`: đạt.
- `npm run typecheck`: đạt.
- `npm run test:coverage`: **606/606 tests**, 26 files; statements 99.24%,
  branches 98.50%, functions 99.22%, lines 99.88%.
- `npm run build`: đạt.
- `npx playwright test --config playwright.review.config.ts`: **52/52 tests**
  đạt trong 38.4 giây, 2 workers, mock desktop/mobile và API desktop/mobile.
  Config tạm chỉ bật `reuseExistingServer` cho Vite tại cổng 5193 đang chạy từ
  chính worktree này; Playwright khởi chạy các server còn lại. Config đã xóa
  sau khi chạy.
- `git diff --check` và `git diff --cached --check`: đạt.

Các E2E này dùng fixtures/HTTP giả lập; không thay cho user testing hoặc
kiểm chứng semantic model/index thật. CI trên merge commit sẽ được theo dõi riêng
trên PR #155.
