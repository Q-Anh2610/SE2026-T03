# C3 - service text CLIP+E5/RRF và bàn giao A3 (#198)

## Phạm vi và phần tái sử dụng

[Issue #198](https://github.com/Q-Anh2610/SE2026-T03/issues/198) cụ thể hóa quyết
định của nhóm tại #196. C3 cung cấp service nội bộ; Quỳnh Anh phụ trách HTTP,
pagination, metadata DB, events và mapping lỗi/versions trong A3. Duy tiếp nhận
contract A3 để làm D2. Khuê phối hợp integration/HTTP end-to-end trước kích hoạt.

Tái sử dụng `ExperimentalFusionService`, `CLIPTextSource`,
`E5MetadataSearchService`, `RRFConfig`, `reciprocal_rank_fusion` và frozen loader.
Tests #91 đã kiểm exact retrieval, filters AND, duplicate/tie, empty, lỗi nguồn,
manifest/payload/vector drift và chuyển trạng thái cosine local có kiểm soát.
Tests RRF đã kiểm điểm theo rank với `Fraction` và tie-break bằng asset ID.

Khoảng trống C3 được bổ sung trong `app/search/frozen_text_search.py`:

- Factory nhận encoder/client có sẵn, dựng đúng hai source và gắn với pins W6.
- Loader xuất immutable source bindings và candidate IDs từ artifact đã kiểm hash.
  Service từ chối cặp nguồn khác manifest/model/index/config/corpus/candidates,
  kể cả khi hai nguồn tự nhất quán với nhau.
- Một lock cho toàn bộ request; sau khi E5 hoàn tất, kiểm lại cả hai nguồn.
  CLIP bị đổi trong lúc E5 chạy cũng làm request thất bại.
- Version service mới ghi frozen artifact, inner fusion version và service policy.
  Không đổi thuật toán RRF hay viết lại raw reports lịch sử.

## Interface nội bộ

```python
service = create_frozen_text_search_service(
    frozen=frozen,
    clip_encoder=clip_encoder, clip_client=clip_client,
    e5_encoder=e5_encoder, e5_client=e5_client,
)
result = service.search_text(query, filters)
```

`frozen` phải lấy từ `load_frozen_config`, với hash đã chốt bên ngoài artifact:
`1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5`.
Không tự tính hash file đang đọc rồi coi đó là phê duyệt. Không tự tạo/sửa đối tượng
frozen ở runtime; các binding giả trong unit tests chỉ phục vụ fixtures.

| Input | Quy ước |
|---|---|
| `query: str` | Trim; 1-500 ký tự, cùng validation với text search hiện có |
| `filters: TextSearchFilters hoặc dict` | category, license, format, face_count_min/max; AND; thiếu metadata không khớp filter tương ứng |
| Cấu hình | RRF rank constant 20, weights 1/1, source window/limits/cutoff 200; exact cosine mỗi nguồn; không threshold |
| Snapshot | `home-interior-clear-200-v3`, source hash và đủ 200 IDs đúng pins |

Filters runtime được validate và áp dụng cho cả hai nguồn trước fusion. `{}` trong
frozen benchmark là filters của lượt đánh giá cũ, không phải cấm người dùng lọc.
Không có tham số đổi k/weights/cutoff theo request. `k=20` là rank constant.

Output giữ kiểu `FusionSearchResult` hiện có:

| Trường | A3 cần tiếp nhận |
|---|---|
| `hits` | Ranked asset IDs duy nhất, RRF score, contributions gồm source/rank/contribution |
| `score_type` | `rrf`; không phải cosine hoặc phần trăm tương đồng |
| `filters` | Filters thực thi sau validation |
| `config_version` | `frozen-text-v1-<digest>` cho service C3; không giả là version W7 cũ |
| `parameters` | RRF params, inner `fusion_config_version`, `frozen_config_version`, `frozen_config_sha256`, service/audit/error policies |
| `candidate_snapshot`, `source_manifest_sha256`, `candidate_ids_sha256` | Universe đầu vào |
| `corpus_sha256`, `recipe_version` | Provenance metadata E5 |
| `sources` | Hai `SourceProvenance`: source/model revision/index/config/snapshot/manifest hash/collection/vector; E5 thêm corpus/recipe |
| `raw_rankings` | Ranking cosine của từng nguồn, phục vụ audit; khác điểm RRF cuối |

Service trả tối đa 200 IDs đã xếp hạng, không tự cắt trang hoặc ghi search event.
A3 quyết định DTO/serialization HTTP, giữ thứ tự server và versions cả hai nguồn.
`dataclasses.asdict(result)` chuyển kiểu nội bộ thành dict khi cần kiểm; đây chưa
phải contract HTTP. `index_manifest_ref` là logical reference của package, không
phải URL tải dữ liệu hoặc một bằng chứng thay cho manifest hash.

## Khởi tạo và lifecycle cho A3

Ví dụ dưới đây là **mã tích hợp tham khảo, chưa chạy model trong C3**. Từ backend,
caller truyền đường dẫn repo tuyệt đối vào `repo`, nạp config trước model:

```python
from contextlib import ExitStack, closing
from pathlib import Path
from qdrant_client import QdrantClient
from app.embedding.clip_encoder import CLIPEncoder
from app.embedding.e5_encoder import E5Encoder
from app.search.frozen_retrieval_config import load_frozen_config
from app.search.frozen_text_search import create_frozen_text_search_service

def open_text_runtime(repo: Path, clip_copy: Path, e5_copy: Path, stack: ExitStack):
    frozen = load_frozen_config(
        repo / "evaluation/configs/issue114-w6-retrieval.frozen.json",
        expected_sha256="1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5",
        repo_root=repo, verify_local_inputs=True,
    )
    # clip_copy/e5_copy: copies riêng đã kiểm bytes, không phải reference storage.
    clip_client = stack.enter_context(closing(QdrantClient(
        path=str(clip_copy), force_disable_check_same_thread=True)))
    e5_client = stack.enter_context(closing(QdrantClient(
        path=str(e5_copy), force_disable_check_same_thread=True)))
    clip_encoder = CLIPEncoder(device="cpu", local_files_only=True)
    e5_encoder = E5Encoder(device="cpu", local_files_only=True)
    return create_frozen_text_search_service(
        frozen=frozen,
        clip_encoder=clip_encoder, clip_client=clip_client,
        e5_encoder=e5_encoder, e5_client=e5_client,
    )
```

Caller giữ `ExitStack` sống hết lifecycle (startup thành công hoặc lỗi đều đóng
clients qua stack), ngừng nhận/chờ hết requests rồi mới đóng. Encoder nạp một lần
mỗi process, không nạp lại mỗi query. Không gọi hàm ví dụ này mỗi request.
Factory không sở hữu hoặc tự đóng clients; không tạo index, tải model hoặc warm-up.
Nếu A3 cần warm-up/readiness HTTP, công bố điều kiện chạy riêng.

Chỉ một instance C3 dùng cặp encoder/client riêng. Lock bao trọn encode, audits,
hai nguồn và fusion. Không đồng thời gọi trực tiếp source/encoder/client đó từ
luồng khác hoặc chia cặp đó cho hai instances. `RLock` không bảo vệ nhiều process;
Qdrant local yêu cầu mỗi worker có storage copy riêng. Chuyển sang remote/shared
collection cần kiểm chứng readiness/concurrency cùng Khuê, không suy từ fixture.
Không gọi hàm đồng bộ này trực tiếp trên async event loop; A3 chọn executor phù hợp.

Factory cho phép `clip_index_root`, `clip_input_root`, `e5_index_root` trỏ các
package copies khác nơi lưu mặc định. Chỉ đổi nơi đọc, không được đổi bytes/pins.
Các source vẫn kiểm hash input/manifest, encoder, payload/vectors và corpus.
Nếu reference inputs không có trên máy A3, loader có thể dùng
`verify_local_inputs=False`, sau đó factory nhận đầy đủ package roots đã xác minh;
giá trị false đó không có nghĩa runtime đã sẵn sàng. Factory/source audits vẫn là
gate thực tế, không bỏ qua pins.

## Nhận artifacts và kiểm readiness

Clone repo chỉ có code và tracked artifacts. Nhận riêng từ người giữ dữ liệu:

1. Package CLIP index manifest, source/ready inputs và Qdrant storage đúng pins
   `issue89-clip-preflight-76d5d2c095b6`; input package `inputs-1d75f15977be`.
2. Package E5 `issue91/e5-index-20261113-2`: index manifest, source,
   corpus manifest/JSONL và Qdrant storage. Corpus SHA-256
   `66efd87e34447c23b4171e13ac77d78a9c193519141d0dd6a31985c01e65b4f5`.
3. CLIP `openai/clip-vit-base-patch32` revision
   `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`, 512D, slow RGB processor/text77/L2;
   E5 `intfloat/multilingual-e5-small` revision
   `614241f622f53c4eeff9890bdc4f31cfecc418b3`, 384D, fast tokenizer/right truncate512,
   masked mean/L2, `query: `/`passage: ` prefixes.

Đối chiếu raw hashes trong frozen artifact và manifests, giữ `.gitattributes`.
Kiểm cache đúng revision, weights/tokenizer/processor; thư mục tồn tại không đủ
chứng minh cache hoàn chỉnh. Không tải mới hoặc rebuild chỉ để checker xanh.
Tạo copies phù hợp sau khi kiểm nguồn không có hot SQLite sidecars; xem quy trình
[rebuild/audit #135](issue135-w7-rebuild.md) và [performance #150](performance-w7.md).
Ghi hashes reference storage trước/sau nếu có lượt chạy thật được giao. Không mở
reference local bằng QdrantClient để query: cosine local có thể đổi vector RAM.
Giữ nguyên reference stores, raw logs và artifact lịch sử.

Lệnh chỉ đọc config/local input bytes, **không nạp weights hoặc mở Qdrant**:

```bash
backend/.venv/Scripts/python.exe -B scripts/verify_issue114_frozen_config.py --repo . --expected-sha256 1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5 --local-inputs
```

## Ví dụ fixture và lỗi

Ví dụ **fixture rút gọn**, hai asset có thứ tự CLIP `[a, a, b]`, E5 `[b, a]`.
RRF dùng unique ranks CLIP `[a, b]`; hai asset đồng điểm, `a` đứng trước theo ID:

```json
{
  "score_type": "rrf",
  "hits": [
    {"asset_id": "a", "score": 0.09307359307359307, "contributions": [
      {"source": "clip_text_to_preview", "rank": 1, "contribution": 0.047619047619047616},
      {"source": "e5_text_to_metadata", "rank": 2, "contribution": 0.045454545454545456}
    ]},
    {"asset_id": "b", "score": 0.09307359307359307, "contributions": [
      {"source": "clip_text_to_preview", "rank": 2, "contribution": 0.045454545454545456},
      {"source": "e5_text_to_metadata", "rank": 1, "contribution": 0.047619047619047616}
    ]}
  ]
}
```

Ví dụ trên chỉ minh họa fields/điểm; không phải kết quả model hay response HTTP.
Test tương ứng dùng `asset_000`/`asset_001` trong universe fixture 200 assets.
Khi filters hợp lệ không khớp asset, ví dụ rút gọn là
`{"score_type":"rrf","hits":[],"filters":{"category":"absent"}}`;
output đầy đủ vẫn có hai sources, raw rankings rỗng và toàn bộ versions/provenance.
Một nguồn rỗng thành công vẫn hợp lệ; nguồn lỗi luôn làm cả request lỗi.

| Tình huống | Kiểu/lý do nội bộ | Xử lý A3 |
|---|---|---|
| Query trắng, filter lạ hoặc khoảng face_count sai | `pydantic.ValidationError` | Mapping validation theo HTTP contract A3 |
| Artifact/hash/input bytes sai hoặc thiếu | `FrozenConfigError` ở loader | Startup không sẵn sàng; không dựng fallback |
| Sources không cùng snapshot/candidates/metadata | `SearchUnavailableError`, `fusion_candidate_snapshot_mismatch` | Không trả kết quả thành công |
| Runtime source khác pins W6 | `SearchUnavailableError`, `frozen_source_binding_mismatch` | Không trả partial/fallback |
| Encoder nguồn lỗi | `SearchUnavailableError`, `encoder_unavailable` | Cả request lỗi, không trả CLIP-only |
| Manifest/index/payload thay đổi | `SearchUnavailableError`, ví dụ `clip_index_unavailable_or_incompatible` hoặc `index_changed_during_query` | Không lưu event thành công từ kết quả không hợp lệ |

Ví dụ encoder E5 lỗi: service ném
`SearchUnavailableError(reason="encoder_unavailable")`, message chung
`Dịch vụ tìm kiếm chưa sẵn sàng.`; không có dict kết quả hay private diagnostic
trong message. A3 quyết định HTTP status/body và logging lý do an toàn. C3 không
ghi DB/search events hoặc gọi API index writes; cosine local RAM transition vẫn
được kiểm đúng policy audit gốc, không được gọi là vector bytes hoàn toàn bất biến.

## Kiểm chứng và đánh đổi vận hành

[Bằng chứng local C3](../evidence/issue198-c3-local-checks.md) ghi lệnh/kết quả,
phân biệt fixture tests, byte checks và các bước còn chờ.

Lệnh fixtures (không tải model):

```bash
backend/.venv/Scripts/python.exe -B -m pytest -c backend/pytest.ini backend/tests/unit/test_frozen_text_search.py backend/tests/unit/test_experimental_text_search.py backend/tests/unit/test_issue114_frozen_config.py backend/tests/unit/test_rrf.py -q -p no:cacheprovider
```

[W7 run2 #150](../evaluation/issue150-w7-performance.md) đo warm service text
CLIP+E5/RRF p50/p95 **1579.2682/1897.4766 ms**, 126 thành công/0 lỗi,
CPU Ryzen 7 5800HS, RAM 7,951,708,160 bytes, torch threads 4/4, Qdrant local.
Nguồn đó cũng ghi chi phí model load text khoảng 3.39-4.35 giây trong các cold
process. Đây là evidence lịch sử của inner service, không phải latency C3 mới
hoặc SLA HTTP. Wrapper C3 thêm pin checks/post-audits và serialization; chi phí
thực tế còn phải đo trên môi trường tích hợp. Hai encoders cần cùng tồn tại trong
process; không suy bộ nhớ runtime từ tổng RAM máy hoặc từ thời gian unit tests.

Chưa có phép đo C3 mới đối chứng CLIP-only trên cùng protocol/máy, nên không công
bố chênh lệch hoặc tỷ lệ latency/tài nguyên. Không lấy image CLIP làm baseline
text, không ghép C2 với W6/W7 và không kết luận SigLIP 2 hay RRF tốt hơn.
Nếu cần đo mới, chốt câu hỏi, protocol, tài nguyên và số lượt trước khi chạy.

## Trạng thái bàn giao

Code/tests/tài liệu C3 được chuẩn bị local trên `feat/198-text-rrf-service`.
Chờ Quỳnh Anh tiếp nhận interface; PR vào develop, CI, review/approval và merge
được theo dõi riêng bằng bằng chứng thật. A3 có thể chuẩn bị contract/tests song
song. Giữ HTTP/UI default và image search CLIP; cờ `shared_runtime_activation`
trong frozen artifact lịch sử vẫn false. Kích hoạt là quyết định sau integration,
UI compatibility và kiểm chứng vận hành của nhóm.
