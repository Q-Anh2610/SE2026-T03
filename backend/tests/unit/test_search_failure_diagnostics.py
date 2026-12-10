"""#170: injected failures, real adapter wrapping; no model or database calls."""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import logging
from types import SimpleNamespace

from fastapi.testclient import TestClient
import httpx
from PIL import Image
from pydantic import BaseModel, ValidationError
import pytest
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from app.core.config import Settings
from app.core.request_logging import RequestTrace, current_trace
from app.core.search_diagnostics import _category, record_search_failure
from app.main import create_app
from app.schemas.text_search import TextSearchCandidates
from app.search.retrieval_timing import RetrievalTimings, current_retrieval_timings, retrieval_phase
from app.search.vector_search import SearchUnavailableError
from app.services.image_search_runtime import CLIPImageSearchAdapter
from app.services.text_search import SearchUnavailable
from app.services.text_search_runtime import CLIPTextSearchAdapter

PRIVATE = "private-170-token-query-payload"


def validation_error():
    class Payload(BaseModel):
        count: int
    try:
        Payload(count=PRIVATE)
    except ValidationError as error:
        return error


@pytest.mark.parametrize("factory,expected", [
    (lambda: httpx.ReadTimeout(PRIVATE), "timeout"),
    (lambda: httpx.ConnectTimeout(PRIVATE), "timeout"),
    (lambda: TimeoutError(PRIVATE), "timeout"),
    (lambda: httpx.ConnectError(PRIVATE), "transport"),
    (lambda: ConnectionError(PRIVATE), "transport"),
    (validation_error, "response_validation"),
    (lambda: json.JSONDecodeError(PRIVATE, PRIVATE, 0), "response_validation"),
    (lambda: httpx.DecodingError(PRIVATE), "response_validation"),
    (lambda: UnexpectedResponse(503, PRIVATE, PRIVATE.encode(), {}), "remote_http_error"),
    (lambda: httpx.HTTPStatusError(PRIVATE, request=httpx.Request("POST", "http://localhost/"+PRIVATE),
                                  response=httpx.Response(503)), "remote_http_error"),
    (lambda: RuntimeError(PRIVATE), "unclassified"),
])
def test_allowlisted_group_through_suppressed_context_and_client_source(factory, expected):
    try:
        try:
            raise ResponseHandlingException(factory())
        except ResponseHandlingException:
            raise SearchUnavailableError(PRIVATE) from None
    except SearchUnavailableError:
        try:
            raise SearchUnavailable(PRIVATE) from None
        except SearchUnavailable as error:
            assert _category(error) == expected


def test_cycles_depth_limit_unknown_classes_and_messages_are_not_inspected():
    class Untrusted(RuntimeError):
        @property
        def source(self):
            raise AssertionError("Arbitrary source property must not be inspected")

        def __str__(self):
            raise AssertionError("Exception text must not be inspected")
    a, b = Untrusted(), Untrusted()
    a.__cause__, b.__context__ = b, a
    assert _category(a) == "unclassified"
    error = httpx.ReadTimeout(PRIVATE)
    for _ in range(20):
        wrapper = RuntimeError(PRIVATE)
        wrapper.__cause__ = error
        error = wrapper
    assert _category(error) == "unclassified"
    assert _category(None) == "service_not_ready"


@pytest.fixture
def capture(caplog, monkeypatch):
    logger = logging.getLogger("app.request")
    monkeypatch.setattr(logger, "handlers", [*[h for h in logger.handlers if h is not caplog.handler], caplog.handler])
    return caplog


class InnerService:
    """Exercise both existing from-None boundaries without modifying search/."""
    def __init__(self, factory, phase="qdrant_count"):
        self.factory, self.phase = factory, phase

    def search_text(self, *_args, **_kwargs):
        try:
            with retrieval_phase(self.phase):
                raise ResponseHandlingException(self.factory())
        except ResponseHandlingException:
            raise SearchUnavailableError("qdrant_unavailable") from None

    search_image = search_text


def post(client, kind):
    if kind == "text":
        return client.post("/api/v1/search/text", json={"query": PRIVATE}, headers={"X-Request-ID": PRIVATE})
    buffer = BytesIO()
    Image.new("RGB", (4, 4), "blue").save(buffer, "PNG")
    return client.post("/api/v1/search/image", files={"image": (PRIVATE+".png", buffer.getvalue(), "image/png")})


def summaries(capture):
    return [json.loads(r.getMessage()) for r in capture.records
            if r.name == "app.request" and json.loads(r.getMessage())["event"] == "request.completed"]


@pytest.mark.parametrize("kind", ["text", "image"])
@pytest.mark.parametrize("factory,expected", [
    (lambda: httpx.ReadTimeout(PRIVATE, request=httpx.Request("POST", "http://user:password@localhost/"+PRIVATE)), "timeout"),
    (lambda: httpx.ConnectError(PRIVATE), "transport"),
    (validation_error, "response_validation"),
    (lambda: UnexpectedResponse(500, PRIVATE, PRIVATE.encode(), {"Authorization": PRIVATE}), "remote_http_error"),
    (lambda: RuntimeError(PRIVATE), "unclassified"),
])
def test_real_adapter_failure_keeps_503_no_db_privacy_and_request_correlation(kind, factory, expected, capture, monkeypatch):
    adapter_type = CLIPTextSearchAdapter if kind == "text" else CLIPImageSearchAdapter
    adapter = adapter_type(InnerService(factory), SimpleNamespace(close=lambda: None))
    app = create_app(Settings(_env_file=None, env="test", **{kind+"_search_source": "service"}),
                     **{kind+"_search_service": adapter})
    def forbidden_db(_request):
        pytest.fail("Retrieval failure must not acquire a DB session or persist an event")
        yield
    monkeypatch.setattr("app.api."+kind+"_search.get_db_session", forbidden_db)
    with TestClient(app) as client:
        response = post(client, kind)
        assert response.status_code == 503
        assert response.json() == {"error": {"code": "SEARCH_UNAVAILABLE",
            "message": "Dịch vụ tìm kiếm chưa sẵn sàng. Vui lòng thử lại sau.", "details": []}}
        assert client.get("/healthz").status_code == 200
    failed, health = summaries(capture)
    assert failed["request_id"] == response.headers["X-Request-ID"]
    assert failed["search_failure"] == {"category": expected, "phase": "qdrant_count"}
    assert "qdrant_count" in failed["retrieval_failed_phases"]
    assert "event_commit" not in failed["search_phases_ms"]
    assert "search_failure" not in health
    assert PRIVATE not in capture.text+response.text and "password@" not in capture.text
    assert current_trace.get() is None and current_retrieval_timings.get() is None


@pytest.mark.parametrize("kind", ["text", "image"])
def test_adapter_not_ready_and_unexpected_500_are_distinct(kind, capture):
    app = create_app(Settings(_env_file=None, env="test", **{kind+"_search_source": "service"}))
    with TestClient(app) as client:
        unavailable = post(client, kind)
        assert unavailable.status_code == 503
        def fail(*_args, **_kwargs):
            raise httpx.ConnectError(PRIVATE)
        setattr(app.state, kind+"_search_service", SimpleNamespace(**{"search_"+kind: fail}))
        unexpected = post(client, kind)
        assert unexpected.status_code == 500
    first, second = summaries(capture)
    assert first["search_failure"] == {"category": "service_not_ready", "phase": "unknown"}
    assert second["search_failure"] == {"category": "transport", "phase": "unknown"}
    assert PRIVATE not in capture.text+unexpected.text


def test_diagnostics_only_apply_to_post_search_and_filter_unknown_phase():
    assert current_trace.get() is None
    record_search_failure(httpx.ReadTimeout(PRIVATE))
    scope = {"method": "POST", "route": SimpleNamespace(path="/healthz")}
    trace = RequestTrace(scope, "test-id", 0)
    token = current_trace.set(trace)
    timings = RetrievalTimings(scope, failed=[PRIVATE, "adapter_locked", "qdrant_query"])
    rt = current_retrieval_timings.set(timings)
    try:
        record_search_failure(httpx.ReadTimeout(PRIVATE))
        assert trace.search_failure is None
        scope["route"] = SimpleNamespace(path="/api/v1/search/image")
        record_search_failure(httpx.ReadTimeout(PRIVATE))
        assert trace.search_failure == {"category": "timeout", "phase": "qdrant_query"}
        scope["method"] = "GET"
        record_search_failure()
        assert trace.search_failure["category"] == "timeout"
    finally:
        current_retrieval_timings.reset(rt)
        current_trace.reset(token)


def test_concurrent_failures_do_not_share_diagnostics(capture):
    class Service:
        def search_text(self, query, *_args, **_kwargs):
            try:
                with retrieval_phase("qdrant_count" if query == "timeout" else "qdrant_query"):
                    raise ResponseHandlingException(httpx.ReadTimeout(PRIVATE) if query == "timeout" else httpx.ConnectError(PRIVATE))
            except ResponseHandlingException:
                raise SearchUnavailable(PRIVATE) from None
    app = create_app(Settings(_env_file=None, env="test", text_search_source="service"), text_search_service=Service())
    queries = ["timeout", "transport"] * 6
    with TestClient(app) as client, ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(lambda q: client.post("/api/v1/search/text", json={"query": q}), queries))
    rows = {r["request_id"]: r for r in summaries(capture)}
    assert len(rows) == 12
    for query, response in zip(queries, responses):
        assert response.status_code == 503
        assert rows[response.headers["X-Request-ID"]]["search_failure"] == {
            "category": query, "phase": "qdrant_count" if query == "timeout" else "qdrant_query"}
    assert PRIVATE not in capture.text


@pytest.mark.parametrize("kind", ["text", "image"])
def test_failure_then_success_does_not_commit_failed_request_or_leak_diagnostics(kind, capture, monkeypatch):
    versions = dict(model_version="fixture-170-model", index_version="fixture-170-index",
                    config_version="fixture-170-config", dataset_snapshot="fixture-170-snapshot")
    class Service:
        fails = True
        def search_text(self, *_args, **_kwargs):
            if self.fails:
                try:
                    with retrieval_phase("qdrant_count"):
                        raise ResponseHandlingException(httpx.ReadTimeout(PRIVATE))
                except ResponseHandlingException:
                    raise SearchUnavailable(PRIVATE) from None
            return TextSearchCandidates(hits=[], versions=versions)
        search_image = search_text
    class SessionFixture:
        new, dirty, deleted = (), (), ()
        added = []
        commits = 0
        def add(self, row):
            self.added.append(row)
        def commit(self):
            self.commits += 1
    service, session, opened = Service(), SessionFixture(), []
    def db(_request):
        opened.append(True)
        yield session
    monkeypatch.setattr("app.api."+kind+"_search.get_db_session", db)
    app = create_app(Settings(_env_file=None, env="test", **{kind+"_search_source": "service"}),
                     **{kind+"_search_service": service})
    with TestClient(app) as client:
        assert post(client, kind).status_code == 503
        assert not opened and not session.added and session.commits == 0
        service.fails = False
        success = post(client, kind)
        assert success.status_code == 200
        assert len(opened) == len(session.added) == session.commits == 1
        assert str(session.added[0].search_event_id) == success.json()["search_event_id"]
    failed, passed = summaries(capture)
    assert failed["search_failure"] == {"category": "timeout", "phase": "qdrant_count"}
    assert "search_failure" not in passed
    assert passed["error_code"] is None and passed["search_failed_phases"] == []
    assert PRIVATE not in capture.text
