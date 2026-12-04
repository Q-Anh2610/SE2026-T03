# Connected — DESIGN.md

Phỏng theo bản phân tích phong cách "Supabase" trong
[VoltAgent/awesome-design-md](https://github.com/VoltAgent/awesome-design-md) (MIT);
không phải tài liệu chính thức của Supabase. Token thật nằm ở `src/app/styles.css`.

## Màu

| Token | Sáng | Tối | Dùng cho |
|---|---|---|---|
| `--page` / `--surface` | `#f2f5f3` / `#ffffff` | `#1a1d1c` / `#252928` | nền trang / header, thẻ |
| `--band` → `--band-fade` | `#d8f3e6` → `#eaf8f1` | `#17352a` → `#1c2a25` | dải đầu trang, kèm lưới 40px |
| `--footer` | `#171717` | `#111312` | chân trang |
| `--ink` / `--muted` | `#171717` / `#5c5c5c` | `#ededed` / `#b0b0b0` | chữ chính / phụ |
| `--line` | `#dfdfdf` | `#383838` | viền 1px |
| `--accent` / `--accent-hover` | `#3ecf8e` / `#24b47e` | như sáng | nền nút chính; chữ trên đó luôn `#171717` |
| `--accent-strong` | `#11744e` | `#5ddca4` | chữ xanh, viền focus/đang chọn (đủ tương phản) |
| `--accent-soft` | `#e3f8ee` | `#1d3a2d` | nền mục đang chọn |

## Quy tắc

- Xanh ngọc là màu nhấn duy nhất. Nền đặc chỉ cho hành động chính (tìm, áp dụng); nút lặp lại trên thẻ dùng viền.
- Không dùng `--accent` làm màu chữ trên nền trắng.
- Bo góc: nút và ô nhập `6px`, khối và ảnh `12px`; chỉ nhãn nhỏ được bo tròn hẳn.
- Tiêu đề weight 500, tracking âm nhẹ. Giữ font self-hosted hiện có, không thêm Circular/Inter.
- Khoảng cách theo bội số 4/8px. Nền mặc định là sáng.
- Khác bản gốc: để trang không một màu, chia ba lớp nền (dải xanh nhạt có lưới viewport, nền xám xanh, thẻ trắng) và chân trang tối. Nội dung rộng tối đa 1920px.
