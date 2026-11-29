"""Integration-overlay fixture check only; requires #159 search_timing module."""
from concurrent.futures import ThreadPoolExecutor
import json
import logging

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
import pytest

from app.core.request_logging import RequestLoggingMiddleware, current_trace
from app.core.search_timing import search_phase
from app.search.retrieval_timing import current_retrieval_timings, retrieval_phase


@pytest.mark.parametrize('fail', [False, True])
def test_combined_phase_fields_request_id_privacy_and_reset(caplog, fail):
    app = FastAPI()
    app.add_middleware(RequestLoggingMiddleware)
    @app.post('/api/v1/search/text')
    def search():
        assert current_trace.get() is not None
        try:
            with search_phase('retrieval'), retrieval_phase('text_forward'):
                if fail:
                    raise RuntimeError('private-never-log')
                return {'ok': True}
        except RuntimeError:
            raise HTTPException(503, 'Unavailable') from None
    logger = logging.getLogger('app.request')
    logger.addHandler(caplog.handler)
    try:
        with TestClient(app) as client, ThreadPoolExecutor(max_workers=3) as pool:
            responses = list(pool.map(lambda _: client.post('/api/v1/search/text'), range(6)))
    finally:
        logger.removeHandler(caplog.handler)
    rows = [json.loads(r.getMessage()) for r in caplog.records if r.name == 'app.request']
    rows = [r for r in rows if r['event'] == 'request.completed']
    assert len(rows) == 6
    assert {r['request_id'] for r in rows} == {r.headers['X-Request-ID'] for r in responses}
    assert all(r['status'] == (503 if fail else 200) for r in rows)
    for row in rows:
        assert set(row['search_phases_ms']) == {'retrieval'}
        assert set(row['retrieval_phases_ms']) == {'text_forward'}
        assert row['search_failed_phases'] == (['retrieval'] if fail else [])
        assert row['retrieval_failed_phases'] == (['text_forward'] if fail else [])
        assert row['retrieval_phase_calls'] == {'text_forward': 1}
    assert current_trace.get() is None
    assert current_retrieval_timings.get() is None
    assert 'private-never-log' not in caplog.text
