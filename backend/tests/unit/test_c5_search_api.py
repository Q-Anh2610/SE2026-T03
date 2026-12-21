"""ASGI fixtures for both C5 routes; fake encoder/DB, real temporary Qdrant."""

from types import SimpleNamespace
from unittest.mock import Mock
from uuid import UUID

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.api.text_search import text_session
from app.api.image_search import image_session
from app.main import create_app
from app.services import c5_search_runtime as runtime
from app.services import text_search as persistence
from backend.tests.unit.test_c5_search_runtime import c5_case, png, inputs, package


def forbid_legacy(monkeypatch):
    forbidden = Mock(side_effect=AssertionError("C5 must not use a legacy runtime"))
    monkeypatch.setattr("app.services.text_search_runtime.build_text_search_service", forbidden)
    monkeypatch.setattr("app.services.image_search_runtime.build_image_search_service", forbidden)
    return forbidden


def test_opt_in_bootstraps_both_http_routes_with_shared_runtime_and_real_versions(c5_case, monkeypatch):
    case = c5_case
    legacy = forbid_legacy(monkeypatch)
    app = create_app(case.settings)
    engine = Mock()
    app.state.db_engine = engine
    assets = [SimpleNamespace(**row) for row in case.inputs.records]
    session = SimpleNamespace(scalars=lambda statement: iter(assets))
    db_calls, events = [], []

    def database():
        db_calls.append(1)
        yield session

    def persist(session, request, versions, *, result_asset_ids, **kwargs):
        events.append({"versions": versions, "ids": result_asset_ids, "extra": kwargs})
        return UUID(int=len(events))

    app.dependency_overrides[text_session] = database
    app.dependency_overrides[image_session] = database
    monkeypatch.setattr(persistence, "persist_text_search_event", persist)
    monkeypatch.setattr(persistence, "persist_image_search_event", persist)
    with TestClient(app) as client:
        assert app.state.text_search_service is app.state.image_search_service
        assert app.state.text_search_service is not None
        text = client.post("/api/v1/search/text", json={"query": "chair", "query_language": "en", "limit": 1})
        image = client.post("/api/v1/search/image", files={"image": ("fixture.png", png(), "image/png")},
                            data={"filters": "{}", "limit": "1"})
        for response in (text, image):
            assert response.status_code == 200, response.text
            body = response.json()
            assert body["mock"] is False and len(body["results"]) == 1
            assert body["versions"]["index_version"] == case.manifest["index_config"]["index_version"]
            assert body["versions"]["dataset_snapshot"] == case.manifest["index_config"]["dataset_snapshot"]
            assert body["versions"]["model_version"] == case.encoder.model_id + "@" + case.encoder.revision
            assert body["pagination"]["total"] == 2
            assert body["results"][0]["asset"]["asset_id"] in case.manifest["asset_ids"]
        assert text.json()["threshold_decision"]["state"] == "not_applied"
        assert text.json()["threshold_decision"]["reason"] == "disabled"
        assert len(events) == len(db_calls) == 2
        assert all(event["ids"] for event in events)
        assert client.get("/healthz").status_code == 200
        case.load.assert_called_once_with()
        assert len(case.clients) == 1
    assert case.clients[0].closes == 1
    engine.dispose.assert_called_once_with()
    legacy.assert_not_called()


@pytest.mark.parametrize("failure", ["pin", "model"])
def test_c5_bootstrap_failure_keeps_health_but_both_routes_503_without_db_or_fallback(c5_case, monkeypatch, failure):
    case = c5_case
    legacy = forbid_legacy(monkeypatch)
    settings = case.settings
    if failure == "pin":
        settings = settings.model_copy(update={"c5_index_manifest_sha256": "0" * 64})
    else:
        case.load.side_effect = RuntimeError("private-encoder-cache")
    app = create_app(settings)
    forbidden_db = Mock(side_effect=AssertionError("Unavailable runtime must not open DB"))

    # Keep the real dependency graph: sessions depend on validated candidates.
    # Replacing the session dependency with an independent generator would let
    # FastAPI run it while collecting body-validation errors, masking HTTP 400.
    monkeypatch.setattr("app.api.text_search.get_db_session", forbidden_db)
    monkeypatch.setattr("app.api.image_search.get_db_session", forbidden_db)
    with TestClient(app) as client:
        assert client.get("/healthz").status_code == 200
        text = client.post("/api/v1/search/text", json={"query": "chair"})
        image = client.post("/api/v1/search/image", files={"image": ("fixture.png", png(), "image/png")})
        for response in (text, image):
            assert response.status_code == 503
            assert response.json()["error"]["code"] == "SEARCH_UNAVAILABLE"
            assert "private-" not in response.text
        assert client.post("/api/v1/search/text", json={"query": " "}).status_code == 400
        assert app.state.text_search_service is app.state.image_search_service is None
        assert app.state.db_engine is None
    forbidden_db.assert_not_called()
    legacy.assert_not_called()


def test_disabled_flag_preserves_existing_runtime_selection(monkeypatch):
    c5 = Mock(side_effect=AssertionError("C5 must remain opt-in"))
    text, image = Mock(return_value=None), Mock(return_value=None)
    monkeypatch.setattr(runtime, "build_c5_search_service", c5)
    monkeypatch.setattr("app.services.text_search_runtime.build_text_search_service", text)
    monkeypatch.setattr("app.services.image_search_runtime.build_image_search_service", image)
    settings = Settings(_env_file=None, env="test", mock_api_enabled=False,
                        text_search_source="service", image_search_source="service")
    with TestClient(create_app(settings)) as client:
        assert client.get("/healthz").status_code == 200
    c5.assert_not_called()
    text.assert_called_once_with(settings)
    image.assert_called_once_with(settings)


@pytest.mark.parametrize("injected", ["text_search_service", "image_search_service"])
def test_c5_does_not_mix_a_single_route_injection_with_shared_runtime(c5_case, injected):
    with pytest.raises(ValueError, match="shared runtime"):
        create_app(c5_case.settings, **{injected: object()})
