"""C5 #240 opt-in VI query API integration tests (fixtures only; no model weights/network)."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import UUID

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from app.api.image_search import image_session
from app.api.text_search import text_session
from app.core.config import Settings
from app.embedding import vi_translator as mt
from app.main import create_app
from app.schemas.clip_threshold import (
    CLIPTextSearchResponse,
    QueryProcessingProvenance,
    ThresholdDecision,
    VerifiedCLIPCandidates,
)
from app.schemas.text_search import TextSearchFilters
from app.search import vi_query
from app.services import c5_search_runtime as runtime
from app.services import text_search as persistence
from backend.tests.unit.test_c5_search_runtime import c5_case, png, inputs, package


def fake_translator(text="wooden chair"):
    return SimpleNamespace(
        model_id=mt.MODEL_ID,
        revision=mt.MODEL_REVISION,
        preprocessing_version=mt.PREPROCESSING_VERSION,
        translate=Mock(return_value=text),
    )


@pytest.fixture
def c5_vi_case(c5_case, monkeypatch):
    case = c5_case
    monkeypatch.setattr(vi_query, "C5_SNAPSHOT", case.manifest["index_config"]["dataset_snapshot"])
    translator = fake_translator()
    load_translator = Mock(return_value=translator)
    monkeypatch.setattr(runtime, "load_vi_translator", load_translator)
    settings = case.settings.model_copy(update={"c5_vi_query_enabled": True})
    return SimpleNamespace(
        **vars(case),
        vi_settings=settings,
        translator=translator,
        load_translator=load_translator,
    )


def test_settings_require_c5_for_vi_query_and_keep_disabled_by_default(tmp_path):
    default = Settings(_env_file=None)
    assert default.c5_vi_query_enabled is False
    assert default.c5_vi_translator_path is None
    assert default.c5_vi_query_cache_size == 128
    assert default.c5_vi_query_timeout_seconds == 10.0

    # Empty/blank APP_C5_VI_TRANSLATOR_PATH in .env must resolve to None, never Path('.').
    env_file = tmp_path / ".env"
    env_file.write_text("APP_C5_VI_TRANSLATOR_PATH=\n", encoding="utf-8")
    assert Settings(_env_file=env_file).c5_vi_translator_path is None
    assert Settings(_env_file=None, c5_vi_translator_path="   ").c5_vi_translator_path is None

    with pytest.raises(ValidationError, match="C5 VI query translation requires C5 search enabled"):
        Settings(_env_file=None, c5_vi_query_enabled=True)

    with pytest.raises(ValidationError, match="C5 requires"):
        Settings(
            _env_file=None,
            text_search_source="service",
            image_search_source="service",
            c5_search_enabled=True,
            c5_vi_query_enabled=True,
            text_threshold_enabled=True,
        )


def test_provenance_schema_enforces_mode_and_response_invariants():
    version = vi_query.QueryProcessingConfig(enabled=True).version
    valid = QueryProcessingProvenance(
        original_query="ghế gỗ",
        input_language="vi",
        retrieval_query="wooden chair",
        retrieval_language="en",
        mode="translated",
        processor_version=version,
        translator_model=mt.MODEL_ID,
        translator_revision=mt.MODEL_REVISION,
        translator_preprocessing=mt.PREPROCESSING_VERSION,
        cache_hit=False,
    )
    assert valid.mode == "translated"

    for bad in (
        {"input_language": "en"},
        {"retrieval_language": "vi"},
        {"translator_revision": None},
        {"processor_version": None},
    ):
        with pytest.raises(ValidationError):
            QueryProcessingProvenance.model_validate({**valid.model_dump(), **bad})

    for bad in (
        {"retrieval_query": "changed"},
        {"retrieval_language": "en"},
        {"translator_model": mt.MODEL_ID},
        {"cache_hit": True},
    ):
        with pytest.raises(ValidationError):
            QueryProcessingProvenance.model_validate({
                "original_query": "ghế gỗ",
                "input_language": "vi",
                "retrieval_query": "ghế gỗ",
                "retrieval_language": "vi",
                "mode": "disabled",
                **bad,
            })

    decision = ThresholdDecision(state="not_applied", reason="disabled", query_language="vi")
    base_response = {
        "query_id": "00000000-0000-4000-8000-000000000001",
        "search_event_id": "00000000-0000-4000-8000-000000000001",
        "query": "ghế gỗ",
        "mock": False,
        "versions": {
            "model_version": "clip-rev",
            "index_version": "c5-index",
            "config_version": f"clip-text-exact-all-filtered-v1-k200+{version}",
            "dataset_snapshot": "c5-snapshot",
        },
        "pagination": {"page": 1, "limit": 12, "total": 0, "pages": 0, "has_next": False},
        "results": [],
        "threshold_decision": decision.model_dump(),
        "query_processing": valid.model_dump(),
    }
    assert CLIPTextSearchResponse.model_validate(base_response).query == "ghế gỗ"

    # Must reject translated query overwriting original response.query.
    with pytest.raises(ValidationError):
        CLIPTextSearchResponse.model_validate({**base_response, "query": "wooden chair"})
    # Must reject relabelling threshold_decision language to en.
    with pytest.raises(ValidationError):
        CLIPTextSearchResponse.model_validate({
            **base_response,
            "threshold_decision": {**decision.model_dump(), "query_language": "en"},
        })
    # Must reject active query_processing missing from config_version.
    with pytest.raises(ValidationError):
        CLIPTextSearchResponse.model_validate({
            **base_response,
            "versions": {**base_response["versions"], "config_version": "clip-text-exact-all-filtered-v1-k200"},
        })


def test_runtime_loads_translator_once_when_enabled_and_skips_when_disabled(c5_vi_case, tmp_path):
    case = c5_vi_case
    disabled_adapter = runtime.build_c5_search_service(case.settings)
    assert disabled_adapter is not None
    try:
        case.load_translator.assert_not_called()
        assert disabled_adapter.vi_service is None
    finally:
        disabled_adapter.close()

    case.load.reset_mock()
    translator_dir = tmp_path / "marian-snapshot"
    settings = case.vi_settings.model_copy(update={"c5_vi_translator_path": translator_dir})
    adapter = runtime.build_c5_search_service(settings)
    assert adapter is not None
    try:
        case.load.assert_called_once_with()
        case.load_translator.assert_called_once_with(settings)
        assert adapter.vi_service is not None
        assert adapter.vi_service.baseline is adapter.service
        # Warmup calls translator once with fixed Vietnamese query without polluting LRU cache.
        assert case.translator.translate.call_count == 1
        assert case.translator.translate.call_args.args == (runtime.VI_WARMUP_QUERY,)
        assert len(adapter.vi_service.processor._cache) == 0
    finally:
        adapter.close()


@pytest.mark.parametrize("failure", [
    "snapshot_pin", "clip_pin", "translator_load", "translator_pin", "warmup_error", "warmup_empty",
])
def test_vi_bootstrap_failures_fail_closed_and_cleanup_client(c5_vi_case, monkeypatch, caplog, failure):
    case = c5_vi_case
    if failure == "snapshot_pin":
        monkeypatch.setattr(vi_query, "C5_SNAPSHOT", "wrong-snapshot")
    elif failure == "clip_pin":
        monkeypatch.setattr(vi_query, "CLIP_PIN", ("wrong", "rev", 512, "prep"))
    elif failure == "translator_load":
        case.load_translator.side_effect = ValueError("private-translator-cache-path")
    elif failure == "warmup_error":
        case.translator.translate.side_effect = TimeoutError("private-warmup-timeout")
    elif failure == "warmup_empty":
        case.translator.translate.return_value = "   "
    else:
        case.translator.revision = "wrong-revision"

    assert runtime.build_c5_search_service(case.vi_settings) is None
    if failure == "snapshot_pin":
        assert not case.clients
        case.load.assert_not_called()
        case.load_translator.assert_not_called()
    else:
        assert len(case.clients) == 1 and case.clients[0].closes == 1
    assert "private-" not in caplog.text


def test_slow_vi_translation_does_not_block_image_or_english_while_retrieval_still_serializes(c5_vi_case, monkeypatch):
    case = c5_vi_case
    adapter = runtime.build_c5_search_service(case.vi_settings)
    assert adapter is not None
    entered_translate, release_translate = Event(), Event()

    def slow_translate(query, *, deadline):
        entered_translate.set()
        assert release_translate.wait(5)
        return "wooden chair"

    monkeypatch.setattr(case.translator, "translate", slow_translate)
    try:
        with ThreadPoolExecutor(max_workers=3) as pool:
            vi_future = pool.submit(adapter.search_text, "ghế gỗ", TextSearchFilters(), query_language="vi")
            assert entered_translate.wait(5)
            # Image and English queries must proceed immediately without waiting on Marian.
            image_future = pool.submit(adapter.search_image, png(), TextSearchFilters())
            en_future = pool.submit(adapter.search_text, "wooden chair", TextSearchFilters(), query_language="en")
            assert len(image_future.result(timeout=2).hits) == 2
            en_result = en_future.result(timeout=2)
            assert en_result.query_processing.mode == "english_passthrough"
            assert not vi_future.done()
            release_translate.set()
            vi_result = vi_future.result(timeout=5)
            assert isinstance(vi_result, VerifiedCLIPCandidates)
            assert vi_result.query_processing.mode == "translated"
    finally:
        release_translate.set()
        adapter.close()
    assert case.clients[0].closes == 1


def test_http_text_search_vi_translation_provenance_cache_pagination_and_events(c5_vi_case, monkeypatch):
    case = c5_vi_case
    app = create_app(case.vi_settings)
    engine = Mock()
    app.state.db_engine = engine
    assets = [SimpleNamespace(**row) for row in case.inputs.records]
    session = SimpleNamespace(scalars=lambda statement: iter(assets))
    events = []

    def database():
        yield session

    def persist(session, request, versions, *, result_asset_ids, **kwargs):
        events.append({
            "query": getattr(request, "query", getattr(request, "query_image_ref", None)),
            "filters": request.filters.model_dump(exclude_none=True),
            "versions": versions.model_dump(),
            "ids": result_asset_ids,
            "extra": kwargs,
        })
        return UUID(int=len(events))

    app.dependency_overrides[text_session] = database
    app.dependency_overrides[image_session] = database
    monkeypatch.setattr(persistence, "persist_text_search_event", persist)
    monkeypatch.setattr(persistence, "persist_image_search_event", persist)

    expected_processor_version = vi_query.QueryProcessingConfig(enabled=True).version
    expected_config_version = f"clip-text-exact-all-filtered-v1-k200+{expected_processor_version}"

    with TestClient(app) as client:
        # Warmup ran once at startup; reset call count to measure HTTP requests cleanly.
        assert case.translator.translate.call_count == 1
        case.translator.translate.reset_mock()

        # 1) First VI query: translates, preserves original query, records provenance and event.
        r1 = client.post("/api/v1/search/text", json={"query": "  ghế gỗ  ", "query_language": "vi", "page": 1, "limit": 1})
        assert r1.status_code == 200, r1.text
        b1 = r1.json()
        assert b1["mock"] is False
        assert b1["query"] == "ghế gỗ"
        assert b1["pagination"] == {"page": 1, "limit": 1, "total": 2, "pages": 2, "has_next": True}
        assert b1["versions"]["config_version"] == expected_config_version
        assert b1["versions"]["model_version"] == f"{case.encoder.model_id}@{case.encoder.revision}"
        assert b1["versions"]["index_version"] == case.manifest["index_config"]["index_version"]
        assert b1["versions"]["dataset_snapshot"] == case.manifest["index_config"]["dataset_snapshot"]
        assert b1["threshold_decision"] == {
            "state": "not_applied", "reason": "disabled", "query_language": "vi",
            "policy_version": None, "signal_version": None, "threshold": None, "top1_score": None,
        }
        assert b1["query_processing"] == {
            "original_query": "ghế gỗ",
            "input_language": "vi",
            "retrieval_query": "wooden chair",
            "retrieval_language": "en",
            "mode": "translated",
            "processor_version": expected_processor_version,
            "translator_model": mt.MODEL_ID,
            "translator_revision": mt.MODEL_REVISION,
            "translator_preprocessing": mt.PREPROCESSING_VERSION,
            "cache_hit": False,
        }
        assert ("text", "wooden chair") in case.encoder.calls
        assert ("text", "ghế gỗ") not in case.encoder.calls
        assert case.translator.translate.call_count == 1
        assert events[0]["query"] == "ghế gỗ"
        assert events[0]["versions"]["config_version"] == expected_config_version
        assert events[0]["extra"]["retrieval_provenance"]["query_processing"] == b1["query_processing"]

        # 2) Second VI query (page 2, same query): hits translation cache, paginates second candidate.
        r2 = client.post("/api/v1/search/text", json={"query": "ghế gỗ", "query_language": "vi", "page": 2, "limit": 1})
        assert r2.status_code == 200, r2.text
        b2 = r2.json()
        assert b2["query"] == "ghế gỗ"
        assert b2["query_processing"]["cache_hit"] is True
        assert b2["pagination"] == {"page": 2, "limit": 1, "total": 2, "pages": 2, "has_next": False}
        assert b2["results"][0]["asset"]["asset_id"] != b1["results"][0]["asset"]["asset_id"]
        assert case.translator.translate.call_count == 1

        # 3) English and omitted/und queries: passthrough without calling translator.
        r_en = client.post("/api/v1/search/text", json={"query": "blue sofa", "query_language": "en"})
        assert r_en.status_code == 200, r_en.text
        assert r_en.json()["query_processing"]["mode"] == "english_passthrough"
        assert r_en.json()["query_processing"]["retrieval_query"] == "blue sofa"
        assert r_en.json()["query_processing"]["translator_model"] is None
        assert r_en.json()["versions"]["config_version"] == expected_config_version

        r_und = client.post("/api/v1/search/text", json={"query": "ghế gỗ"})
        assert r_und.status_code == 200, r_und.text
        assert r_und.json()["query_processing"]["mode"] == "unspecified_passthrough"
        assert r_und.json()["query_processing"]["input_language"] == "und"
        assert r_und.json()["query_processing"]["retrieval_query"] == "ghế gỗ"
        assert case.translator.translate.call_count == 1

        # 4) Filters still apply after translation.
        r_filtered = client.post("/api/v1/search/text", json={
            "query": "ghế gỗ", "query_language": "vi", "filters": {"category": "absent"},
        })
        assert r_filtered.status_code == 200, r_filtered.text
        assert r_filtered.json()["results"] == []
        assert r_filtered.json()["pagination"]["total"] == 0

        # 5) Image route remains operational on the same shared adapter.
        r_img = client.post("/api/v1/search/image", files={"image": ("fixture.png", png(), "image/png")})
        assert r_img.status_code == 200, r_img.text
        assert case.translator.translate.call_count == 1

    assert case.clients[0].closes == 1


@pytest.mark.parametrize("error", [
    TimeoutError("private-timeout"),
    RuntimeError("private-translator-error"),
    "empty",
])
def test_http_translation_failure_returns_503_without_fallback_or_db_write(c5_vi_case, monkeypatch, caplog, error):
    case = c5_vi_case
    app = create_app(case.vi_settings)
    forbidden_db = Mock(side_effect=AssertionError("Failed translation must not open DB"))
    monkeypatch.setattr("app.api.text_search.get_db_session", forbidden_db)

    with TestClient(app) as client:
        # Inject runtime translation failure after startup warmup succeeded.
        if error == "empty":
            case.translator.translate.return_value = "   "
        else:
            case.translator.translate.side_effect = error
        calls_after_warmup = len(case.encoder.calls)
        response = client.post("/api/v1/search/text", json={"query": "ghế gỗ", "query_language": "vi"})
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "SEARCH_UNAVAILABLE"
        assert "private-" not in response.text + caplog.text
        assert len(case.encoder.calls) == calls_after_warmup
        # Control character input fails validation with 400 before translator/DB.
        bad = client.post("/api/v1/search/text", json={"query": "ghế\x00gỗ", "query_language": "vi"})
        assert bad.status_code == 400
        assert bad.json()["error"]["code"] == "INVALID_REQUEST"
    forbidden_db.assert_not_called()


def test_http_vi_query_over_128_tokens_returns_400_instead_of_503(c5_vi_case, monkeypatch):
    case = c5_vi_case
    case.translator.tokenizer = Mock(return_value={"input_ids": SimpleNamespace(shape=(1, mt.MAX_INPUT_TOKENS + 1))})
    app = create_app(case.vi_settings)
    app.state.db_engine = Mock()
    assets = [SimpleNamespace(**row) for row in case.inputs.records]
    app.dependency_overrides[text_session] = lambda: (yield SimpleNamespace(scalars=lambda stmt: iter(assets)))
    monkeypatch.setattr(persistence, "persist_text_search_event", lambda *a, **kw: UUID(int=1))

    with TestClient(app) as client:
        case.translator.translate.reset_mock()
        calls_after_warmup = len(case.encoder.calls)
        long_vi = "ghế gỗ " * 40
        response = client.post("/api/v1/search/text", json={"query": long_vi, "query_language": "vi"})
        assert response.status_code == 400
        body = response.json()
        assert body["error"]["code"] == "INVALID_REQUEST"
        assert "quá dài" in body["error"]["message"]
        case.translator.translate.assert_not_called()
        assert len(case.encoder.calls) == calls_after_warmup

        # Same long query with query_language=und stays passthrough (200).
        und = client.post("/api/v1/search/text", json={"query": long_vi, "query_language": "und"})
        assert und.status_code == 200
        assert und.json()["query_processing"]["mode"] == "unspecified_passthrough"


def test_http_c5_baseline_disabled_reports_disabled_provenance_without_translator(c5_vi_case, monkeypatch):
    case = c5_vi_case
    app = create_app(case.settings)
    app.state.db_engine = Mock()
    assets = [SimpleNamespace(**row) for row in case.inputs.records]
    session = SimpleNamespace(scalars=lambda statement: iter(assets))
    app.dependency_overrides[text_session] = lambda: (yield session)
    monkeypatch.setattr(persistence, "persist_text_search_event", lambda *args, **kwargs: UUID(int=1))

    with TestClient(app) as client:
        response = client.post("/api/v1/search/text", json={"query": "ghế gỗ", "query_language": "vi"})
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["query"] == "ghế gỗ"
        assert body["versions"]["config_version"] == "clip-text-exact-all-filtered-v1-k200"
        assert body["query_processing"] == {
            "original_query": "ghế gỗ",
            "input_language": "vi",
            "retrieval_query": "ghế gỗ",
            "retrieval_language": "vi",
            "mode": "disabled",
            "processor_version": None,
            "translator_model": None,
            "translator_revision": None,
            "translator_preprocessing": None,
            "cache_hit": False,
        }
    case.load_translator.assert_not_called()


def test_http_rejects_missing_provenance_when_vi_query_enabled(c5_vi_case, monkeypatch):
    case = c5_vi_case
    app = create_app(case.vi_settings)
    forbidden_db = Mock(side_effect=AssertionError("Missing provenance must not open DB"))
    monkeypatch.setattr("app.api.text_search.get_db_session", forbidden_db)

    with TestClient(app) as client:
        # Simulate a broken adapter that strips query_processing despite VI flag enabled.
        app.state.text_search_service.vi_service = None
        response = client.post("/api/v1/search/text", json={"query": "ghế gỗ", "query_language": "vi"})
        assert response.status_code == 500
        assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    forbidden_db.assert_not_called()
