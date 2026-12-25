"""Điều phối HTTP/DB cho #65; không triển khai encoder hoặc retrieval của #60."""

from typing import Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.core.request_logging import mark_request_error
from app.core.search_diagnostics import record_search_failure
from app.core.search_timing import search_phase
from app.models import Asset
from app.schemas.api import Pagination
from app.schemas.text_search import (
    LiveSearchResult, LiveTextSearchRequest, LiveTextSearchResponse, TextSearchCandidates, TextSearchFilters,
)
from app.services.assets import asset_metadata
from app.services.search_events import persist_text_search_event
from app.services.search_events import persist_image_search_event
from app.schemas.image_search import LiveImageSearchRequest, LiveImageSearchResponse
from app.services.search_explanation import clip_explanation


class SearchUnavailable(RuntimeError):
    """Adapter #60 raise khi dependency/index thiếu hoặc không tương thích."""


class SearchAdapterClosed(SearchUnavailable):
    """Adapter đã đóng trong quá trình shutdown."""


class SearchLockTimeout(SearchUnavailable):
    """Chờ shared lock vượt ngưỡng APP_SEARCH_LOCK_TIMEOUT_SECONDS."""


class SearchMetadataDrift(SearchUnavailable):
    """Ứng viên Qdrant lệch metadata/filters PostgreSQL."""


class SearchInputError(ValueError):
    """Lỗi input xác định do người dùng (map sang 400 thay vì 503)."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


class TextSearchService(Protocol):
    def search_text(
        self, query: str, filters: TextSearchFilters, *, candidate_limit: int = 200,
    ) -> TextSearchCandidates: ...


def unavailable():
    return api_error(503, "SEARCH_UNAVAILABLE", "Dịch vụ tìm kiếm chưa sẵn sàng. Vui lòng thử lại sau.")


def matches_database_filters(asset: Asset, filters: TextSearchFilters) -> bool:
    """Kiểm tra phòng vệ payload index cũ/sai; không âm thầm lọc mất candidate."""
    for field in ("category", "license"):
        value = getattr(filters, field)
        if value is not None and getattr(asset, field) != value:
            return False
    if filters.format is not None and filters.format not in asset.formats:
        return False
    if filters.face_count_min is not None and (asset.face_count is None or asset.face_count < filters.face_count_min):
        return False
    if filters.face_count_max is not None and (asset.face_count is None or asset.face_count > filters.face_count_max):
        return False
    return True


def execute_text_search(
    session: Session, request: LiveTextSearchRequest, candidates: TextSearchCandidates,
    *, threshold_decision=None,
) -> LiveTextSearchResponse:
    return execute_search(session, request, candidates, threshold_decision=threshold_decision)


def execute_search(
    session: Session, request: LiveTextSearchRequest | LiveImageSearchRequest,
    candidates: TextSearchCandidates,
    *, threshold_decision=None,
) -> LiveTextSearchResponse:
    image_search = isinstance(request, LiveImageSearchRequest)
    ids = [hit.asset_id for hit in candidates.hits]
    with search_phase('metadata'):
        assets = {} if not ids else {
            asset.asset_id: asset for asset in session.scalars(select(Asset).where(Asset.asset_id.in_(ids)))
        }
        if len(assets) != len(ids) or any(not matches_database_filters(asset, request.filters) for asset in assets.values()):
            mark_request_error("SEARCH_UNAVAILABLE", "metadata")
            record_search_failure(SearchMetadataDrift("metadata_drift"), phase="metadata")
            raise unavailable()

    visible_hits = [] if threshold_decision is not None and threshold_decision.state == 'rejected_by_threshold' else candidates.hits
    total = len(visible_hits)
    pages = (total + request.limit - 1) // request.limit
    offset = (request.page - 1) * request.limit
    selected = visible_hits[offset:offset + request.limit] if offset < total else []
    # Kiểm tra mapping + response trước commit. UUID tạm chỉ tồn tại nội bộ,
    # sau commit thay đúng hai trường ID bằng UUID do persistence cấp.
    response_model = LiveImageSearchResponse if image_search else LiveTextSearchResponse
    query_processing = None
    if threshold_decision is not None:
        from app.schemas.clip_threshold import CLIPTextSearchResponse, QueryProcessingProvenance
        if image_search:
            raise ValueError('CLIP text threshold is not an image policy.')
        response_model = CLIPTextSearchResponse
        query_processing = getattr(candidates, 'query_processing', None)
        if query_processing is None:
            input_language = getattr(request, 'query_language', 'und')
            query_processing = QueryProcessingProvenance(
                original_query=request.query,
                input_language=input_language,
                retrieval_query=request.query,
                retrieval_language=input_language,
                mode='disabled',
            )
    explanation = clip_explanation(response_model.retrieval_source)
    with search_phase('response_build'):
        response = response_model(
            query_id=UUID(int=0), search_event_id=UUID(int=0),
            query=request.query_image_ref if image_search else request.query,
            results=[LiveSearchResult(
                rank=rank, asset=asset_metadata(assets[hit.asset_id]), score=hit.score,
                retrieval_sources=[response_model.retrieval_source],
                score_type="cosine", explanation=explanation,
            ) for rank, hit in enumerate(selected, 1)],
            versions=candidates.versions,
            pagination=Pagination(page=request.page, limit=request.limit, total=total, pages=pages,
                                  has_next=request.page < pages), mock=False,
            **({'threshold_decision': threshold_decision, 'query_processing': query_processing}
               if threshold_decision is not None else {}),
        )
        response.model_dump_json()  # Serialization cũng phải hợp lệ trước khi ghi event.
    persist = persist_image_search_event if image_search else persist_text_search_event
    kwargs = {}
    if threshold_decision is not None:
        kwargs['retrieval_provenance'] = {'schema_version': 'clip-threshold-event-v1',
            'threshold_decision': threshold_decision.model_dump(mode='json'),
            'query_processing': query_processing.model_dump(mode='json'),
            'retrieval_identity': getattr(candidates, 'identity', None),
            'candidate_count_before_threshold': len(ids),
            'page': request.page, 'limit': request.limit, 'total': total}
        request = LiveTextSearchRequest.model_validate(request.model_dump(include=set(LiveTextSearchRequest.model_fields)))
    identifier = persist(session, request, candidates.versions,
        result_asset_ids=[result.asset.asset_id for result in response.results], **kwargs)
    return response.model_copy(update={"query_id": identifier, "search_event_id": identifier})
