"""#252 PostgreSQL integration: concurrent 200/429 durability and 503 diagnostics/cleanup."""

from concurrent.futures import ThreadPoolExecutor
import json
import logging
import os
from threading import Event
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.rate_limit import SearchRateLimiter
from app.main import create_app
from app.models import Asset, SearchEvent
from app.schemas.text_search import SearchExecutionVersions, TextSearchCandidates, TextSearchHit
from app.services.text_search_runtime import CLIPTextSearchAdapter
from scripts.asset_api_test_support import isolated_asset_database

pytestmark = pytest.mark.integration


def fixture_versions():
    return SearchExecutionVersions(
        model_version="fixture-252-model",
        index_version="fixture-252-index",
        config_version="clip-text-exact-all-filtered-v1-k200",
        dataset_snapshot="fixture-252-snapshot",
    )


@pytest.fixture
def database():
    value = os.environ.get("TEST_DATABASE_URL")
    if not value:
        pytest.skip("Set TEST_DATABASE_URL to an isolated PostgreSQL test_* database.")
    with isolated_asset_database(value) as db:
        db.migrate()
        with Session(db.engine) as session:
            session.add(Asset(
                asset_id="a1", source="fixture", source_id="a1",
                name="Wooden Chair", category="chair", formats=["glb"],
            ))
            session.commit()
        yield db


@pytest.fixture
def capture(caplog, monkeypatch):
    logger = logging.getLogger("app.request")
    monkeypatch.setattr(
        logger, "handlers", [*[h for h in logger.handlers if h is not caplog.handler], caplog.handler],
    )
    return caplog


def summaries(capture):
    return [
        json.loads(r.getMessage())
        for r in capture.records
        if r.name == "app.request" and json.loads(r.getMessage())["event"] == "request.completed"
    ]


def test_concurrent_burst_commits_only_allowed_events_and_returns_pool_clean(database, capture):
    class Inner:
        def search_text(self, query, filters, *, candidate_limit=200):
            return TextSearchCandidates(
                hits=[TextSearchHit(asset_id="a1", score=0.45)],
                versions=fixture_versions(),
            )

    adapter = CLIPTextSearchAdapter(Inner(), SimpleNamespace(close=lambda: None))
    limiter = SearchRateLimiter(enabled=True, window_seconds=60, text_limit=5, image_limit=5)
    app = create_app(
        Settings(_env_file=None, env="test", mock_api_enabled=False, text_search_source="service"),
        text_search_service=adapter,
        rate_limiter=limiter,
    )
    app.state.db_engine = database.engine

    with TestClient(app) as client, ThreadPoolExecutor(max_workers=5) as pool:
        responses = list(pool.map(lambda i: client.post("/api/v1/search/text", json={"query": f"chair {i}"}), range(8)))

    statuses = [r.status_code for r in responses]
    assert statuses.count(200) == 5
    assert statuses.count(429) == 3
    assert statuses.count(503) == 0
    assert database.engine.pool.checkedout() == 0
    with Session(database.engine) as reader:
        assert reader.scalar(select(func.count()).select_from(SearchEvent)) == 5


def test_metadata_drift_and_lock_timeout_503_commit_zero_events_with_diagnostics(database, capture):
    entered, release = Event(), Event()

    class Inner:
        def search_text(self, query, filters, *, candidate_limit=200):
            if query == "hold":
                entered.set()
                assert release.wait(5)
                return TextSearchCandidates(
                    hits=[TextSearchHit(asset_id="a1", score=0.4)],
                    versions=fixture_versions(),
                )
            hit_id = "missing-in-db" if query == "missing" else "a1"
            return TextSearchCandidates(
                hits=[TextSearchHit(asset_id=hit_id, score=0.4)],
                versions=fixture_versions(),
            )

    adapter = CLIPTextSearchAdapter(
        Inner(), SimpleNamespace(close=lambda: None), lock_timeout_seconds=0.05,
    )
    app = create_app(
        Settings(
            _env_file=None, env="test", mock_api_enabled=False,
            text_search_source="service", rate_limit_enabled=False,
        ),
        text_search_service=adapter,
    )
    app.state.db_engine = database.engine

    with TestClient(app) as client:
        drift_missing = client.post("/api/v1/search/text", json={"query": "missing"})
        drift_filter = client.post("/api/v1/search/text", json={"query": "chair", "filters": {"category": "table"}})
        assert drift_missing.status_code == 503
        assert drift_filter.status_code == 503
        assert database.engine.pool.checkedout() == 0
        with Session(database.engine) as reader:
            assert reader.scalar(select(func.count()).select_from(SearchEvent)) == 0

        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(client.post, "/api/v1/search/text", json={"query": "hold"})
            assert entered.wait(5)
            timed_out = client.post("/api/v1/search/text", json={"query": "blocked"})
            release.set()
            assert first.result(timeout=5).status_code == 200

        assert timed_out.status_code == 503
        assert database.engine.pool.checkedout() == 0
        with Session(database.engine) as reader:
            assert reader.scalar(select(func.count()).select_from(SearchEvent)) == 1

    by_id = {row["request_id"]: row for row in summaries(capture)}
    for res in (drift_missing, drift_filter):
        row = by_id[res.headers["X-Request-ID"]]
        assert row["stage"] == "metadata"
        assert row["search_failure"] == {"category": "metadata_drift", "phase": "metadata"}
    timeout_row = by_id[timed_out.headers["X-Request-ID"]]
    assert timeout_row["search_failure"] == {"category": "timeout", "phase": "adapter_lock_wait"}
