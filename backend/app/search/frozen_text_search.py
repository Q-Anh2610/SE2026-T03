"""C3: service text W6 tường minh cho A3; không tự nối HTTP hoặc sở hữu client."""

from dataclasses import fields, replace
from pathlib import Path
from threading import RLock

from app.schemas.text_search import TextSearchFilters
from app.search.e5_index import digest, json_bytes
from app.search.experimental_text_search import (
    AUDIT_POLICY, SOURCE_WINDOW, CLIPTextSource, E5MetadataSearchService,
    ExperimentalFusionService, FusionSearchResult,
)
from app.search.frozen_retrieval_config import FrozenRetrievalConfig, FrozenSourceBinding
from app.search.rrf import CLIP_SOURCE, E5_SOURCE, RRFConfig
from app.search.vector_search import SearchUnavailableError


SERVICE_POLICY = "c3-frozen-pins-serialized-post-audit-v1"


class FrozenTextSearchService:
    """Dùng một instance cho mỗi cặp nguồn; caller không query nguồn riêng.

    Caller nạp frozen config bằng loader với hash đã được review, quản lý
    encoder/client một lần trong lifecycle và đóng client sau khi hết request.
    Lock bao trọn hai nguồn/audit/fusion vì Qdrant local cosine đổi RAM khi đọc.
    """

    def __init__(self, clip: CLIPTextSource, e5: E5MetadataSearchService,
                 *, frozen: FrozenRetrievalConfig):
        if not isinstance(frozen, FrozenRetrievalConfig):
            raise TypeError("frozen cần kết quả load_frozen_config.")
        if frozen.rrf_config != RRFConfig(20, 200, 200, 200):
            raise ValueError("C3 cần cấu hình W6 k=20, limits/cutoff=200.")
        self._frozen = frozen
        self._fusion = ExperimentalFusionService(clip, e5)
        self._lock = RLock()
        self._check_bindings()
        clip.assert_ready()
        e5.assert_ready()

    def _check_bindings(self):
        sources = (self._fusion.clip, self._fusion.e5)
        if tuple(pin.source for pin in self._frozen.source_bindings) != (CLIP_SOURCE, E5_SOURCE):
            raise SearchUnavailableError("frozen_source_binding_mismatch")
        for source, pin in zip(sources, self._frozen.source_bindings, strict=True):
            actual = source.provenance(SOURCE_WINDOW)
            if (any(getattr(actual, field.name) != getattr(pin, field.name)
                    for field in fields(FrozenSourceBinding))
                    or actual.candidate_limit != SOURCE_WINDOW or actual.audit_policy != AUDIT_POLICY
                    or tuple(source.asset_ids) != self._frozen.candidate_asset_ids
                    or len(source.asset_ids) != SOURCE_WINDOW):
                raise SearchUnavailableError("frozen_source_binding_mismatch")

    def search_text(self, query: str, filters: TextSearchFilters | dict) -> FusionSearchResult:
        """Trả toàn bộ ranked candidates (tối đa 200); A3 phụ trách pagination.

        ValidationError: input không hợp lệ. SearchUnavailableError: dependency,
        pins hoặc index lỗi. Không trả partial/fallback khi một nguồn lỗi.
        """
        with self._lock:
            self._check_bindings()
            result = self._fusion.search_text(query, filters, config=self._frozen.rrf_config)
            # Nguồn chạy trước cũng phải còn nguyên khi nguồn sau đã hoàn tất.
            self._fusion._same_inputs()
            self._check_bindings()
            self._fusion.clip.assert_ready()
            self._fusion.e5.assert_ready()
            parameters = {
                **result.parameters,
                "fusion_config_version": result.config_version,
                "frozen_config_version": self._frozen.config_version,
                "frozen_config_sha256": self._frozen.artifact_sha256,
                "dependency_failure_policy": "error_no_silent_fallback",
                "service_policy": SERVICE_POLICY,
            }
            version = "frozen-text-v1-" + digest(json_bytes(parameters))[:16]
            return replace(result, config_version=version, parameters=parameters)


def create_frozen_text_search_service(*, frozen: FrozenRetrievalConfig,
        clip_encoder, clip_client, e5_encoder, e5_client,
        clip_index_root: Path | None = None, clip_input_root: Path | None = None,
        e5_index_root: Path | None = None) -> FrozenTextSearchService:
    """Caller cung cấp dependencies đã nạp và các bản sao có bytes đúng pins.

    Không mở/tải model, tạo client, copy/rebuild index hoặc đổi cấu hình runtime.
    Root override chỉ đổi nơi đọc; hashes/model/index/corpus vẫn kiểm theo W6.
    Nếu dựng thất bại, caller vẫn chịu trách nhiệm đóng các clients của mình.
    """
    clip = CLIPTextSource(clip_encoder, clip_client,
        frozen.clip_index_root if clip_index_root is None else clip_index_root,
        input_root=frozen.clip_input_root if clip_input_root is None else clip_input_root)
    e5 = E5MetadataSearchService(e5_encoder, e5_client,
        frozen.e5_index_root if e5_index_root is None else e5_index_root)
    return FrozenTextSearchService(clip, e5, frozen=frozen)
