# C4 #209 — kết quả đánh giá ngưỡng text, 17/12/2026

CLIP cosine chọn **0.26** theo grid/criteria/tie-break đã khóa: ID false rejection0/16, OOD false acceptance0/16, ID nDCG@10 giữ nguyên0.734279. **Không dùng ngưỡng top1 RRF** trong protocol này vì không có operating point đạt đồng thời tiêu chí. Đây là quyết định evaluation trong phạm vi đã kiểm; chưa bật HTTP/UI/default hoặc triển khai A4/D3.

## Phạm vi, nguồn và quyền thực hiện

- Issue: https://github.com/Q-Anh2610/SE2026-T03/issues/209 . Chuẩn bị qua PR210 và PR214; PR214 merge tại `acd7caafca72e2909da3323da0c13abea6beb1e1`.
- Source thực thi do Chi cung cấp: `d25629a30e77043b256526e16481f12748a2be73`; cùng tree với merge PR214. Không dùng source SHA của PR210 đại diện collector mới.
- Chi giao trực tiếp preflight và một lượt C4, chỉ chạy nếu preflight đạt, bị chặn thì dừng, không mở rộng ngân sách. Giữ locked protocol không authorization làm lịch sử; tạo bản authorized riêng, external hash ghi trước preflight.
- 40 câu tiếng Anh/validation/candidate200/filters `{}`:16 ID,16 OOD,4 snapshot_missing,4 ambiguous. Review có hỗ trợ AI; coverage flags là xác nhận người rà. Qrels/adjudication và mọi evaluation fields đã khóa trước scores; không dùng held-out W6/W8/C2 để chọn ngưỡng.
- CLIP-only dùng service độc lập; C3 frozen RRF k20/weights1:1/window200. Không dùng raw CLIP trong RRF thay phép đo CLIP độc lập. Top1 full precision quyết định toàn ranking; không lọc từng hit hoặc gọi score là xác suất.

## Runtime và tính toàn vẹn

Preflight đạt: packages khớp, cache CLIP/E5 đủ file, không tải model. Runner giữ existing OS locks, chỉ mở Qdrant trên ba private cold copies. Reference/source/authorized inputs đều được audit giữ nguyên trước/sau; pinned candidate/W6/locked qrels được kiểm lại sau run.

- Thực thi UTC `2026-12-17T04:14:59.765431+00:00` đến `2026-12-17T04:16:31.840898+00:00` (Asia/Saigon11:14:59–11:16:31); elapsed collector92.075s, gồm khởi tạo/copy/hashing, không phải latency SLA.
- Windows11; Python3.13.7; CPU `Intel64 Family 6 Model 140`; threads4/4,seed0; package versions và cache hashes đầy đủ trong run-summary.
- Đúng40 CLIP +40 C3 service attempts;80 CLIP +40 E5 query encodes;80 observations thành công,0 lỗi,0 ranking rỗng. Journal160 events gồm80 attempt_started và80 success, không lặp query/profile. Không retry/warmup/download/rebuild.
- Mỗi profile trả tối đa200 candidates. Baseline/grid dùng lại raw duy nhất; không model call theo threshold.
- Đối chiếu độc lập54 operating points, fixed denominator16 và quyết định chọn đạt. Offline reporter replay từ ZIP mới giải nén khớp từng byte.

## Baseline và điểm đại diện

Mẫu số ID/OOD luôn16. Chất lượng ID giữ cả query bị từ chối/lỗi/rỗng; không chỉ tính trên nhóm được nhận.

| Profile / threshold | ID bị loại | OOD bị nhận | ID nDCG@10 | Giảm nDCG@10 | Kết luận |
|---|---:|---:|---:|---:|---|
| CLIP / baseline không ngưỡng |0/16|16/16|0.734279|0|Baseline|
| CLIP /0.22 |0/16|6/16|0.734279|0|FA vượt25%|
| CLIP /0.24 |0/16|1/16|0.734279|0|Đạt, FA cao hơn0.26|
| CLIP /**0.26** |**0/16**|**0/16**|**0.734279**|**0**|**Chọn theo tie-break**|
| CLIP /0.28 |0/16|0/16|0.734279|0|Đạt, thua tie-break threshold tăng|
| CLIP /0.30 |1/16|0/16|0.671779|0.062500|Giảm quality vượt0.05|
| RRF / baseline không ngưỡng |0/16|16/16|0.767625|0|Baseline|
| RRF /0.080 |1/16|6/16|0.760075|0.007551|FA vượt25%|
| RRF /0.085 |2/16|5/16|0.710031|0.057594|FR/FA/quality đều vượt|
| RRF /0.090 |8/16|2/16|0.452233|0.315392|FR/quality vượt|
| RRF /0.095 |15/16|0/16|0.062500|0.705125|FR/quality vượt|

Toàn bộ31 CLIP +21 RRF thresholds và hai baselines nằm trong `evaluation/results/issue209-c4-v1/operating-points.csv`; giữ giá trị full precision trong JSON/CSV.

Criteria đăng ký trước: min16 ID/16 OOD; FR≤0.0625; FA≤0.25; giảm FA≥0.50 tuyệt đối; giảm nDCG@10≤0.05;0 execution errors. Tie-break FA tăng → FR tăng → nDCG giảm → threshold tăng. Các điểm CLIP đạt là0.24/0.26/0.28; RRF không có điểm đạt. RRF vẫn có retrieval baseline nDCG cao hơn trên16 câu này; kết luận ở đây chỉ loại bỏ **guard top1 RRF**, không loại bỏ service fusion.

| ID quality | CLIP baseline =0.26 | RRF baseline |
|---|---:|---:|
| Recall@5 |0.472203|0.520814|
| Recall@10 |0.659654|0.698688|
| Hit@5 |1.000000|0.937500|
| Hit@10 |1.000000|1.000000|
| nDCG@10 |0.734279|0.767625|

## Nhóm phụ và các ca giới hạn

CLIP0.26 vẫn nhận **3/4 snapshot_missing** và **4/4 ambiguous**. Hai nhóm này không gộp OOD và không gọi đây là thành công phát hiện mọi query thiếu asset.

| Snapshot_missing / CLIP0.26 | Top1 score | Top1 asset | Trạng thái |
|---|---:|---|---|
| Grand piano cho phòng nhạc |0.2808859096663131|School Desk|accepted|
| Cầu thang xoắn |0.2602466789001845|Simple Wooden Shelf|accepted|
| Đầu phun chữa cháy hành lang |0.25824728905573496|Versailles WC With Seat|rejected_by_threshold|
| Thang máy gia đình |0.30909256860772677|Fridge with Icecubemaker|accepted|

Cầu thang chỉ cao hơn threshold khoảng0.000247, minh họa cần so full precision và không suy mọi kết quả accepted là phù hợp. Câu OOD có top1 CLIP cao nhất vẫn chỉ0.2566849486110858; ID thấp nhất0.2876326501974983. Đây là độ tách của tập validation hiện tại, chưa phải bảo đảm trên truy vấn mới.

RRF0.08 loại nhầm câu đèn treo ID09 nhưng vẫn nhận6/16 OOD. RRF0.09 nhận2/16 OOD (máy bay, vệ tinh) nhưng loại8/16 ID. Không điều chỉnh grid/criteria để cứu RRF sau khi xem điểm.

Năm cặp relevance0 vì thiếu bằng chứng được giữ nguyên theo adjudication của Chi:

| Query / asset | Rank CLIP | Rank RRF | Giới hạn |
|---|---:|---:|---|
| ID02 / Sofa Kenni_Pawsome |33|9|Chưa rõ sofa nhỏ hay ghế đơn|
| ID03 / Chair - Basic - Free |4|10|Chưa xác nhận gỗ|
| ID06 / LAVAMANOS |47|19|Chưa xác nhận drawer|
| ID11 / KOHLER Kelston |5|5|Chưa xác nhận vòng ngồi riêng|
| ID11 / Archer |6|7|Chưa xác nhận vòng ngồi riêng|

Có7/10 cặp profile/query/asset nằm top10. Recall/nDCG áp dụng cho positive set có bằng chứng này, không phải khẳng định thuộc tính vật lý hoàn hảo; không sửa qrels sau khi thấy rankings. Chi tiết IDs ở `uncertain-relevance.csv`.

## Decision và bàn giao

Decision version `issue209-c4-threshold-validation-v1`, machine-readable tại `evaluation/results/issue209-c4-v1/decision.json`.

- CLIP: `use_within_evaluated_scope`, cosine top1 threshold0.26. Đây là ứng viên guard cho đúng pins/scope đã kiểm; chưa tự triển khai hoặc bật default.
- RRF: `do_not_use` đối với top1 fusion threshold; không giao D3 một giá trị ngưỡng RRF thay thế.
- Không có independent test mới; không tuyên bố độ chính xác tổng quát100%, không suy sang filters khác, tiếng Việt, image search, SigLIP2 hoặc1.000 assets.
- Handoff A4/D3 cụ thể ở `docs/guides/issue209-threshold-handoff.md`: boundary, versions, empty/error policy và ví dụ. Owner tiếp nhận triển khai theo nhiệm vụ riêng; C4 không sửa API/UI.

## Evidence và tái lập

- Authorized protocol SHA-256: `f6f008c3a659e06c9fc6ccd15fdbb178a2ffceb9715d9c39a5cab7563531e4e9`.
- Qrels SHA-256: `4e7d5766fa14ed77cfccd2cbe6c2785e6ad64696f79c18b13fc10bb3ec3e43a8`.
- Raw-results SHA-256: `fc4ea57bdc99b63e2c49343a91a4f66d30d6cf96bbade126b7557e49a3f7f5d6`.
- Trade-off report SHA-256: `ac6d07f654ecefd54d26703921d2cb34df11a88cf9ad2117fccaf129d3a5948f`.
- ZIP `issue209-c4-validation-evidence-20261217.zip`: **3,496,613 bytes**, SHA-256 `a7367f512dad5e7fdf0246ee9ebf4aa8a47bd7b5278d3edba8126baa5c933965`.
- ZIP có raw đầy đủ, journal, report, runtime/cache/source hashes, exact protocol/queries, original review, candidate metadata và checksum nội bộ; không chứa weights/index/preview/mesh/secrets. Raw14.66MB và journal8.21MB giữ ngoài Git; bản nén phục vụ chia sẻ/replay. Đã công bố [ZIP evidence](https://github.com/user-attachments/files/36480145/issue209-c4-validation-evidence-20261217.zip) tại [comment của Chi](https://github.com/Q-Anh2610/SE2026-T03/issues/209#issuecomment-7795529117); tải lại từ GitHub khớp SHA và kiểm đủ checksum nội bộ. Chưa tuyên bố owner đã xác nhận tiếp nhận.
- Manifest nhỏ tại `evaluation/results/issue209-c4-v1/artifact-manifest.json`; mọi checksum trong ZIP đã kiểm. Replayed report byte-identical;0 model calls khi replay.

Sau khi giải nén ZIP và dùng source đã pin, lệnh offline:

```bash
backend/.venv/Scripts/python.exe -B scripts/evaluate_issue209_thresholds.py --protocol "<EVIDENCE>/runtime/protocol.json" --expected-protocol-sha256 f6f008c3a659e06c9fc6ccd15fdbb178a2ffceb9715d9c39a5cab7563531e4e9 --queries "<EVIDENCE>/runtime/queries.jsonl" --candidates "<EVIDENCE>/inputs/candidate-metadata.json" --observations "<EVIDENCE>/runtime/raw-results.json" --output "<NEW_OUTPUT>/tradeoff-replayed.json"
```

Thay placeholders bằng đường dẫn thực, output mới chưa tồn tại; so SHA-256 với report đã công bố. Không chạy lại collector từ authorization đã tiêu thụ nếu chưa được giao lượt mới.

## Trạng thái bàn giao

Lượt tính toán/kiểm chứng local và công bố ZIP/link/hash đã xong. Còn đưa reports/decision/handoff vào PR vào develop, member review/merge và cập nhật checklist #209/#210/#214 theo bằng chứng. Chưa đóng #209 chỉ vì local run đạt; không tích thay bước chia sẻ/review chưa xảy ra.
