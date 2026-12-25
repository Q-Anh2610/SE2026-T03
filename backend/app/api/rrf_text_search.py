"""Opt-in RRF route; no fallback to CLIP/mock."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.api.text_search import ERRORS, text_parameters
from app.api.examples import response_example
from app.api.rrf_examples import rrf_example
from app.core.errors import api_error
from app.core.rate_limit import enforce_text_rate_limit
from app.core.request_logging import log_request_error
from app.core.search_diagnostics import record_search_failure
from app.core.search_timing import search_phase
from app.db.dependencies import get_db_session
from app.schemas.rrf_search import RRFCandidates, RRFTextSearchResponse
from app.schemas.text_search import LiveTextSearchRequest
from app.services.rrf_text_search import execute_rrf_search, fusion_candidates
from app.services.text_search import SearchUnavailable, unavailable

logger = logging.getLogger(__name__)
router = APIRouter(prefix='/api/v1', responses=ERRORS)


@search_phase('retrieval')
def retrieve_rrf(request: Request, value: Annotated[LiveTextSearchRequest, Depends(text_parameters)]) -> RRFCandidates:
    service = request.app.state.text_search_service
    if service is None:
        record_search_failure()
        raise unavailable()
    try:
        return fusion_candidates(service.search_text(value.query, value.filters.model_copy(deep=True)))
    except SearchUnavailable as exc:
        record_search_failure(exc)
        raise unavailable() from None
    except Exception as exc:
        record_search_failure(exc)
        log_request_error(logger, 'RRF retrieval failed', stage='text_retrieval')
        raise api_error(500, 'INTERNAL_ERROR', 'Lỗi máy chủ. Vui lòng thử lại sau.') from None


def rrf_session(request: Request, candidates: Annotated[RRFCandidates, Depends(retrieve_rrf)]):
    yield from get_db_session(request)


@router.post('/search/text', response_model=RRFTextSearchResponse, tags=['search'],
    dependencies=[Depends(enforce_text_rate_limit)],
    summary='Tìm kiếm văn bản CLIP+E5/RRF (opt-in)',
    description='RRF k=20, weights 1/1, tối đa 200 asset duy nhất sau filters. Phân trang sau fusion; rank tính trong trang. Điểm RRF không phải cosine/xác suất. Sources chứa provenance cả CLIP và E5; legacy model/index chỉ CLIP. Mỗi request thành công kể cả trang rỗng/retry tạo event mới trước HTTP 200. Không fallback khi nguồn lỗi. JSON example minh họa, không phải versions runtime.',
    responses={200: response_example(rrf_example())})
def search_text(value: Annotated[LiveTextSearchRequest, Depends(text_parameters)],
                candidates: Annotated[RRFCandidates, Depends(retrieve_rrf)],
                session=Depends(rrf_session)):
    return execute_rrf_search(session, value, candidates)
