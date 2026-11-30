# Demo retrieval W8: text, image và giới hạn - #161

Owner Chi, phối hợp Duy (UI), Quỳnh Anh (source/API/DB), Khuê (stack/evidence).
**Trạng thái: kịch bản đã chuẩn bị; chưa thực hiện demo W8 mới trên máy Chi.**
Các lệnh dưới đây là hướng dẫn có điều kiện, không phải evidence đã chạy.

## Gate trước khi chạy

1. Phạm vi Chi chốt: **chỉ chạy sau khi source runtime được tích hợp vào develop**.
   #159 tại `2cd0e5a` hiện vẫn Draft/chưa merge. Merge tài liệu #162 tại 1751e61
   chưa đưa runtime vào develop; chưa chạy model/smoke/demo trên candidate. Khi
   runtime tích hợp, nhóm xác nhận source/SHA và phạm vi, ghi SHA merge/head thực
   tế; đối chiếu diff để chọn kiểm tra bị ảnh hưởng, không gán evidence giữa SHA.
2. Ghi checkout/dirty status từ output Git do người dùng chạy. Ghi OS/CPU/RAM,
   Python/packages, backend/frontend source, container image nếu dùng Docker,
   threads/offline mode, thời gian startup và thời điểm request đầu.
3. Có DB local riêng đã migrate và metadata đúng snapshot; index/model cache đã
   sẵn sàng. Không chạy `prepare_w7_e2e.py`, seed, rebuild/reindex, mở storage
   reference đang active hoặc đổi .env chỉ để chuẩn bị demo. Nếu thiếu, ghi blocker
   và phối hợp owner; không tự thay dataset200 bằng354.
4. Đối chiếu text/image manifests với model revision, dimension, preprocessing,
   source/ready checksums, count, collection/vector/index versions. Inventory
   #149 mô tả máy Khuê; không giả rằng collection đó có trên máy Chi. Ghi manifest
   của lượt demo riêng và binding được chốt; không sửa frozen config W6.
5. Text/image đều `service`, mock tắt cho lượt thật; feedback chọn nguồn riêng.
   Đọc runtime `/openapi.json`, không dùng static mock spec để suy mode. `/healthz`
   là liveness; phải đợi startup hoàn tất và xác nhận adapter/index sẵn sàng.
   Startup warmup của candidate không được ghi thành request demo đã thành công.

Tham khảo cấu hình/chạy theo [API W7](api-reproducibility-w7.md),
[text API](text-search-api.md), [image API](image-search-api.md),
[stack search](e2e-search-w7.md). Không dựng/dừng/xóa stack/volumes của người khác.
Giữ timeout UI 15 giây, retries=0; nếu thất bại giữ log/repro và Issue gốc.

## Đầu vào đã kiểm trước demo (không nạp model)

[Preflight local 30/11/2026](../evidence/issue161-demo-input-preflight-20261130.json)
ghi 200/200 preview đúng SHA-256, 200 IDs/hashes riêng biệt; source/ready manifests
khớp pins W6. Sentinel category vắng trong metadata. CLIP cache đúng revision có
config/processor/tokenizer và pytorch_model.bin; chỉ kiểm file presence, chưa đọc
weights hoặc xác nhận encoder nạp thành công. Reference storage có meta.json,
không mở Qdrant. Không chạy query hoặc benchmark và không thay binding W6.

Docker Linux engine chưa kết nối được từ công cụ và path data/runtime/issue149
không có trên máy Chi; chưa có runtime/demo stack đã xác nhận. Sau gate source,
chốt stack/index demo riêng với owner bằng artifact/manifest thật; không suy từ
việc có cache/reference storage rằng API/UI/DB đã ready. Không dùng script rebuild
W7 hoặc prepare_w7_e2e để tự tạo lại evidence đã đạt.

[Duy đã xác nhận UI trên 2cd0e5a](https://github.com/Q-Anh2610/SE2026-T03/pull/159#issuecomment-7278034570)
cho text/image-first, desktop/mobile, phân trang và Phù hợp. Chỉ còn phạm vi UI
Không phù hợp chưa kiểm và formal review chờ Ready. Đây là evidence Duy, không
phải demo W8 của Chi; không yêu cầu lặp lại nguyên bộ đó để có cùng bằng chứng.

## Kịch bản trình bày khoảng 5 phút

| Bước | Thao tác | Kiểm tra và cách giải thích |
|---|---|---|
| Nhận diện bản chạy | Hiện SHA/phạm vi và bảng versions của lượt demo | Phân biệt CLIP API với CLIP+E5/RRF evaluation; giới thiệu snapshot/index thực tế |
| Text | Tự viết prompt minh họa tiếng Anh, ví dụ `a blue chair with wooden legs for a reading corner`; không lấy từ held-out hoặc dò expected IDs | Kết quả thật `mock=false`, nguồn `clip_text_to_preview`, cosine; IDs duy nhất, thứ tự và versions hợp lệ; quan sát relevance, không cam kết asset đầu cố định |
| Image | Chọn ảnh JPEG/PNG đã xác minh nguồn/license, thuộc gói demo được owner chốt; ghi SHA bytes trước upload | Nguồn `clip_image_to_preview`, query ref khớp SHA, versions đúng; mô tả màu/hình dáng preview, không gọi là hiểu mesh. Nếu dùng preview indexed thì ghi rõ same-input smoke |
| Filters/detail | Dùng metadata thực tế để lọc, xem detail, quay lại và phân trang | Filters AND trước ranking; license/format/face_count là metadata, không do encoder đoán. Phối hợp Duy để trình diễn UI |
| Giới hạn/empty | Với source200 đã kiểm, API filter category `__issue161_no_such_category__` không có match; trên UI dùng tổ hợp không có match nếu UI hỗ trợ | HTTP 200, `results=[]`, total=0, versions vẫn đúng. Ghi đây là empty do filter, không phải model tự nhận biết query ngoài miền; 503/timeout là lỗi riêng |

Prompt minh họa được viết cho demo, không dùng để tối ưu model/k/weights hoặc
đặt tolerance/expected ranking. Không xem 42 text/12 image held-out để chọn ví dụ
đẹp hoặc loại ví dụ xấu. Nếu kết quả chưa phù hợp, ghi giới hạn, không đổi config.

## Lệnh quan sát API bằng Git Bash (chỉ sau gate)

Các lệnh chỉ gửi search tới tiến trình **đã được xác nhận**; HTTP search có ghi
search event vào DB demo. Đây không phải thao tác chỉ đọc DB và không được trỏ
vào môi trường dùng chung khi chưa chốt phạm vi. Chúng không chạy trong lượt chuẩn
bị tài liệu. Người dùng đặt ba biến bằng giá trị thật trước khi thực hiện:

- `API`: origin backend/qua proxy đã kiểm (ví dụ `http://127.0.0.1:8000`).
- `DEMO_IMAGE`: path ảnh hợp lệ đã có; giữ provenance/license và SHA.
- `EVIDENCE`: thư mục mới ngoài repo chứa evidence local, không ghi đè lượt cũ.

```bash
: "${API:?Đặt origin của stack demo đã xác nhận}"
: "${DEMO_IMAGE:?Đặt đường dẫn ảnh demo đã có}"
: "${EVIDENCE:?Đặt thư mục evidence mới ngoài repo}"
mkdir "$EVIDENCE"
sha256sum "$DEMO_IMAGE" > "$EVIDENCE/image.sha256"
curl --fail-with-body --silent --show-error --max-time 15 -D "$EVIDENCE/text.headers" -o "$EVIDENCE/text.json" -H 'Content-Type: application/json' --data '{"query":"a blue chair with wooden legs for a reading corner","filters":{},"page":1,"limit":6}' "$API/api/v1/search/text"
curl --fail-with-body --silent --show-error --max-time 15 -D "$EVIDENCE/image.headers" -o "$EVIDENCE/image.json" -F "image=@$DEMO_IMAGE" -F 'filters={}' -F 'page=1' -F 'limit=6' "$API/api/v1/search/image"
curl --fail-with-body --silent --show-error --max-time 15 -D "$EVIDENCE/empty.headers" -o "$EVIDENCE/empty.json" -H 'Content-Type: application/json' --data '{"query":"a blue chair with wooden legs for a reading corner","filters":{"category":"__issue161_no_such_category__"},"page":1,"limit":6}' "$API/api/v1/search/text"
```

Sentinel category đã được kiểm vắng trong source200 có SHA ghi ở inventory W8;
phải kiểm lại nếu manifest demo đổi. Các request trên chạy tuần tự trong một
process đã sẵn sàng, không phải các ca cold text-first/image-first sau restart
riêng; không gán nhãn đó cho chúng. Curl không thay bằng chứng UI desktop/mobile.
Nếu timeout/lỗi HTTP, giữ exit code và headers/body đã có; không retry âm thầm.

## Ghi bằng chứng sau thực hiện

Lập một record mới cho từng lượt, gồm thời gian UTC+7, người chạy, SHA/dirty,
mode/môi trường, manifest paths+hashes, versions và count/fingerprint trước/sau
nếu có audit phù hợp; text hoặc image SHA, filters, HTTP status, curl exit code,
UI desktop/mobile nếu thực hiện, X-Request-ID, search_event_id, result IDs và
quan sát hạn chế. Không chỉ ghi `passed` mà thiếu checks và phạm vi.

Trên candidate có instrumentation, nối X-Request-ID -> request.completed -> event;
đọc API/retrieval phases cùng request, không cộng spans lồng nhau. HTTP 200 chưa
đủ chứng minh UI nhận thành công hoặc durable persistence; audit event/receipt
qua kết nối mới READ ONLY do owner thực hiện là bước riêng.

| Bằng chứng W8 mới | Trạng thái hiện tại |
|---|---|
| Text thật trên source/index demo cuối | Chưa chạy |
| Image thật, provenance/license/hash ảnh | Chưa chọn ảnh và chưa chạy |
| Empty/giới hạn qua API hoặc UI, ghi đúng lớp | Chưa chạy |
| UI desktop/mobile và phạm vi feedback trên SHA mới | Duy đã xác nhận 2cd0e5a cho text/image, phân trang, Phù hợp; Không phù hợp chưa kiểm, formal review chờ Ready |
| Persistence audit và index trước/sau của demo mới | Chưa chạy; không lấy audit lịch sử làm lượt mới |

Không upload env/credentials, raw request ảnh, model/cache/index storage hoặc trace
lớn. Chỉ bổ sung summary gọn và hash của evidence đã kiểm. Liên kết kết quả vào
[trạng thái W8](../evidence/issue161-w8-status.md); chưa có đủ bằng chứng thì giữ
acceptance criterion demo #161 chưa tích.
