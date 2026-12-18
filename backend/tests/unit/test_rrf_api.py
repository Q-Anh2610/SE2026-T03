"""A3 fixtures/API/PostgreSQL tests; retrieval fixtures are not model evidence."""
from dataclasses import replace
import os

from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.main import create_app
from app.models import Asset, SearchEvent
from app.schemas.text_search import LiveTextSearchRequest
from app.search.experimental_text_search import FusionSearchResult, SourceProvenance
from app.search.rrf import CLIP_SOURCE, E5_SOURCE, RRFConfig, reciprocal_rank_fusion
from app.services.rrf_text_search import execute_rrf_search, fusion_candidates
from app.services.text_search import SearchUnavailable
from scripts.asset_api_test_support import isolated_asset_database


def fusion(ids=('a', 'b', 'c'), filters=None):
    config = RRFConfig(20, 200, 200, 200)
    result = reciprocal_rank_fusion(ids, ids[::-1], config=config)
    common = dict(index_version='fixture-index', config_version='fixture-config', dataset_snapshot='fixture-snapshot',
        source_manifest_sha256='a' * 64, index_manifest_ref='index-manifest.json', index_manifest_sha256='b' * 64,
        collection='fixture-collection', vector_name='vector', candidate_limit=200)
    sources = (SourceProvenance(source=CLIP_SOURCE, model_id='openai/clip-vit-base-patch32', model_revision='c' * 40, **common),
        SourceProvenance(source=E5_SOURCE, model_id='intfloat/multilingual-e5-small', model_revision='e' * 40,
            corpus_sha256='d' * 64, recipe_version='fixture-recipe', corpus_manifest_sha256='f' * 64, **common))
    return FusionSearchResult(result.hits, 'fixture-rrf-version', filters or {}, config.parameters(),
        'fixture-snapshot', 'a' * 64, 'b' * 64, 'd' * 64, 'fixture-recipe', sources, ())


def test_sources_scores_and_order_are_validated():
    result = fusion()
    candidates = fusion_candidates(result)
    assert [h.asset_id for h in candidates.hits] == ['a', 'c', 'b']
    assert candidates.versions.sources[1].model_id == 'intfloat/multilingual-e5-small'
    assert candidates.versions.config_version == result.config_version
    for bad in [replace(result, hits=result.hits[::-1]), replace(result, hits=(result.hits[0], result.hits[0])),
                replace(result, hits=(replace(result.hits[0], score=0.9),)),
                replace(result, sources=result.sources[::-1]), replace(result, score_type='cosine')]:
        with pytest.raises((ValidationError, ValueError)):
            fusion_candidates(bad)


def test_swagger_example_matches_rrf_dto():
    from app.api.rrf_examples import rrf_example
    from app.schemas.rrf_search import RRFTextSearchResponse
    response = RRFTextSearchResponse.model_validate(rrf_example())
    assert response.results[0].score_type == 'rrf'


def test_runtime_selection_and_errors_before_database():
    settings = Settings(_env_file=None, text_search_source='service', text_search_mode='rrf', mock_api_enabled=False)
    class UnavailableService:
        def search_text(self, query, filters):
            raise SearchUnavailable('secret source problem')
    app = create_app(settings, text_search_service=UnavailableService())
    with TestClient(app) as client:
        for payload in [{'query': ' '}, {'query': 'chair', 'limit': 201}, {'query': 'chair', 'filters': {'face_count_min': -1}}]:
            assert client.post('/api/v1/search/text', json=payload).status_code == 400
        response = client.post('/api/v1/search/text', json={'query': 'chair'})
        assert response.status_code == 503 and response.json()['error']['code'] == 'SEARCH_UNAVAILABLE'
        assert 'secret' not in response.text
        schema = client.get('/openapi.json').json()
        assert schema['paths']['/api/v1/search/text']['post']['responses']['200']['content']['application/json']['schema']['$ref'].endswith('RRFTextSearchResponse')
    clip = create_app(Settings(_env_file=None, text_search_source='service')).openapi()
    assert clip['paths']['/api/v1/search/text']['post']['responses']['200']['content']['application/json']['schema']['$ref'].endswith('CLIPTextSearchResponse')
    assert Settings(_env_file=None).text_search_mode == 'clip'


@pytest.fixture
def database():
    value = os.environ.get('TEST_DATABASE_URL')
    if not value:
        pytest.skip('Requires isolated PostgreSQL TEST_DATABASE_URL test_* database.')
    with isolated_asset_database(value) as db:
        db.migrate()
        with Session(db.engine) as session:
            for aid in ('a', 'b', 'c'):
                session.add(Asset(asset_id=aid, source='fixture', source_id=aid, name=aid, category='chair', formats=['glb']))
            session.commit()
        yield db


@pytest.mark.integration
def test_pages_retry_empty_commit_and_provenance(database):
    db = database
    identifiers = []
    for page, expected in [(1, ['a', 'c']), (2, ['b']), (2, ['b']), (3, [])]:
        with Session(db.engine) as session:
            response = execute_rrf_search(session, LiveTextSearchRequest(query=' chair ', page=page, limit=2), fusion_candidates(fusion()))
        assert [r.asset.asset_id for r in response.results] == expected
        assert [r.rank for r in response.results] == list(range(1, len(expected) + 1))
        assert response.pagination.total == 3
        identifiers.append(response.search_event_id)
        with Session(db.engine) as reader:
            row = reader.get(SearchEvent, response.search_event_id)
            assert row.result_asset_ids == expected
            assert row.retrieval_provenance['versions'] == response.versions.model_dump(mode='json')
            assert row.retrieval_provenance['page'] == page
    assert len(set(identifiers)) == 4 and db.engine.pool.checkedout() == 0
    with Session(db.engine) as session:
        response = execute_rrf_search(session, LiveTextSearchRequest(query='chair'), fusion_candidates(fusion(())))
        assert response.pagination.total == 0 and response.pagination.pages == 0


@pytest.mark.integration
def test_http_filters_missing_metadata_and_db_rollback(database):
    db = database
    class Service:
        def search_text(self, query, filters):
            return fusion(('missing',) if query == 'missing' else ('a', 'b', 'c'), filters.model_dump(exclude_none=True))
    app = create_app(Settings(_env_file=None, text_search_source='service', text_search_mode='rrf', mock_api_enabled=False), text_search_service=Service())
    app.state.db_engine = db.engine
    with TestClient(app) as client:
        for query, filters in [('missing', {}), ('chair', {'category': 'table'})]:
            assert client.post('/api/v1/search/text', json={'query': query, 'filters': filters}).status_code == 503
        with db.engine.begin() as connection:
            connection.execute(text("ALTER TABLE search_events ADD CONSTRAINT fixture_reject CHECK(query_text <> 'reject')"))
        assert client.post('/api/v1/search/text', json={'query': 'reject'}).status_code == 500
        assert db.engine.pool.checkedout() == 0
        good = client.post('/api/v1/search/text', json={'query': 'chair', 'filters': {'category': 'chair'}})
        assert good.status_code == 200 and good.json()['results'][0]['score_type'] == 'rrf'
        with Session(db.engine) as reader:
            assert reader.scalar(select(func.count()).select_from(SearchEvent)) == 1
        assert db.engine.pool.checkedout() == 0


def test_adapter_closes_once_and_translates_dependency_errors():
    from app.services.rrf_text_search_runtime import RRFTextSearchAdapter
    from app.search.vector_search import SearchUnavailableError
    class Resource:
        count = 0
        def close(self):
            self.count += 1
    class Service:
        def search_text(self, query, filters):
            raise SearchUnavailableError('secret')
    resource = Resource()
    adapter = RRFTextSearchAdapter(Service(), resource)
    with pytest.raises(SearchUnavailable):
        adapter.search_text('chair', {})
    adapter.close()
    adapter.close()
    assert resource.count == 1
    with pytest.raises(SearchUnavailable):
        adapter.search_text('chair', {})


def test_shutdown_waits_for_inflight_request_before_closing_clients():
    from threading import Event, Thread
    from app.services.rrf_text_search_runtime import RRFTextSearchAdapter
    entered, release, closed = Event(), Event(), Event()
    class Service:
        def search_text(self, query, filters):
            entered.set()
            if not release.wait(5):
                raise RuntimeError('test request timed out')
            assert not closed.is_set()
            return 'completed'
    class Resource:
        def close(self):
            closed.set()
    adapter = RRFTextSearchAdapter(Service(), Resource())
    results = []
    worker = Thread(target=lambda: results.append(adapter.search_text('chair', {})))
    closer = Thread(target=adapter.close)
    worker.start()
    try:
        assert entered.wait(5)
        closer.start()
        assert not closed.wait(0.05)
    finally:
        release.set()
        worker.join(5)
        if closer.ident is not None:
            closer.join(5)
    assert results == ['completed'] and closed.is_set()
    assert not worker.is_alive() and not closer.is_alive()


def test_bootstrap_closes_both_clients_on_encoder_failure(monkeypatch):
    from types import SimpleNamespace
    import app.services.rrf_text_search_runtime as runtime
    import app.search.frozen_retrieval_config as loader
    clients = []
    class Client:
        closed = False
        def close(self):
            self.closed = True
    def open_client(*args):
        client = Client()
        clients.append(client)
        return client
    from pathlib import Path
    monkeypatch.setattr(loader, 'load_frozen_config', lambda *a, **k: SimpleNamespace(clip_index_root=Path('clip'), e5_index_root=Path('e5')))
    monkeypatch.setattr(runtime, 'open_private_client', open_client)
    def fail():
        raise RuntimeError('missing weights')
    monkeypatch.setattr(runtime, 'load_rrf_encoders', fail)
    assert runtime.build_rrf_service(Settings(_env_file=None)) is None
    assert len(clients) == 2 and all(c.closed for c in clients)


@pytest.mark.integration
def test_migration_preserves_legacy_events_and_downgrade(database):
    from alembic import command
    from alembic.config import Config
    from pathlib import Path
    configuration = Config(str(Path(__file__).resolve().parents[2] / 'alembic.ini'))
    with database.engine.begin() as connection:
        configuration.attributes['connection'] = connection
        command.downgrade(configuration, '0004')
        connection.execute(text("INSERT INTO search_events (search_event_id,query_type,query_text,model_version,index_version,config_version) VALUES(gen_random_uuid(),'text','legacy','clip-legacy','index-legacy','config-legacy')"))
        command.upgrade(configuration, 'head')
        row = connection.execute(text("SELECT query_text,retrieval_provenance FROM search_events")).one()
        assert tuple(row) == ('legacy', None)
        command.check(configuration)
        command.downgrade(configuration, '0004')
        assert connection.scalar(text('SELECT query_text FROM search_events')) == 'legacy'
        command.upgrade(configuration, 'head')
