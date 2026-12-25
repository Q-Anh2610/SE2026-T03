"""#252: 503 root-cause diagnostics, Qdrant/lock timeout config, and concurrent burst tests."""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import logging
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import UUID

from fastapi.testclient import TestClient
from PIL import Image
from pydantic import ValidationError
import pytest

from app.api.image_search import image_session
from app.api.rrf_text_search import rrf_session
from app.api.text_search import text_session
from app.core.config import Settings
from app.core.rate_limit import SearchRateLimiter
from app.main import create_app
from app.schemas.text_search import SearchExecutionVersions, TextSearchCandidates, TextSearchHit
from app.services import rrf_text_search as rrf_service
from app.services import text_search as text_service
from app.services import text_search_runtime as runtime
from app.services.c5_search_runtime import C5SearchAdapter
from app.services.text_search_runtime import CLIPTextSearchAdapter
from backend.tests.unit.test_rrf_api import fusion


def png_bytes() -> bytes:
    buf = BytesIO()
    with Image.new("RGB", (4, 4), color=(10, 20, 30)) as image:
        image.save(buf, format="PNG")
    return buf.getvalue()


def fake_asset(asset_id="asset-1", category="chair"):
    return SimpleNamespace(
        asset_id=asset_id,
        name="Wooden Chair",
        source="fixture",
        description=None,
        category=category,
        tags=["wood"],
        formats=["glb"],
        face_count=100,
        thumbnail_path=None,
        source_url=None,
        author=None,
        license="CC-BY-4.0",
    )


def fake_versions():
    return SearchExecutionVersions(
        model_version="clip-fixture-rev",
        index_version="index-fixture-v1",
        config_version="clip-text-exact-all-filtered-v1-k200",
        dataset_snapshot="snapshot-fixture-v1",
    )


@pytest.fixture
def capture(caplog, monkeypatch):
    logger = logging.getLogger("app.request")
    monkeypatch.setattr(
        logger, "handlers", [*[h for h in logger.handlers if h is not caplog.handler], caplog.handler],
    )
    return caplog


def summaries(capture):
    return [
        json.loads(record.getMessage())
        for record in capture.records
        if record.name == "app.request" and json.loads(record.getMessage())["event"] == "request.completed"
    ]


def test_qdrant_and_lock_timeout_settings_defaults_and_bounds():
    defaults = Settings(_env_file=None)
    assert defaults.qdrant_http_timeout_seconds == 10.0
    assert defaults.search_lock_timeout_seconds is None

    custom = Settings(_env_file=None, qdrant_http_timeout_seconds=15.0, search_lock_timeout_seconds=12.5)
    assert custom.qdrant_http_timeout_seconds == 15.0
    assert custom.search_lock_timeout_seconds == 12.5

    for bad in (
        {"qdrant_http_timeout_seconds": 0.5},
        {"qdrant_http_timeout_seconds": 61.0},
        {"search_lock_timeout_seconds": 0.0},
        {"search_lock_timeout_seconds": -1.0},
        {"search_lock_timeout_seconds": 301.0},
    ):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, **bad)


def test_open_client_uses_configured_qdrant_http_timeout(monkeypatch):
    captured = {}

    def fake_qdrant_client(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(**kwargs)

    monkeypatch.setattr("qdrant_client.QdrantClient", fake_qdrant_client)
    settings = Settings(_env_file=None, text_qdrant_url="http://127.0.0.1:6333", qdrant_http_timeout_seconds=15.0)
    runtime.open_client(settings)
    assert captured["url"] == "http://127.0.0.1:6333"
    assert captured["timeout"] == 15.0


def test_concurrent_burst_serializes_cleanly_within_limit_and_separates_429_from_503(monkeypatch, capture):
    class SlowInner:
        def search_text(self, query, filters, *, candidate_limit=200):
            return TextSearchCandidates(
                hits=[TextSearchHit(asset_id="asset-1", score=0.4)],
                versions=fake_versions(),
            )

        search_image = search_text

    adapter = CLIPTextSearchAdapter(SlowInner(), SimpleNamespace(close=lambda: None))
    assets = [fake_asset()]
    events = []
    monkeypatch.setattr(
        text_service,
        "persist_text_search_event",
        lambda *a, **kw: (events.append(1) or UUID(int=len(events))),
    )

    settings = Settings(_env_file=None, env="test", mock_api_enabled=False, text_search_source="service")
    limiter = SearchRateLimiter(enabled=True, window_seconds=60, text_limit=6, image_limit=6)
    app = create_app(settings, text_search_service=adapter, rate_limiter=limiter)
    app.state.db_engine = Mock()
    app.dependency_overrides[text_session] = lambda: (yield SimpleNamespace(scalars=lambda stmt: iter(assets)))

    with TestClient(app) as client, ThreadPoolExecutor(max_workers=6) as pool:
        responses = list(pool.map(lambda i: client.post("/api/v1/search/text", json={"query": f"chair {i}"}), range(10)))

    statuses = [r.status_code for r in responses]
    assert statuses.count(200) == 6
    assert statuses.count(429) == 4
    assert statuses.count(503) == 0
    assert len(events) == 6
    assert len({r.headers["X-Request-ID"] for r in responses}) == 10
    logs = summaries(capture)
    assert sum(1 for row in logs if row["status"] == 429 and row["stage"] == "rate_limit") == 4
    assert all("search_failure" not in row for row in logs if row["status"] == 200)


def test_bounded_lock_wait_timeout_returns_503_with_lock_wait_diagnostics(monkeypatch, capture):
    entered, release = Event(), Event()

    class BlockingInner:
        def search_text(self, query, filters, *, candidate_limit=200):
            entered.set()
            assert release.wait(5)
            return TextSearchCandidates(
                hits=[TextSearchHit(asset_id="asset-1", score=0.4)],
                versions=fake_versions(),
            )

    adapter = CLIPTextSearchAdapter(
        BlockingInner(), SimpleNamespace(close=lambda: None), lock_timeout_seconds=0.05,
    )
    assets = [fake_asset()]
    monkeypatch.setattr(text_service, "persist_text_search_event", lambda *a, **kw: UUID(int=1))
    settings = Settings(
        _env_file=None, env="test", mock_api_enabled=False,
        text_search_source="service", rate_limit_enabled=False,
    )
    app = create_app(settings, text_search_service=adapter)
    app.state.db_engine = Mock()
    app.dependency_overrides[text_session] = lambda: (yield SimpleNamespace(scalars=lambda stmt: iter(assets)))

    with TestClient(app) as client, ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(client.post, "/api/v1/search/text", json={"query": "first"})
        assert entered.wait(5)
        second = client.post("/api/v1/search/text", json={"query": "second"})
        release.set()
        first_res = first.result(timeout=5)

    assert first_res.status_code == 200
    assert second.status_code == 503
    assert second.json()["error"]["code"] == "SEARCH_UNAVAILABLE"
    rows = {r["request_id"]: r for r in summaries(capture)}
    failed = rows[second.headers["X-Request-ID"]]
    assert failed["search_failure"] == {"category": "timeout", "phase": "adapter_lock_wait"}
    assert "adapter_lock_wait" in failed["retrieval_failed_phases"]


def test_closed_adapter_records_service_closed_category(capture, monkeypatch):
    adapter = CLIPTextSearchAdapter(SimpleNamespace(), SimpleNamespace(close=lambda: None))
    adapter.close()
    forbidden_db = Mock(side_effect=AssertionError("Closed adapter must not open DB"))
    monkeypatch.setattr("app.api.text_search.get_db_session", forbidden_db)

    settings = Settings(
        _env_file=None, env="test", mock_api_enabled=False,
        text_search_source="service", rate_limit_enabled=False,
    )
    app = create_app(settings, text_search_service=adapter)
    with TestClient(app) as client:
        response = client.post("/api/v1/search/text", json={"query": "chair"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SEARCH_UNAVAILABLE"
    failed = summaries(capture)[0]
    assert failed["search_failure"] == {"category": "service_closed", "phase": "unknown"}
    forbidden_db.assert_not_called()


@pytest.mark.parametrize("mode", ["clip_missing", "clip_filter_drift", "rrf_missing"])
def test_metadata_drift_503_records_metadata_stage_and_category(monkeypatch, capture, mode):
    persist_mock = Mock(side_effect=AssertionError("Metadata drift must not persist event"))
    monkeypatch.setattr(text_service, "persist_text_search_event", persist_mock)
    monkeypatch.setattr(rrf_service, "persist_text_search_event", persist_mock)

    if mode == "rrf_missing":
        class FakeRRF:
            def search_text(self, query, filters):
                return fusion(ids=("asset-1",))

        settings = Settings(
            _env_file=None, env="test", mock_api_enabled=False,
            text_search_source="service", text_search_mode="rrf", rate_limit_enabled=False,
        )
        app = create_app(settings, text_search_service=FakeRRF())
        app.state.db_engine = Mock()
        app.dependency_overrides[rrf_session] = lambda: (yield SimpleNamespace(scalars=lambda stmt: iter([])))
        payload = {"query": "chair"}
    else:
        class FakeCLIP:
            def search_text(self, query, filters, *, candidate_limit=200):
                return TextSearchCandidates(
                    hits=[TextSearchHit(asset_id="asset-1", score=0.4)],
                    versions=fake_versions(),
                )

        settings = Settings(
            _env_file=None, env="test", mock_api_enabled=False,
            text_search_source="service", rate_limit_enabled=False,
        )
        app = create_app(settings, text_search_service=FakeCLIP())
        app.state.db_engine = Mock()
        returned = [] if mode == "clip_missing" else [fake_asset(category="table")]
        app.dependency_overrides[text_session] = lambda: (yield SimpleNamespace(scalars=lambda stmt: iter(returned)))
        payload = {"query": "chair", "filters": {"category": "chair"}} if mode == "clip_filter_drift" else {"query": "chair"}

    with TestClient(app) as client:
        response = client.post("/api/v1/search/text", json=payload)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SEARCH_UNAVAILABLE"
    failed = summaries(capture)[0]
    assert failed["stage"] == "metadata"
    assert failed["search_failure"] == {"category": "metadata_drift", "phase": "metadata"}
    persist_mock.assert_not_called()
