"""Unit & ASGI tests cho rate limiting (#248) trên search text/image; không cần model/DB."""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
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
from app.schemas.api import ErrorResponse
from app.schemas.text_search import SearchExecutionVersions, TextSearchCandidates, TextSearchHit
from app.services import rrf_text_search as rrf_service
from app.services import text_search as text_service
from backend.tests.unit.test_rrf_api import fusion


def png_bytes() -> bytes:
    buf = BytesIO()
    with Image.new("RGB", (4, 4), color=(12, 34, 56)) as image:
        image.save(buf, format="PNG")
    return buf.getvalue()


def fake_asset():
    return SimpleNamespace(
        asset_id="asset-1",
        name="Wooden Chair",
        source="fixture",
        description=None,
        category="chair",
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


def test_rate_limit_settings_defaults_and_bounds():
    defaults = Settings(_env_file=None)
    assert defaults.rate_limit_enabled is True
    assert defaults.rate_limit_window_seconds == 60
    assert defaults.rate_limit_text_requests == 60
    assert defaults.rate_limit_image_requests == 20
    assert defaults.rate_limit_trust_proxy_headers is False

    for bad in (
        {"rate_limit_window_seconds": 0},
        {"rate_limit_window_seconds": 3601},
        {"rate_limit_text_requests": 0},
        {"rate_limit_image_requests": -1},
        {"rate_limit_text_requests": 10001},
    ):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, **bad)


def test_sliding_window_limiter_counts_resets_isolates_buckets_and_bounds_memory():
    now = [100.0]
    limiter = SearchRateLimiter(
        enabled=True,
        window_seconds=10,
        text_limit=2,
        image_limit=1,
        clock=lambda: now[0],
        max_keys=3,
    )

    d1 = limiter.check("text", "10.0.0.1")
    assert d1.allowed and d1.remaining == 1 and d1.retry_after == 0 and d1.reset_after == 10
    now[0] = 103.2
    d2 = limiter.check("text", "10.0.0.1")
    assert d2.allowed and d2.remaining == 0
    d3 = limiter.check("text", "10.0.0.1")
    assert not d3.allowed and d3.remaining == 0 and d3.retry_after == 7

    # Image bucket and other client IPs are independent.
    assert limiter.check("image", "10.0.0.1").allowed is True
    assert limiter.check("image", "10.0.0.1").allowed is False
    assert limiter.check("text", "10.0.0.2").allowed is True

    # Advancing past the oldest timestamp frees one slot.
    now[0] = 110.0
    d4 = limiter.check("text", "10.0.0.1")
    assert d4.allowed and d4.remaining == 0

    # Memory cap evicts oldest keys without failing.
    for idx in range(10):
        limiter.check("text", f"192.168.1.{idx}")
    assert len(limiter._buckets) <= 3


def test_limiter_is_thread_safe_under_concurrent_burst():
    limiter = SearchRateLimiter(enabled=True, window_seconds=60, text_limit=5, image_limit=2)
    with ThreadPoolExecutor(max_workers=8) as pool:
        decisions = list(pool.map(lambda _: limiter.check("text", "127.0.0.1"), range(20)))
    assert sum(d.allowed for d in decisions) == 5
    assert sum(not d.allowed for d in decisions) == 15


def test_client_key_ignores_x_forwarded_for_unless_trusted():
    request = SimpleNamespace(
        client=SimpleNamespace(host="127.0.0.1"),
        headers={"x-forwarded-for": "203.0.113.9, 10.0.0.1"},
    )
    untrusted = SearchRateLimiter(trust_proxy_headers=False)
    trusted = SearchRateLimiter(trust_proxy_headers=True)
    assert untrusted.client_key(request) == "127.0.0.1"
    assert trusted.client_key(request) == "203.0.113.9"

    bad_header = SimpleNamespace(
        client=SimpleNamespace(host="127.0.0.1"),
        headers={"x-forwarded-for": "not-an-ip"},
    )
    assert trusted.client_key(bad_header) == "127.0.0.1"


def test_http_clip_text_and_image_rate_limit_blocks_before_decode_retrieval_and_db(monkeypatch, caplog):
    now = [500.0]
    limiter = SearchRateLimiter(
        enabled=True, window_seconds=30, text_limit=2, image_limit=1, clock=lambda: now[0],
    )
    text_calls, image_calls, db_calls = [], [], []

    class FakeTextService:
        def search_text(self, query, filters, *, candidate_limit=200):
            text_calls.append(query)
            return TextSearchCandidates(
                hits=[TextSearchHit(asset_id="asset-1", score=0.5)],
                versions=fake_versions(),
            )

    class FakeImageService:
        def search_image(self, content, filters, *, candidate_limit=200):
            image_calls.append(len(content))
            return TextSearchCandidates(
                hits=[TextSearchHit(asset_id="asset-1", score=0.5)],
                versions=fake_versions(),
            )

    session = SimpleNamespace(scalars=lambda statement: iter([fake_asset()]))

    def database():
        db_calls.append(1)
        yield session

    decode_calls = []
    from app.api import image_search as image_api
    real_read = image_api.read_validated_image

    async def tracked_read(upload):
        decode_calls.append(1)
        return await real_read(upload)

    monkeypatch.setattr(image_api, "read_validated_image", tracked_read)
    monkeypatch.setattr(text_service, "persist_text_search_event", lambda *a, **kw: UUID(int=1))
    monkeypatch.setattr(text_service, "persist_image_search_event", lambda *a, **kw: UUID(int=2))

    settings = Settings(
        _env_file=None,
        env="test",
        mock_api_enabled=False,
        text_search_source="service",
        image_search_source="service",
    )
    app = create_app(
        settings,
        text_search_service=FakeTextService(),
        image_search_service=FakeImageService(),
        rate_limiter=limiter,
    )
    app.state.db_engine = Mock()
    app.dependency_overrides[text_session] = database
    app.dependency_overrides[image_session] = database

    with TestClient(app) as client:
        # Text search: 2 allowed, 3rd rejected with 429 before retrieval/DB.
        r1 = client.post("/api/v1/search/text", json={"query": "chair"})
        r2 = client.post("/api/v1/search/text", json={"query": "table"})
        assert r1.status_code == 200 and r1.headers["X-RateLimit-Remaining"] == "1"
        assert r2.status_code == 200 and r2.headers["X-RateLimit-Remaining"] == "0"
        assert r2.headers["X-RateLimit-Limit"] == "2"

        r3 = client.post("/api/v1/search/text", json={"query": "secret lamp"})
        assert r3.status_code == 429
        body = ErrorResponse.model_validate(r3.json())
        assert body.error.code == "RATE_LIMITED"
        assert body.error.details == []
        assert int(r3.headers["Retry-After"]) == 30
        assert r3.headers["X-RateLimit-Remaining"] == "0"
        assert "X-Request-ID" in r3.headers
        assert "secret lamp" not in r3.text
        assert len(text_calls) == 2

        # Image search has separate bucket: 1 allowed, 2nd rejected before decode/retrieval/DB.
        img1 = client.post("/api/v1/search/image", files={"image": ("ok.png", png_bytes(), "image/png")})
        assert img1.status_code == 200 and img1.headers["X-RateLimit-Limit"] == "1"
        assert img1.headers["X-RateLimit-Remaining"] == "0"
        assert len(decode_calls) == 1 and len(image_calls) == 1

        img2 = client.post("/api/v1/search/image", files={"image": ("blocked.png", b"not-even-decoded", "image/png")})
        assert img2.status_code == 429
        assert img2.json()["error"]["code"] == "RATE_LIMITED"
        assert int(img2.headers["Retry-After"]) == 30
        assert len(decode_calls) == 1  # Rejected before reading/decoding uploaded file.
        assert len(image_calls) == 1
        assert len(db_calls) == 3  # Only 2 text + 1 image opened DB.

        # Health endpoint is never rate limited even when search buckets are exhausted.
        assert client.get("/healthz").status_code == 200

        # Advancing clock past window restores quota.
        now[0] += 30.0
        r4 = client.post("/api/v1/search/text", json={"query": "sofa"})
        assert r4.status_code == 200 and r4.headers["X-RateLimit-Remaining"] == "1"


def test_http_rrf_text_search_enforces_rate_limit(monkeypatch):
    limiter = SearchRateLimiter(enabled=True, window_seconds=60, text_limit=1, image_limit=1)
    calls = []

    class FakeRRFService:
        def search_text(self, query, filters):
            calls.append(query)
            return fusion(ids=("asset-1",))

    session = SimpleNamespace(scalars=lambda statement: iter([fake_asset()]))
    monkeypatch.setattr(rrf_service, "persist_text_search_event", lambda *a, **kw: UUID(int=1))
    settings = Settings(
        _env_file=None, env="test", mock_api_enabled=False,
        text_search_source="service", text_search_mode="rrf",
    )
    app = create_app(settings, text_search_service=FakeRRFService(), rate_limiter=limiter)
    app.state.db_engine = Mock()
    app.dependency_overrides[rrf_session] = lambda: (yield session)

    with TestClient(app) as client:
        assert client.post("/api/v1/search/text", json={"query": "chair"}).status_code == 200
        blocked = client.post("/api/v1/search/text", json={"query": "chair"})
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "RATE_LIMITED"
        assert "Retry-After" in blocked.headers
    assert len(calls) == 1


def test_mock_search_routes_enforce_limit_while_disabled_flag_bypasses():
    limited_settings = Settings(
        _env_file=None,
        env="test",
        mock_api_enabled=True,
        asset_list_source="fixture",
        rate_limit_enabled=True,
        rate_limit_text_requests=1,
        rate_limit_image_requests=1,
    )
    with TestClient(create_app(limited_settings)) as client:
        assert client.post("/api/v1/search/text", json={"query": "ghế"}).status_code == 200
        assert client.post("/api/v1/search/text", json={"query": "ghế"}).status_code == 429
        assert client.post("/api/v1/search/image", files={"image": ("a.png", png_bytes(), "image/png")}).status_code == 200
        assert client.post("/api/v1/search/image", files={"image": ("b.png", png_bytes(), "image/png")}).status_code == 429
        # Non-search asset list stays unaffected.
        assert client.get("/api/v1/assets").status_code == 200

    disabled_settings = limited_settings.model_copy(update={"rate_limit_enabled": False})
    with TestClient(create_app(disabled_settings)) as client:
        for _ in range(3):
            res = client.post("/api/v1/search/text", json={"query": "ghế"})
            assert res.status_code == 200
            assert "X-RateLimit-Limit" not in res.headers


def test_structured_request_log_records_rate_limit_stage(caplog):
    limiter = SearchRateLimiter(enabled=True, window_seconds=60, text_limit=1, image_limit=1)
    settings = Settings(_env_file=None, env="test", mock_api_enabled=True)
    app = create_app(settings, rate_limiter=limiter)
    with caplog.at_level("INFO", logger="app.request"), TestClient(app) as client:
        assert client.post("/api/v1/search/text", json={"query": "chair"}).status_code == 200
        assert client.post("/api/v1/search/text", json={"query": "chair"}).status_code == 429
    records = [json.loads(r.message) for r in caplog.records if r.name == "app.request"]
    blocked_log = [r for r in records if r["status"] == 429]
    assert len(blocked_log) == 1
    assert blocked_log[0]["route"] == "/api/v1/search/text"
    assert blocked_log[0]["error_code"] == "RATE_LIMITED"
    assert blocked_log[0]["stage"] == "rate_limit"
