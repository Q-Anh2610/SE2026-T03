"""First-search driver setup belongs to lifespan; mock/liveness stay usable."""
from unittest.mock import Mock

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.db import session as database
from app.main import create_app


def test_ready_search_initializes_engine_before_http_without_connecting(monkeypatch):
    engine = Mock()
    build = Mock(return_value=engine)
    monkeypatch.setattr(database, "create_db_engine", build)
    settings = Settings(_env_file=None, text_search_source="service")
    app = create_app(settings, text_search_service=Mock())
    with TestClient(app) as client:
        build.assert_called_once_with(settings)
        assert app.state.db_engine is engine
        engine.connect.assert_not_called()
        assert client.get("/healthz").status_code == 200
    engine.dispose.assert_called_once()


@pytest.mark.parametrize("service", ["mock", "service"])
def test_mock_or_unavailable_search_keeps_engine_lazy(monkeypatch, service):
    build = Mock()
    monkeypatch.setattr(database, "create_db_engine", build)
    app = create_app(Settings(_env_file=None, text_search_source=service))
    with TestClient(app) as client:
        assert client.get("/healthz").status_code == 200
        assert app.state.db_engine is None
        build.assert_not_called()


def test_existing_engine_is_preserved(monkeypatch):
    build = Mock()
    monkeypatch.setattr(database, "create_db_engine", build)
    app = create_app(Settings(_env_file=None, image_search_source="service"), image_search_service=Mock())
    engine = Mock()
    app.state.db_engine = engine
    with TestClient(app):
        assert app.state.db_engine is engine
        build.assert_not_called()
    engine.dispose.assert_called_once()


def test_driver_error_preserves_liveness_without_logging_private_details(monkeypatch, caplog):
    build = Mock(side_effect=RuntimeError("private-db-credentials"))
    monkeypatch.setattr(database, "create_db_engine", build)
    app = create_app(Settings(_env_file=None, text_search_source="service"), text_search_service=Mock())
    with TestClient(app) as client:
        assert client.get("/healthz").status_code == 200
        assert app.state.db_engine is None
        build.assert_called_once()
    assert "private-db-credentials" not in caplog.text
