"""Timing tại biên API/DB; retrieval và session là fixtures được ghi rõ."""

from io import BytesIO
import json
import logging

from fastapi.testclient import TestClient
from PIL import Image
import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.main import create_app
from app.schemas.text_search import TextSearchCandidates, SearchExecutionVersions
from app.services.text_search import SearchUnavailable
from app.core.request_logging import current_trace, RequestTrace
from app.core.search_timing import search_phase
from types import SimpleNamespace

PRIVATE = 'private-query-147-never-log'
VERSIONS = SearchExecutionVersions(model_version='fixture-147-model', index_version='fixture-147-index',
    config_version='fixture-147-config', dataset_snapshot='fixture-147-snapshot')


class FixtureService:
    def __init__(self, failure=None):
        self.failure = failure

    def search_text(self, *_args, **_kwargs):
        if self.failure:
            raise self.failure
        return TextSearchCandidates(hits=[], versions=VERSIONS)

    search_image = search_text


class FixtureSession:
    new, dirty, deleted = (), (), ()

    def __init__(self, fails=False):
        self.fails, self.commits, self.rollbacks = fails, 0, 0

    def add(self, value):
        pass

    def commit(self):
        self.commits += 1
        if self.fails:
            raise SQLAlchemyError(PRIVATE)

    def rollback(self):
        self.rollbacks += 1


@pytest.fixture
def capture(caplog, monkeypatch):
    logger = logging.getLogger('app.request')
    monkeypatch.setattr(logger, 'handlers', [*[h for h in logger.handlers if h is not caplog.handler], caplog.handler])
    return caplog


@pytest.mark.parametrize('kind', ['text', 'image'])
@pytest.mark.parametrize('failure,status', [(None, 200), ('unavailable', 503), ('unexpected', 500), ('commit', 500)])
def test_phase_summary_keeps_contract_privacy_and_failure_boundary(kind, failure, status, capture, monkeypatch):
    service = FixtureService(SearchUnavailable(PRIVATE) if failure == 'unavailable' else
        RuntimeError(PRIVATE) if failure == 'unexpected' else None)
    app = create_app(Settings(_env_file=None, env='test', text_search_source='service',
        image_search_source='service', feedback_source='database'),
        text_search_service=service, image_search_service=service)
    session = FixtureSession(fails=failure == 'commit')
    def db(_request):
        yield session
    monkeypatch.setattr('app.api.text_search.get_db_session', db)
    monkeypatch.setattr('app.api.image_search.get_db_session', db)
    with TestClient(app) as client:
        if kind == 'text':
            response = client.post('/api/v1/search/text', json={'query': PRIVATE})
        else:
            image = BytesIO()
            Image.new('RGB', (4, 4), 'blue').save(image, format='PNG')
            response = client.post('/api/v1/search/image', files={'image': (PRIVATE + '.png', image.getvalue(), 'image/png')})
    assert response.status_code == status
    records = [json.loads(r.getMessage()) for r in capture.records if r.name == 'app.request']
    row, = [r for r in records if r['event'] == 'request.completed']
    phases = row['search_phases_ms']
    assert row['request_id'] == response.headers['X-Request-ID']
    assert 'retrieval' in phases and all(v >= 0 for v in phases.values())
    if kind == 'image':
        assert 'image_validation' in phases
    if failure in ('unavailable', 'unexpected'):
        assert 'retrieval' in row['search_failed_phases'] and 'event_commit' not in phases
        assert session.commits == 0
    elif failure == 'commit':
        assert row['search_failed_phases'] == ['event_commit']
        assert session.rollbacks == 1
    else:
        assert {'metadata', 'response_build', 'event_commit'} <= phases.keys()
        assert row['search_failed_phases'] == []
        assert response.json()['mock'] is False and response.json()['results'] == []
        assert response.json()['query_id'] == response.json()['search_event_id']
    assert PRIVATE not in capture.text


def test_db_engine_error_does_not_report_metadata_or_commit(capture, monkeypatch):
    service = FixtureService()
    app = create_app(Settings(_env_file=None, env='test', text_search_source='service'), text_search_service=service)
    def fail(_settings):
        raise SQLAlchemyError(PRIVATE)
    # Engine có thể được tạo từ lifespan #160; mô phỏng lỗi ở cả startup
    # và lần request thử lại, không phụ thuộc credentials của máy chạy test.
    monkeypatch.setattr('app.db.session.create_db_engine', fail)
    monkeypatch.setattr('app.db.dependencies.create_db_engine', fail)
    with TestClient(app) as client:
        response = client.post('/api/v1/search/text', json={'query': PRIVATE})
    assert response.status_code == 500
    rows = [json.loads(r.getMessage()) for r in capture.records if r.name == 'app.request']
    row, = [r for r in rows if r['event'] == 'request.completed']
    assert set(row['search_phases_ms']) == {'retrieval', 'db_engine'}
    assert row['search_failed_phases'] == ['db_engine']
    assert app.state.db_engine is None and PRIVATE not in capture.text


def test_phase_clock_aggregation_exception_and_noop_boundaries(monkeypatch):
    import app.core.search_timing as module
    scope = {'route': SimpleNamespace(path='/api/v1/search/text')}
    trace = RequestTrace(scope, 'fixture-request-id', 0)
    ticks = iter([1.0, 1.1, 2.0, 2.2])
    monkeypatch.setattr(module, 'perf_counter', lambda: next(ticks))
    token = current_trace.set(trace)
    try:
        with search_phase('retrieval'):
            pass
        with pytest.raises(RuntimeError), search_phase('retrieval'):
            raise RuntimeError(PRIVATE)
        assert trace.search_phases_ms == {'retrieval': 300.0}
        assert trace.search_failed_phases == ['retrieval']
        with pytest.raises(ValueError):
            with search_phase(PRIVATE):
                pass
    finally:
        current_trace.reset(token)
    with search_phase('metadata'):
        pass  # Không có context, không gọi clock và không tạo log.
    assert current_trace.get() is None
    trace.scope['route'] = SimpleNamespace(path='/healthz')
    token = current_trace.set(trace)
    try:
        with search_phase('metadata'):
            pass  # Route khác không thu timing, dù có context.
        assert 'metadata' not in trace.search_phases_ms
    finally:
        current_trace.reset(token)


def test_concurrent_requests_do_not_share_phase_state(capture):
    from concurrent.futures import ThreadPoolExecutor
    service = FixtureService(SearchUnavailable(PRIVATE))
    app = create_app(Settings(_env_file=None, env='test', text_search_source='service'), text_search_service=service)
    with TestClient(app) as client, ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(lambda _: client.post('/api/v1/search/text', json={'query': PRIVATE}), range(12)))
        assert client.get('/healthz').json() == {'status': 'ok'}
    rows = [json.loads(r.getMessage()) for r in capture.records if r.name == 'app.request']
    rows = [r for r in rows if r['event'] == 'request.completed']
    searches = [r for r in rows if 'search_phases_ms' in r]
    assert len(searches) == 12
    assert {r['request_id'] for r in searches} == {r.headers['X-Request-ID'] for r in responses}
    assert all(set(r['search_phases_ms']) == {'retrieval'} and r['search_failed_phases'] == ['retrieval'] for r in searches)
    health, = [r for r in rows if r['route'] == '/healthz']
    assert 'search_phases_ms' not in health
    assert current_trace.get() is None and PRIVATE not in capture.text
