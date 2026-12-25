"""A3 HTTP boundary: fusion → metadata → page → durable provenance/event."""

from dataclasses import asdict
from uuid import UUID

from sqlalchemy import select

from app.core.request_logging import mark_request_error
from app.core.search_diagnostics import record_search_failure
from app.core.search_timing import search_phase
from app.models import Asset
from app.schemas.api import Pagination
from app.schemas.rrf_search import RRFCandidates, RRFSearchResult, RRFTextSearchResponse, RRFVersions
from app.schemas.text_search import SearchExecutionVersions
from app.services.assets import asset_metadata
from app.services.search_events import persist_text_search_event
from app.services.text_search import SearchMetadataDrift, matches_database_filters, unavailable


def fusion_candidates(result) -> RRFCandidates:
    """No cosine cast, no fabricated combined model/index versions."""
    raw = asdict(result)
    clip = raw['sources'][0]
    versions = RRFVersions(
        model_version=f"{clip['model_id']}@{clip['model_revision']}",
        index_version=clip['index_version'], config_version=raw['config_version'],
        dataset_snapshot=raw['candidate_snapshot'],
        **{k: raw[k] for k in ('sources', 'parameters', 'source_manifest_sha256',
            'candidate_ids_sha256', 'corpus_sha256', 'recipe_version')},
    )
    if raw['score_type'] != 'rrf':
        raise ValueError('RRF result required.')
    return RRFCandidates(hits=raw['hits'], versions=versions, filters=raw['filters'])


def execute_rrf_search(session, request, candidates):
    if candidates.filters != request.filters.model_dump(exclude_none=True):
        mark_request_error("SEARCH_UNAVAILABLE", "metadata")
        record_search_failure(SearchMetadataDrift("filter_drift"), phase="metadata")
        raise unavailable()
    ids = [hit.asset_id for hit in candidates.hits]
    with search_phase('metadata'):
        assets = {} if not ids else {a.asset_id: a for a in session.scalars(select(Asset).where(Asset.asset_id.in_(ids)))}
        if len(assets) != len(ids) or any(not matches_database_filters(a, request.filters) for a in assets.values()):
            mark_request_error("SEARCH_UNAVAILABLE", "metadata")
            record_search_failure(SearchMetadataDrift("metadata_drift"), phase="metadata")
            raise unavailable()
    offset = (request.page - 1) * request.limit
    selected = candidates.hits[offset:offset + request.limit]
    total = len(ids)
    pages = (total + request.limit - 1) // request.limit
    with search_phase('response_build'):
        response = RRFTextSearchResponse(
            query_id=UUID(int=0), search_event_id=UUID(int=0), query=request.query,
            versions=candidates.versions, mock=False,
            pagination=Pagination(page=request.page, limit=request.limit, total=total, pages=pages, has_next=request.page < pages),
            results=[RRFSearchResult(**hit.model_dump(), rank=rank, asset=asset_metadata(assets[hit.asset_id]),
                score_type='rrf', retrieval_sources=[c.source for c in hit.contributions],
                explanation='Hợp nhất thứ hạng CLIP text-to-preview và E5 text-to-metadata bằng RRF; điểm không phải cosine hay phần trăm tương đồng.')
                for rank, hit in enumerate(selected, 1)],
        )
        response.model_dump_json()
    legacy = SearchExecutionVersions(**{k: getattr(candidates.versions, k) for k in SearchExecutionVersions.model_fields})
    provenance = {'schema_version': 'text-rrf-event-v1', 'score_type': 'rrf',
        'versions': candidates.versions.model_dump(mode='json'),
        'page': request.page, 'limit': request.limit, 'total': total,
        'results': [{'asset_id': h.asset_id, 'score': h.score,
                     'contributions': [c.model_dump() for c in h.contributions]} for h in selected]}
    identifier = persist_text_search_event(session, request, legacy,
        result_asset_ids=[h.asset_id for h in selected], retrieval_provenance=provenance)
    return response.model_copy(update={'query_id': identifier, 'search_event_id': identifier})
