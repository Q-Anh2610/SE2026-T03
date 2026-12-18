"""A4 HTTP + PostgreSQL with explicitly labelled retrieval fixtures."""
from copy import deepcopy
import os

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.clip_threshold_policy import POLICY
from app.core.config import Settings
from app.main import create_app
from app.models import Asset, SearchEvent
from app.schemas.clip_threshold import VerifiedCLIPCandidates
from app.services.text_search import SearchUnavailable
from scripts.asset_api_test_support import isolated_asset_database

pytestmark = pytest.mark.integration


class FixtureRetrieval:
    """Returns explicit fixed candidates; never claims semantic quality."""
    def search_text(self, query, filters, *, candidate_limit):
        if query == 'unavailable':
            raise SearchUnavailable('private dependency reason')
        source = POLICY['identity']['sources'][0]
        versions = {'model_version': source['model_id'] + '@' + source['model_revision'],
            'index_version': source['index_version'], 'config_version': source['config_version'],
            'dataset_snapshot': source['dataset_snapshot']}
        score = 0.1 if query == 'reject' else 0.26
        hits = [] if query == 'empty' else [{'asset_id': 'a', 'score': score}, {'asset_id': 'b', 'score': -0.2}]
        if query == 'missing':
            hits[1]['asset_id'] = 'missing'
        identity = deepcopy(POLICY['identity'])
        identity['filters'] = filters.model_dump(exclude_none=True)
        if query == 'mismatch':
            identity['sources'][0]['index_version'] = 'other'
        return VerifiedCLIPCandidates(hits=hits, versions=versions, identity=identity)


@pytest.fixture
def database():
    value = os.environ.get('TEST_DATABASE_URL')
    if not value:
        pytest.skip('Requires isolated PostgreSQL TEST_DATABASE_URL test_* database.')
    with isolated_asset_database(value) as db:
        db.migrate()
        with Session(db.engine) as session:
            session.add_all([Asset(asset_id=aid, source='fixture', source_id=aid, name=aid,
                category='chair', formats=['glb']) for aid in ('a', 'b')])
            session.commit()
        yield db


def client_for(db, enabled=True):
    app = create_app(Settings(_env_file=None, env='test', mock_api_enabled=False,
        text_search_source='service', text_threshold_enabled=enabled), text_search_service=FixtureRetrieval())
    app.state.db_engine = db.engine
    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize('query,extra,state,total', [
    ('chair', {}, 'accepted', 2), ('reject', {}, 'rejected_by_threshold', 0),
    ('empty', {}, 'empty_before_threshold', 0),
    ('reject', {'query_language': 'und'}, 'not_applied', 2),
    ('reject', {'query_language': 'vi'}, 'not_applied', 2),
    ('reject', {'filters': {'category': 'chair'}}, 'not_applied', 2),
    ('mismatch', {}, 'not_applied', 2),
])
def test_decision_commits_before_success_with_actual_provenance(database, query, extra, state, total):
    with client_for(database) as client:
        response = client.post('/api/v1/search/text', json={'query': query, 'query_language': 'en', **extra})
        assert response.status_code == 200, response.text
        body = response.json()
        assert body['threshold_decision']['state'] == state and body['pagination']['total'] == total
        with Session(database.engine) as reader:
            event = reader.get(SearchEvent, body['search_event_id'])
            assert event.query_text == query
            assert event.retrieval_provenance['threshold_decision'] == body['threshold_decision']
            assert event.result_asset_ids == [r['asset']['asset_id'] for r in body['results']]
        assert database.engine.pool.checkedout() == 0


def test_top1_is_query_level_before_pagination_and_retry_creates_new_event(database):
    ids = []
    with client_for(database) as client:
        for page in (1, 2, 2, 3):
            body = client.post('/api/v1/search/text', json={'query': 'chair', 'query_language': 'en', 'page': page, 'limit': 1}).json()
            assert body['threshold_decision']['state'] == 'accepted' and body['threshold_decision']['top1_score'] == 0.26
            assert body['pagination']['total'] == 2
            if page == 2:
                assert body['results'][0]['score'] == -0.2 and body['results'][0]['rank'] == 1
            ids.append(body['search_event_id'])
    assert len(set(ids)) == 4


def test_disabled_preserves_ranking_and_records_not_applied(database):
    with client_for(database, enabled=False) as client:
        body = client.post('/api/v1/search/text', json={'query': 'reject', 'query_language': 'en'}).json()
        assert body['threshold_decision']['reason'] == 'disabled' and len(body['results']) == 2


def test_error_is_not_threshold_rejection_and_db_failure_rolls_back(database):
    with client_for(database) as client:
        for payload, expected in [({'query': ' '}, 400), ({'query': 'unavailable'}, 503), ({'query': 'missing'}, 503)]:
            response = client.post('/api/v1/search/text', json={**payload, 'query_language': 'en'})
            assert response.status_code == expected and 'threshold_decision' not in response.json()
        with database.engine.begin() as conn:
            conn.execute(text("ALTER TABLE search_events ADD CONSTRAINT test_reject_threshold CHECK(query_text <> 'reject')"))
        assert client.post('/api/v1/search/text', json={'query': 'reject', 'query_language': 'en'}).status_code == 500
        with Session(database.engine) as reader:
            assert reader.scalar(select(func.count()).select_from(SearchEvent)) == 0
        assert database.engine.pool.checkedout() == 0
        assert client.post('/api/v1/search/text', json={'query': 'chair', 'query_language': 'en'}).status_code == 200
        with Session(database.engine) as reader:
            assert reader.scalar(select(func.count()).select_from(SearchEvent)) == 1
