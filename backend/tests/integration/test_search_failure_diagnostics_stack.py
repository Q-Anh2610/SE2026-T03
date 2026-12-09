"""#170: PostgreSQL durability; fixture encoder/count through real retrieval/adapters."""

from io import BytesIO
import json
import logging
import os
from types import SimpleNamespace
from uuid import UUID

from fastapi.testclient import TestClient
import httpx
from PIL import Image
import pytest
from qdrant_client.http.exceptions import ResponseHandlingException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.main import create_app
from app.models import Feedback, SearchEvent
from app.search.image_search import ImageSearchService
from app.search.qdrant_store import IndexConfig
from app.search.text_search import TextSearchService
from app.services.image_search_runtime import CLIPImageSearchAdapter
from app.services.text_search_runtime import CLIPTextSearchAdapter
from scripts.asset_api_test_support import isolated_asset_database

pytestmark = pytest.mark.integration
PRIVATE = "private-170-integration-input"


@pytest.mark.parametrize("kind", ["text", "image"])
@pytest.mark.parametrize("failure,category", [
    (lambda: httpx.ReadTimeout(PRIVATE), "timeout"),
    (lambda: httpx.ConnectError(PRIVATE), "transport"),
    (lambda: json.JSONDecodeError(PRIVATE, PRIVATE, 0), "response_validation"),
])
def test_count_failure_has_no_durable_event_then_same_app_recovers(kind, failure, category, caplog, monkeypatch):
    value = os.environ.get("TEST_DATABASE_URL")
    if not value:
        pytest.skip("Set TEST_DATABASE_URL to an isolated PostgreSQL test_* database.")
    logger = logging.getLogger("app.request")
    monkeypatch.setattr(logger, "handlers", [*[h for h in logger.handlers if h is not caplog.handler], caplog.handler])

    config = IndexConfig("fixture/clip", "0" * 40, 2, "fixture-rgb-l2",
                         "fixture-170-snapshot", "fixture-170-index")
    class Encoder:
        model_id, revision, dimension, preprocessing_version = (
            config.model_id, config.model_revision, config.dimension, config.preprocessing_version)
        def encode_text(self, _query):
            return [1.0, 0.0]
        def encode_images(self, _images, *, batch_size):
            return [[1.0, 0.0]]
    class CountClient:
        failing = True
        def count(self, **_kwargs):
            if self.failing:
                raise ResponseHandlingException(failure())
            return SimpleNamespace(count=0)
        def close(self):
            pass
    counter = CountClient()
    store = SimpleNamespace(config=config, client=counter, collection_name="fixture-170",
                            vector_name="fixture-170", validate_collection=lambda: None)
    service = (TextSearchService if kind == "text" else ImageSearchService)(Encoder(), store)
    adapter = (CLIPTextSearchAdapter if kind == "text" else CLIPImageSearchAdapter)(service, counter)
    image = BytesIO()
    Image.new("RGB", (4, 4)).save(image, "PNG")

    with isolated_asset_database(value) as db:
        db.migrate()
        app = create_app(Settings(_env_file=None, env="test", mock_api_enabled=False,
                         **{kind+"_search_source": "service"}), **{kind+"_search_service": adapter})
        app.state.db_engine = db.engine
        def post(client):
            if kind == "text":
                return client.post("/api/v1/search/text", json={"query": PRIVATE})
            return client.post("/api/v1/search/image", files={"image": (PRIVATE+".png", image.getvalue(), "image/png")})
        with TestClient(app) as client:
            failed = post(client)
            assert failed.status_code == 503 and failed.json()["error"]["code"] == "SEARCH_UNAVAILABLE"
            with db.engine.connect() as connection, connection.begin():
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                assert connection.exec_driver_sql("SHOW transaction_read_only").scalar_one() == "on"
                assert connection.scalar(select(func.count()).select_from(SearchEvent)) == 0
                assert connection.scalar(select(func.count()).select_from(Feedback)) == 0
            assert db.engine.pool.checkedout() == 0
            counter.failing = False
            recovered = post(client)
            assert recovered.status_code == 200 and recovered.json()["mock"] is False
            assert recovered.json()["results"] == []
            with db.engine.connect() as connection, connection.begin():
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                with Session(bind=connection) as reader:
                    event = reader.get(SearchEvent, UUID(recovered.json()["search_event_id"]))
                    assert event is not None and event.query_type == kind and event.result_asset_ids == []
                    assert event.index_version == config.index_version
                    assert reader.scalar(select(func.count()).select_from(SearchEvent)) == 1
                    assert reader.scalar(select(func.count()).select_from(Feedback)) == 0
            assert db.engine.pool.checkedout() == 0
        rows = [json.loads(r.getMessage()) for r in caplog.records if r.name == "app.request"]
        failed_log, success_log = [r for r in rows if r["event"] == "request.completed"]
        assert failed_log["search_failure"] == {"category": category, "phase": "qdrant_count"}
        assert failed_log["request_id"] == failed.headers["X-Request-ID"]
        assert "search_failure" not in success_log
        assert PRIVATE not in caplog.text + failed.text
