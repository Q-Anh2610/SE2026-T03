# Chuẩn bị kiểm chứng và bàn giao snapshot nội thất — Issue #199

Đây là hướng dẫn cho pool provisional, chưa phải bàn giao snapshot hoàn tất. Xem [báo cáo tiến độ](../reports/issue199/snapshot-readiness.md) trước khi sử dụng. Tên dự kiến `home-interior-1000-v1` chưa được đóng băng; số lượng manifest cuối phải phản ánh dữ liệu thực tế.

## Kiểm đầu vào local

Chạy trong Git Bash từ checkout có các artifact work tương ứng:

```bash
cd /d/SE/SE2026-T03
source backend/.venv/Scripts/activate

sha256sum data/manifests/objaverse_200.json
sha256sum data/manifests/home-interior-354-v1/assets_354.json
sha256sum work/issue199-rereview-sets-001/candidate-manifest.provisional.json
```

Hash kỳ vọng lần lượt:

```text
9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd
93f65237ca51060aad75f0f672b2b16f76c89a64dce64d7473791f428e944614
065822f55f42dafd126fafe6ab849f0e1b2585c105bc50a189098f1707d852ae
```

Pool provisional gồm 354 baseline và 652 keep nội dung sơ bộ. Không cộng bộ 200 lần nữa, không thay candidate 200 hoặc corpus/index/benchmark đã pin.

## Kiểm checksum bằng chứng offline

Các thư mục bên dưới phải có sẵn từ lượt làm local hoặc được bàn giao riêng. Nếu không có, ghi thiếu đầu vào; không tạo file rỗng để tiếp tục.

```bash
(
  cd work/issue199-source-license-MqBp1k/offline-license-followup-001 &&
  sha256sum --quiet -c CHECKSUMS.sha256
)
```

```bash
(
  cd work/issue199-source-license-MqBp1k/offline-duplicate-screen-001 &&
  sha256sum --quiet -c CHECKSUMS.sha256
)
```

Exit code 0 xác nhận checksum khớp, không thay thế kiểm nội dung, license hoặc nghiệm thu. CSV backup/proposed thuộc thời điểm cụ thể; không so hash của CSV hiện hành với snapshot cũ rồi kết luận lỗi nếu có lượt cập nhật mới được ghi provenance.

## Đọc CSV và kiểm số liệu hiện tại

Trong `source-license-review.csv`:

- `source_status`, `license_status`, `checked_at`, `evidence_path` mô tả các lần gọi API thực tế.
- `offline_metadata_status`, `offline_reviewed_at`, `offline_evidence_path` và `review_method` phân biệt kiểm archive với kiểm online.
- `reviewer=AI assistant` không đồng nghĩa tất cả record đã được kiểm online; không ghi nhận human review.
- `attribution_text` là bản nháp; `attribution_basis` ghi archive hoặc API đã lưu làm căn cứ.
- `license_followup_status`, `license_followup_action_vi` và `release_hold_reasons` mô tả phần cần xử lý trước lựa chọn cuối. Trống hold không có nghĩa asset đã đạt.
- `decision` vẫn pending; không tự chuyển accepted từ schema hợp lệ, hash khớp hoặc license token khớp.

Lệnh kiểm read-only, không gọi mạng:

```bash
python - <<'PY'
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

root = Path('work/issue199-source-license-MqBp1k')
raw = (root / 'source-license-review.csv').read_bytes()
with (root / 'source-license-review.csv').open(encoding='utf-8-sig', newline='') as stream:
    rows = list(csv.DictReader(stream))
progress = json.loads((root / 'review-progress.json').read_bytes())
assert len(rows) == 1006
assert len({row['asset_id'] for row in rows}) == 1006
assert hashlib.sha256(raw).hexdigest() == progress['csv_sha256']
assert all(row['reviewer'] == 'AI assistant' for row in rows)
assert all(row['attribution_text'] for row in rows)
print('Source:', dict(Counter(row['source_status'] for row in rows)))
print('License:', dict(Counter(row['license_status'] for row in rows)))
print('Release holds:', sum(bool(row['release_hold_reasons']) for row in rows))
print('PASS: CSV IDs, coverage and current recorded hash')
PY
```

Tại lần ghi báo cáo: 400 phản hồi API, record 401 bị 429 và 605 record chưa gọi nguồn. API phản hồi được cho một record không xác nhận quyền phân phối record đó.

## Xử lý các phần pending

Năm vấn đề license được ghi trong `offline-license-followup-001/license-resolution.csv`. Đối chiếu nguồn và phạm vi sử dụng trước khi quyết định; không tự đổi license gốc, suy diễn phiên bản CC hoặc coi chữ FREE trong tên là license.

Sáu cặp nghi giống preview thuộc bốn nhóm/chín asset được ghi trong `offline-duplicate-screen-001/pending-clusters.csv`. Đối chiếu cùng record, cùng sản phẩm hoặc biến thể trước khi gộp/loại. Không suy ra mesh trùng từ ảnh; không tách biến thể hoặc nhiều vật trong một asset thành ID mới để tăng số lượng.

Nếu giữ cả 14 ID có hold ngoài lựa chọn cuối thì pool còn tối đa 992 record. Cần xử lý hold hoặc bổ sung candidate sau khi biết thiếu bao nhiêu; chưa coi số không có hold là accepted.

## Danh mục bàn giao khi snapshot đủ điều kiện

Chuẩn bị các artifact sau với đường dẫn tương đối trong gói:

1. Manifest cuối, danh sách IDs và mô tả quan hệ với bộ 200/354.
2. Provenance: source commit/revision, source artifact hashes, recipe/version, serialization/encoding/newline và thời điểm của từng lượt kiểm.
3. Mapping ID → source/source_id → preview path/SHA-256 và bằng chứng decode; giữ category nguồn riêng với nhãn review.
4. Attribution/license và điều kiện sử dụng đã chốt; danh sách rejected/pending, hold và lý do.
5. Báo cáo số lượng, danh mục, metadata thiếu, nghi trùng, hạn chế, changelog và lệnh tái lập.
6. CHECKSUMS.sha256 của gói và hướng dẫn kiểm tra offline; ZIP hash được ghi ngoài chính ZIP.

Preview hoặc asset chỉ đưa vào gói theo phạm vi phân phối đã chốt. Không đưa bulk preview, ZIP, credentials, weights hoặc storage index vào Git. Chưa tạo hoặc tuyên bố đã bàn giao ZIP snapshot cuối trong lượt tài liệu này.

Exporter đóng băng snapshot cuối và kiểm hai lần giống bytes chưa được hoàn tất. Không chạy lại helper cũ nếu nó ghi đè báo cáo lịch sử; khi tái kiểm cần output mới, có mapping đầu vào và thời điểm riêng.

## Phối hợp và chốt

- Trịnh Thị Thu Huyền (@TrinhHuyen05): chốt dữ liệu, kiểm chứng và bàn giao.
- Vũ Nguyễn Quỳnh Anh (@Q-Anh2610): đối chiếu schema/định danh và tiếp nhận đầu vào nạp PostgreSQL.
- Lê Thị Linh Chi (@LLC536): đối chiếu preview/metadata và đầu vào build index.
- Đoàn Thị Minh Khuê (@doanminhkhue25): tiếp nhận candidate snapshot cho đánh giá tiếp theo.

Ghi cùng snapshot version, IDs, manifest hash, vị trí gói, checksum và xác nhận tiếp nhận thực tế. Không ghi thay xác nhận thành viên; không coi bàn giao dữ liệu là đã seed DB, build index hoặc chạy benchmark. Hoàn tất PR vào develop, CI/review và merge theo quy trình trước khi chốt issue.
