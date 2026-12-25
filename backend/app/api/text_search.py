"""Route #65: service → metadata DB → pagination → durable event."""

import inspect
import logging
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.examples import ASSET_EXAMPLE, PAGINATION_EXAMPLE, response_example
from app.core.errors import api_error
from app.core.rate_limit import RATE_LIMIT_ERROR_CODE, RATE_LIMIT_ERROR_MESSAGE, enforce_text_rate_limit
from app.core.request_logging import log_request_error
from app.core.search_timing import search_phase
from app.core.search_diagnostics import record_search_failure
from app.db.dependencies import get_db_session
from app.schemas.api import ErrorResponse
from app.schemas.text_search import LiveTextSearchRequest, LiveTextSearchResponse, TEXT_CANDIDATE_LIMIT, TextSearchCandidates
from app.schemas.clip_threshold import CLIPTextSearchRequest, CLIPTextSearchResponse, VerifiedCLIPCandidates
from app.services.clip_threshold import decide_threshold
from app.services.text_search import SearchInputError, SearchUnavailable, execute_text_search, unavailable
from app.services.search_explanation import clip_explanation

logger = logging.getLogger(__name__)

ERRORS = {
    status: {"model": ErrorResponse, **response_example({"error": {"code": code, "message": message, "details": []}})}
    for status, code, message in [
        (400, "INVALID_REQUEST", "Yêu cầu không hợp lệ."),
        (429, RATE_LIMIT_ERROR_CODE, RATE_LIMIT_ERROR_MESSAGE),
        (500, "INTERNAL_ERROR", "Lỗi máy chủ. Vui lòng thử lại sau."),
        (503, "SEARCH_UNAVAILABLE", "Dịch vụ tìm kiếm chưa sẵn sàng. Vui lòng thử lại sau."),
    ]
}
EXAMPLE = {
    "query_id": "00000000-0000-4000-8000-000000000065",
    "search_event_id": "00000000-0000-4000-8000-000000000065",
    "query": "wooden chair", "mock": False,
    "versions": {"model_version": "example-clip-revision", "index_version": "example-index",
                 "config_version": "example-top200", "dataset_snapshot": "example-snapshot"},
    "pagination": PAGINATION_EXAMPLE,
    "results": [{"rank": 1, "asset": {**ASSET_EXAMPLE, "asset_id": "example-chair", "source": "example"},
                 "score": 0.25, "score_type": "cosine", "retrieval_sources": ["clip_text_to_preview"],
                 "explanation": clip_explanation("clip_text_to_preview")}],
}
CLIP_EXAMPLE = {**EXAMPLE,
    "threshold_decision": {"state": "not_applied", "reason": "disabled", "query_language": "und",
        "policy_version": None, "signal_version": None, "threshold": None, "top1_score": None},
    "query_processing": {"original_query": "wooden chair", "input_language": "und",
        "retrieval_query": "wooden chair", "retrieval_language": "und", "mode": "disabled",
        "processor_version": None, "translator_model": None, "translator_revision": None,
        "translator_preprocessing": None, "cache_hit": False}}
router = APIRouter(prefix="/api/v1", responses=ERRORS)


def _supports_query_language(service) -> bool:
    try:
        parameters = inspect.signature(service.search_text).parameters
    except (TypeError, ValueError):
        return False
    return "query_language" in parameters or any(
        param.kind is inspect.Parameter.VAR_KEYWORD for param in parameters.values()
    )


def text_parameters(value: LiveTextSearchRequest) -> LiveTextSearchRequest:
    return value


def clip_text_parameters(value: CLIPTextSearchRequest) -> CLIPTextSearchRequest:
    return value


@search_phase('retrieval')
def retrieve_candidates(request: Request, value: Annotated[CLIPTextSearchRequest, Depends(clip_text_parameters)]) -> VerifiedCLIPCandidates:
    service = request.app.state.text_search_service
    if service is None:
        record_search_failure()
        raise unavailable()
    try:
        filters = value.filters.model_copy(deep=True)
        if _supports_query_language(service):
            result = service.search_text(
                value.query, filters, query_language=value.query_language, candidate_limit=TEXT_CANDIDATE_LIMIT,
            )
        else:
            result = service.search_text(value.query, filters, candidate_limit=TEXT_CANDIDATE_LIMIT)
        # Revalidate even a mutated/constructed Pydantic object from an adapter.
        verified = VerifiedCLIPCandidates.model_validate(
            result.model_dump() if isinstance(result, TextSearchCandidates) else result
        )
        if request.app.state.settings.c5_vi_query_enabled and (
            verified.query_processing is None or verified.query_processing.mode == "disabled"
        ):
            raise RuntimeError("missing_vi_query_provenance")
        return verified
    except SearchInputError as exc:
        raise api_error(400, exc.code, exc.message) from None
    except SearchUnavailable as exc:
        record_search_failure(exc)
        raise unavailable() from None
    except Exception as exc:
        record_search_failure(exc)
        log_request_error(logger, "Text retrieval failed", stage="text_retrieval")
        raise api_error(500, "INTERNAL_ERROR", "Lỗi máy chủ. Vui lòng thử lại sau.") from None


def text_session(request: Request, candidates: Annotated[TextSearchCandidates, Depends(retrieve_candidates)]) -> Iterator[Session]:
    # Invalid input/service readiness must be resolved before opening a DB session.
    yield from get_db_session(request)


@router.post("/search/text", response_model=CLIPTextSearchResponse, tags=["search"],
             dependencies=[Depends(enforce_text_rate_limit)],
             summary="Tìm kiếm văn bản qua search service",
             description="CLIP text-to-preview; cosine không phải phần trăm chính xác. Threshold C4 mặc định tắt. Chỉ xét top1 full precision trước phân trang khi query_language=en, filters rỗng và identity C4 khớp. Trên C5, dịch truy vấn Việt→Anh (#240) là opt-in; khi bật chỉ dịch query_language=vi, giữ query gốc, ghi query_processing và cập nhật config_version. Response luôn có threshold_decision và query_processing; lỗi dependency/dịch giữ 503, không fallback.",
             responses={200: response_example(CLIP_EXAMPLE)})
def search_text(
    request: Request,
    value: Annotated[CLIPTextSearchRequest, Depends(clip_text_parameters)],
    candidates: Annotated[VerifiedCLIPCandidates, Depends(retrieve_candidates)],
    session: Annotated[Session, Depends(text_session)],
):
    decision = decide_threshold(value, candidates, enabled=request.app.state.settings.text_threshold_enabled)
    return execute_text_search(session, value, candidates, threshold_decision=decision)
