# C5 #218 — nhận và audit CLIP/E5 index candidate1000

## Artifact và nguồn có thẩm quyền

Snapshot `home-interior-1000-v1`, source1.000 asset, giữ354 baseline và thêm646.
Dùng cùng snapshot/hash đã tiếp nhận từ #199; phạm vi nội bộ học tập/nghiên cứu
phi thương mại theo hồ sơ nguồn. Attribution/license nguồn tiếp tục theo gói #199.

- ZIP `issue218-home-interior-1000-v1-indexes.zip`,33.546.883 bytes.
- ZIP SHA-256 `a5247b16cd26a2c2dc4cfad2a297c158dd8f7df4c9f78551fbb29747505055ca`.
- Kênh nhận: hai phần gzip và checksum đính kèm GitHub bên dưới, đã công bố tại
  [comment #218](https://github.com/Q-Anh2610/SE2026-T03/issues/218#issuecomment-7845764658).
  Đã tải độc lập không đăng nhập, kiểm hashes và ghép lại giống hệt ZIP gốc.
- Source thực thi recovery `b1c349b9f66b35cb5002e7dcddb53d26694a5685`.
- Source tạo CLIP vectors `24f140ae23a7da72f96f78557229c1b330884a7c`; recovery
  dùng lại vectors persisted, không encode lại assets. Cả hai provenance ở trong gói.
- [Kết quả đầy đủ](../evidence/issue218-c5-index-results.md),
  [JSON pins/receipts](../evidence/issue218-indexes-20261218.json).

Manifest/source SHA-256:

| File | SHA-256 |
|---|---|
| source.json (= assets.json #199) | `7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73` |
| candidate-ids.txt | `8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64` |
| corpus.jsonl | `0ce74bd0b75d7b83c8e2206e95d2566dc2eb3bc8b6b29d8bf4a0c7e96c7502da` |
| corpus-manifest.json | `91ec7eda4671311a6d136597728ae44f8edd664c98dda13acd593c2e44a13bd9` |
| point-id-map.json | `d3db6f4cf658e16a627ff4e290c8bd1754b90c801a4d47cf4d31e49f98294734` |
| clip/index-manifest.json | `8f14d72383ca0d390664be93d5d2ef19c31cb74749ec9b6b63636c96e30120cd` |
| e5/index-manifest.json | `1d61cdb9f0333b6ea895ed57ed6e80ff20f8cb96d3d774e2957ace0e44fcaca5` |

Input files nằm tại `clip/inputs/` và `e5/inputs/`, byte-identical giữa profiles.
Point ID chung: `uuid5(NAMESPACE_URL, 'ai04/asset/{asset_id}')`; mỗi collection
một point/asset. UUID có thể trùng giữa collections vì cùng asset, không trộn
vector CLIP512D với E5384D.

| Profile | Collection | Named vector | Dimension |
|---|---|---|---:|
| CLIP | `issue218_home_interior_1000_clip_v1` | `clip_6f3a271647617274` | 512 |
| E5 | `issue218_home_interior_1000_e5_v1` | `e5_5eff72d6a9d2bbb5` | 384 |

Index versions: `issue218-home-interior-1000-v1-clip-v1` và
`issue218-home-interior-1000-v1-e5-v1`. Dataset compatibility string cho cả hai:
`home-interior-1000-v1-sha256:7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73`.
Models/revisions/preprocessing/pins theo manifest và JSON bằng chứng ở trên.
L2/Cosine; recipe E5 `e5-metadata-passage-v1-draft`.

## Nhận gói và kiểm bytes

- [Tải phần 1](https://github.com/user-attachments/files/36556109/issue218-home-interior-1000-v1-indexes.zip.part01.gz?download=1).
- [Tải phần 2](https://github.com/user-attachments/files/36556142/issue218-home-interior-1000-v1-indexes.zip.part02.gz?download=1).
- [Tải checksum hai phần](https://github.com/user-attachments/files/36556176/issue218-transport-checksums.txt?download=1).

Kiểm tải dùng `?download=1` và yêu cầu không cache; URL không có query từng trả
HTTP 404. Checksum tải về giống hệt bản local, hai phần khớp hashes dưới đây,
bytes sau ghép giống hệt ZIP đã kiểm 2.045 entries. Không cần đăng nhập để tải
qua các URL đã kiểm ở trên.

ZIP 33,5 MB vượt giới hạn 25 MB/tệp đính kèm Issue GitHub. Kênh attachment dùng
hai phần gzip của các khoảng bytes liên tiếp, không thay đổi ZIP gốc:

| Phần | Bytes nén | SHA-256 |
|---|---:|---|
| `issue218-home-interior-1000-v1-indexes.zip.part01.gz` | 16.989.125 | `f23ef4b09ee95542f67dd359cf5877b05c8abaf400c76a5a6cb0ba3aa5771ce8` |
| `issue218-home-interior-1000-v1-indexes.zip.part02.gz` | 16.380.231 | `a53d1f6695c78f73199bec65263d0c1012d719c29cb453ea377eea554f1d6971` |

Tải đủ hai phần và `issue218-transport-checksums.txt` vào cùng thư mục mới.
Kiểm từng phần trong Git Bash:

```bash
sha256sum -c issue218-transport-checksums.txt
```

Ghép đúng thứ tự, chỉ khi chưa có file ZIP đích:

```bash
gzip -dc issue218-home-interior-1000-v1-indexes.zip.part01.gz issue218-home-interior-1000-v1-indexes.zip.part02.gz > issue218-home-interior-1000-v1-indexes.zip
```

Đã kiểm roundtrip offline: bytes sau ghép giống hệt ZIP gốc, SHA-256 vẫn
`a5247b16cd26a2c2dc4cfad2a297c158dd8f7df4c9f78551fbb29747505055ca`.
Hai phần không giải nén riêng thành index được; cần tạo lại ZIP đầy đủ trước.

Tải ZIP/checksum được công bố, so checksum ngoài gói với giá trị trên trước
khi giải nén. Không chạy script lấy từ ZIP. Gói chứa dữ liệu và evidence;
loader/auditor lấy từ source repo đã review. `plan.json` chứa đường dẫn máy đã
thực thi để truy vết, không dùng trực tiếp làm plan trên máy người nhận.

Từ thư mục chứa ZIP đã ghép, Git Bash; so kết quả với hash được công bố ở trên:

```bash
sha256sum issue218-home-interior-1000-v1-indexes.zip
```

Từ repo root, chọn thư mục nhận mới dưới `data/processed/issue218/`:

```bash
unzip -n issue218-home-interior-1000-v1-indexes.zip -d data/processed/issue218/received-01
```

Vào thư mục gốc vừa giải nén rồi kiểm checksum nội bộ:

```bash
cd data/processed/issue218/received-01
```

```bash
sha256sum --quiet -c CHECKSUMS.sha256
```

Gói đã được kiểm độc lập2.045 checksum entries; `CHECKSUMS.sha256` root không
tự hash chính nó. Các `*/inputs/CHECKSUMS.sha256` riêng giữ như lúc chuẩn bị.
Không sửa nguồn/package để hợp contract DB; ghi mismatch theo #224.

## Mở private copies để audit, không cần model/cache/DB

Source `b1c349b...` cung cấp `app.search.snapshot_index.load_index` và `audit_index`.
Schema C5 là `issue218-index-manifest-v1`; không truyền vào loader E5 #91 hoặc
factory C3 frozen candidate200. Không bỏ guard hoặc đổi hash của factory đó.

Chạy từ repo root sau khi đã nhận gói. Python/backend dependencies theo lockfile;
không cần tải/nạp weights. Output audit phải mới. Ví dụ Git Bash:

```bash
backend/.venv/Scripts/python.exe -B - <<'PY'
from contextlib import closing
from pathlib import Path
from shutil import copytree, ignore_patterns
import sys
sys.path.insert(0, str(Path('backend').resolve()))
from qdrant_client import QdrantClient
from app.search.snapshot_index import load_index, audit_index

package = Path('data/processed/issue218/received-01').resolve()
output = Path('data/processed/issue218/receiver-audit-01').resolve()
output.mkdir(parents=True, exist_ok=False)
pins = {
    'clip': '8f14d72383ca0d390664be93d5d2ef19c31cb74749ec9b6b63636c96e30120cd',
    'e5': '1d61cdb9f0333b6ea895ed57ed6e80ff20f8cb96d3d774e2957ace0e44fcaca5',
}
for profile, pin in pins.items():
    manifest, prepared = load_index(package / profile, expected_manifest_sha256=pin)
    copy = output / profile / 'qdrant'
    copytree(package / profile / 'qdrant', copy, ignore=ignore_patterns('.lock'))
    with closing(QdrantClient(path=str(copy))) as client:
        result = audit_index(prepared, profile, client)
    assert result == manifest['audit']
    print(profile, result)
PY
```

Đây là mẫu nhận/audit chỉ đọc dữ liệu trên copy, không là kết quả đã chạy của
bên nhận. Client local có thể tạo lock/file phụ trong copy. Giữ ZIP/thư mục nhận
gốc và kiểm hashes trước–sau; mọi thao tác Qdrant đặt trên private copies mới.
Không query reference storage, upsert, migrate/seed DB hoặc tự rebuild trong audit.

## Contract payload cho #224/#201

- CLIP payload giữ metadata source: asset_id, source/source_id/source_url,
  author, license, name, description, tags, category, thumbnail_path, model_path,
  formats, face_count, checksum và ingestion_status.
- Runtime `model_version`, `index_version` và `_index` lấy từ config/manifest
  từng profile. Source JSON có versions null là hợp lệ; không so trực tiếp null
  nguồn với versions runtime rồi kết luận mismatch. Không yêu cầu hai profiles
  có cùng model/index version.
- `_index` có model_id/revision, dimension, preprocessing_version,
  dataset_snapshot, index_version, distance. Collection/named vector theo bảng trên.
- E5 thêm `_corpus` gồm `sha256`, `manifest_sha256`, `recipe_version`. So nguồn
  metadata riêng với passage; recipe chỉ dùng name/description/tags/category,
  chuẩn hóa whitespace/tags đúng #101, corpus không chứa prefix.
- Không trim/null-to-empty hoặc sửa metadata khi đối chiếu. `checksum` model
  khác checksum preview trong ready/package-preview-map. Category nguồn không
  thay bằng nhãn curation. C5 không cập nhật PostgreSQL/searchable.
- #224 kiểm transaction READ ONLY với DB từ #201, báo ID/field/version lệch;
  C5 chỉ xác nhận consistency nội bộ snapshot–inputs–CLIP–E5 và receipts hiện có.

## Trách nhiệm và giới hạn tiếp nhận

Huyền nhận artifact/contract cho #224, Quỳnh Anh nhận index contract cho #201,
Khuê nhận đầu vào index cho #205. Chỉ sau DB+index+reconciliation cùng phiên bản,
Khuê mới khóa labels/query/split/config và chạy quality/latency/E2E. C5 không
cần chờ phép đo đó để chốt phần index đã bàn giao.

Smoke C5 gồm5 success/2 valid-empty/0 lỗi; chỉ xác minh vận hành/contract, không
chứng minh chất lượng hoặc latency. RRF1000/API/UI/default và ngưỡng C4 nằm ngoài
lượt này. Ngân sách C5 đã dùng xong; mẫu audit trên không cấp quyền model/benchmark.
