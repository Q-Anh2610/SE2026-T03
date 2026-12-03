# W7: đo hiệu năng cấu hình khóa — Issue #150

## Phạm vi

[Runner](../../scripts/run_issue150_performance.py) gọi nguyên
`ExperimentalFusionService.search_text` (CLIP + E5, RRF k=20, cửa sổ/cutoff 200)
và `ImageSearchService.search_image` (CLIP, candidate limit 200), filters `{}`.
Không đổi API, model, preprocessing, index, queries/qrels hoặc lựa chọn W6.
Không tính lại quality metric để chọn/tune cấu hình.

Đây là **service-call latency trên CPU và Qdrant local**, gồm encoding, audit,
retrieval/fusion; ảnh gồm đọc file và decode. Không gồm HTTP/nginx, PostgreSQL
search-event persistence, UI hoặc network Qdrant. Không dùng số này để khẳng
định HTTP demo đạt 15 giây hoặc cold-start #147 đã ổn định. Các lượt HTTP/E2E
trước thuộc bằng chứng #149, không gộp với phân phối service lần này.

## Protocol ghi trước lượt đo

[Protocol v1](../configs/issue150-performance-protocol-v1.json), SHA-256:
`6425907e03d67b5481df3f6477eef57b82ea15f48a5d7080e74395e3998e2e36`.
Runner pin hash này; thay protocol cần version/bằng chứng riêng, không chỉnh
tham số sau khi đọc latency để làm kết quả đẹp hơn.

- Frozen config SHA-256:
  `1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5`.
  Snapshot `home-interior-clear-200-v3`, 200 candidates; index reference W6 theo
  đúng bindings của [freeze](issue114-w6-freeze.md). Không chuyển sang rebuild
  #135 khi binding benchmark của rebuild chưa được review.
- Model CPU/offline đúng revisions CLIP/E5 trong freeze. Seed 0, 4 torch
  intra-op và 4 inter-op threads; không tải weights/dataset mới.
- Cold: **3 fresh Python/model processes cho mỗi loại**; query đầu tiên của
  test split theo CSV được dùng cố định. Thứ tự text-1/image-1 đến text-3/image-3.
  Không inference warm-up trước call đầu. Ghi riêng model load, runtime setup,
  first service call và setup-to-first-result. Runtime setup gồm import, load,
  mở index và readiness audit; setup-to-first-result còn gồm validate/ghi raw
  sample đầu, không gồm process launch hoặc sao chép storage trước worker.
  Cold là process/model cold: không xóa OS page/disk caches.
- Warm: một process mới riêng mỗi loại, **5 warm-up calls**, sau đó **3 passes**
  qua đủ **42 text / 12 image** test queries: **126 / 36 measured samples**.
  `Random(0)` shuffle từng pass; có raw query IDs/order/repetition để tái lập.
  Warm-up không vào p50/p95. Hai loại dùng workers riêng và chạy tuần tự.
- Timer `perf_counter_ns`: bắt đầu ngay trước service call, kết thúc khi call
  trả về; kiểm versions/IDs và serialize nằm sau timer. Request lỗi không retry;
  giữ raw duration/error type và đánh dấu run partial. Không lấy latency lỗi vào
  percentile thành công; summary vẫn ghi đủ attempts/success/errors.
- Percentile nearest-rank: sort n giá trị, lấy hạng `ceil(p*n)` (1-based).
  Với 3 cold samples, p95 chính là max; không đủ để suy tail latency ổn định.
- Throughput warm: số call thành công / toàn wall window đo từng loại, bao gồm
  validation, ghi raw mẫu và ca lỗi. Đây là throughput tuần tự/concurrency=1,
  không phải công suất concurrent hoặc nghịch đảo p50.
- Không có latency budget định lượng trong freeze; không tự đặt pass/fail SLA.
  Host background load, scheduler, thermal state và cache ngoài process không
  được kiểm soát. Chỉ so kết quả khi ghi đầy đủ phương pháp/môi trường khác biệt.

## Prerequisites và lệnh chạy

Python venv/backend requirements hiện có; CLIP/E5 cache offline cùng local inputs
và hai reference storages từ handoff #114. Không cần bật Docker/API/PostgreSQL;
không chạm stack #149 hoặc shared service. Xem [hướng dẫn #128](../evaluation/issue128-w6-test-benchmark.md)
cho các inputs/cache đã bàn giao. `--acknowledge-frozen-benchmark` chỉ ghi nhận
ý định người chạy; không tự chứng minh approval/handoff GitHub.

Từ repo root, Windows PowerShell:

```powershell
rtk proxy backend/.venv/Scripts/python.exe -B scripts/verify_issue114_frozen_config.py --repo . --expected-sha256 1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5 --local-inputs
rtk proxy backend/.venv/Scripts/python.exe -B -m pytest -c backend/pytest.ini evaluation/tests backend/tests/unit/test_issue114_frozen_config.py backend/tests/unit/test_rrf.py -q -p no:cacheprovider
rtk proxy backend/.venv/Scripts/python.exe -B scripts/run_issue150_performance.py --output evaluation/results/issue150-w7-20261201-run1 --work-root data/runtime/issue150/work --acknowledge-frozen-benchmark
```

Lượt kế tiếp phải dùng tên output mới. Runner từ chối ghi đè output và work root
chồng output; work root chỉ được dưới vùng ignored `data/runtime/issue150/`.
Linux/macOS dùng venv executable tương ứng; protocol CPU/môi trường vẫn cần ghi.
Exit 0 = complete với toàn bộ call thành công và hashes bảo toàn; exit 1 = partial
đã lưu bằng chứng; exit 2 = blocked trước/khi dựng lượt. Không tích nghiệm thu nếu
thiếu model/input, fingerprint mismatch, partial hoặc chưa có report thật.

## Bảo toàn và artifacts

Loader hiện có kiểm raw hash tất cả tracked pins và local inputs. Chỉ đọc test
queries theo split; qrels được kiểm hash, không sửa và không dùng lựa chọn kết quả.
Runner sao chép reference storage bằng helper của #135 (từ chối hot SQLite sidecar,
kiểm hash copy). Qdrant chỉ mở bản sao riêng; mỗi worker audit fingerprint đúng
reference trước query. Không seed/rebuild/upsert/delete collection hoặc mở storage
gốc bằng client. Local cosine normalization trên copy vẫn theo policy sản phẩm.

Mỗi output mới lưu protocol, input hashes, provenance (HEAD, dirty, source hashes,
hardware/OS/packages), raw samples theo worker, versions/index fingerprint,
storage hashes trước/sau và report tổng hợp. Source modules và protected inputs
phải giữ nguyên trong lượt. Model/weights/storage copies và stderr logs chỉ nằm
trong ignored runtime, không đưa vào Git. Không lưu `.env`/credentials/DB dump.

Các tests fixture của [module timing](../../evaluation/performance.py) chỉ kiểm
phương pháp percentile, phase/error accounting, version pins và guard output;
không thay thế lượt model thật. Đọc [báo cáo #150](../evaluation/issue150-w7-performance.md)
để biết kết quả/môi trường/giới hạn thực tế đã chạy.

## Đối chiếu byte khi review trên checkout khác

SHA-256 trong provenance là **hash raw bytes thực đọc lúc đo**, bao gồm line
endings; đây không phải hash nội dung đã chuẩn hóa. Giữ nguyên provenance,
input hashes, storage audit và raw của cả run1/run2, kể cả khi checkout Git hiện
tại có line endings khác. Commit công bố hoặc sửa tài liệu sau đó không tạo ra
lượt benchmark mới và không thay SHA/base của lượt đã chạy.

Khi [Chi đối chiếu 33 source modules](https://github.com/Q-Anh2610/SE2026-T03/pull/165#issuecomment-7309904339)
ở commit `9ed2283ef0edefe5e4ff32ad291bc6d70a6ba2fe`, **5 hash khớp raw trực tiếp**;
**28 file còn lại khớp nội dung sau đối chiếu CRLF của Windows với LF trong
snapshot/Git blob**. Không gọi 28 trường hợp này là raw-hash match hoặc code
drift. Nếu cần so nội dung, chỉ chuyển CRLF sang LF trên bản đọc trong bộ nhớ
hoặc dùng Git blob/checkout LF; ghi riêng kết quả raw và kết quả chuẩn hóa.
Không ghi ngược dữ liệu chuẩn hóa vào artifacts lịch sử.

Đầu vào khóa có byte policy riêng trong [`.gitattributes`](../../.gitattributes)
(LF, CRLF hoặc giữ nguyên bytes theo từng đường dẫn). **Không normalize hàng
loạt config, query/qrels, manifests hoặc JSON đã lưu để làm hash khớp**; checker
đầu vào vẫn phải so raw bytes với pins. Nếu không khớp, dừng và khôi phục đúng
file/handoff đã khóa trước khi chạy lượt mới, không sửa pin để vượt kiểm tra.

Review của Chi kiểm độc lập 12 file có trong snapshot và 7 local bindings;
12 query images không có trên máy reviewer nên chưa được kiểm độc lập. Việc
đối chiếu storage hashes ở review dựa trên evidence đã công bố, không phải
truy cập lại storages của người đo hoặc chạy lại benchmark model thật.
