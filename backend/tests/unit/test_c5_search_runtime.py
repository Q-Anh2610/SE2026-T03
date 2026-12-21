"""C5 runtime fixtures: synthetic inputs/vectors and temporary Qdrant, no weights."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from io import BytesIO
from pathlib import Path
from shutil import copytree, ignore_patterns
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock

from PIL import Image
import pytest
from qdrant_client import QdrantClient, models

from app.core.config import Settings
from app.schemas.text_search import TextSearchFilters
from app.search import snapshot_index as index
from app.services import c5_search_runtime as runtime
from app.services.text_search import SearchUnavailable
from backend.tests.unit.test_issue218_inputs import package
from backend.tests.unit.test_snapshot_index import inputs, FixtureEncoder, PROVENANCE


class QueryEncoder(FixtureEncoder):
    def encode_text(self, query):
        self.calls.append(("text", query))
        return [1.0] + [0.0] * (self.dimension - 1)


class CountingClient:
    def __init__(self, client):
        self.actual = client
        self.closes = 0

    def __getattr__(self, name):
        return getattr(self.actual, name)

    def close(self):
        self.closes += 1
        self.actual.close()


def png():
    buffer = BytesIO()
    with Image.new("RGB", (4, 3), color=(10, 20, 30)) as image:
        image.save(buffer, format="PNG")
    return buffer.getvalue()


def tree_bytes(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.fixture
def c5_case(inputs, tmp_path, monkeypatch):
    root = tmp_path / "received" / "clip"
    manifest = index.build_index(inputs, "clip", FixtureEncoder("clip"), root,
                                 provenance=PROVENANCE, before_encode=lambda *args: None)
    storage = tmp_path / "runtime" / "clip-qdrant"
    copytree(root / "qdrant", storage, ignore=ignore_patterns(".lock"))
    pin = index.digest((root / "index-manifest.json").read_bytes())
    monkeypatch.setattr(runtime, "C5_CLIP_MANIFEST_SHA256", pin)
    encoder = QueryEncoder("clip")
    load = Mock(return_value=encoder)
    monkeypatch.setattr(runtime, "load_encoder", load)
    clients = []
    open_actual = runtime.open_private_client

    def open_counted(path, reference):
        client = CountingClient(open_actual(path, reference))
        clients.append(client)
        return client

    monkeypatch.setattr(runtime, "open_private_client", open_counted)
    settings = Settings(_env_file=None, env="test", mock_api_enabled=False,
                        text_search_source="service", image_search_source="service",
                        c5_search_enabled=True, c5_index_manifest=root / "index-manifest.json",
                        c5_index_manifest_sha256=pin, c5_qdrant_local_path=storage)
    return SimpleNamespace(root=root, storage=storage, pin=pin, manifest=manifest,
                           inputs=inputs, settings=settings, encoder=encoder, load=load, clients=clients)


def test_both_modalities_use_one_loaded_encoder_one_client_and_preserve_source(c5_case):
    case = c5_case
    before = tree_bytes(case.root)
    adapter = runtime.build_c5_search_service(case.settings)
    assert adapter is not None
    try:
        case.load.assert_called_once_with()
        assert len(case.clients) == 1
        assert adapter.service.encoder is adapter.image_service.encoder is case.encoder
        assert adapter.service.store is adapter.image_service.store
        assert len(case.encoder.calls) == 2  # One fixed text and one fixed image startup probe.
        text = adapter.search_text("chair", TextSearchFilters())
        image = adapter.search_image(png(), TextSearchFilters())
        expected = {r["asset_id"] for r in case.inputs.records}
        assert {h.asset_id for h in text.hits} == {h.asset_id for h in image.hits} == expected
        for result in (text, image):
            assert result.versions.index_version == case.manifest["index_config"]["index_version"]
            assert result.versions.dataset_snapshot == case.manifest["index_config"]["dataset_snapshot"]
        assert text.versions.config_version.endswith("k200")
        assert image.versions.config_version.endswith("k200")
        assert adapter.search_text("chair", TextSearchFilters(category="absent")).hits == []
    finally:
        adapter.close()
        adapter.close()
    assert case.clients[0].closes == 1
    assert tree_bytes(case.root) == before
    with pytest.raises(SearchUnavailable):
        adapter.search_text("chair", TextSearchFilters())
    with pytest.raises(SearchUnavailable):
        adapter.search_image(png(), TextSearchFilters())


@pytest.mark.parametrize("damage", ["external_pin", "manifest", "input", "reference_path", "missing_storage"])
def test_bad_binding_is_rejected_before_encoder_without_creating_storage(c5_case, damage):
    case = c5_case
    settings = case.settings
    if damage == "external_pin":
        settings = settings.model_copy(update={"c5_index_manifest_sha256": "0" * 64})
    elif damage == "manifest":
        with settings.c5_index_manifest.open("ab") as stream:
            stream.write(b" ")
    elif damage == "input":
        (case.root / "inputs/source.json").write_text("[]", encoding="utf-8")
    elif damage == "reference_path":
        settings = settings.model_copy(update={"c5_qdrant_local_path": case.root / "qdrant"})
    else:
        settings = settings.model_copy(update={"c5_qdrant_local_path": case.storage.parent / "missing"})
    assert runtime.build_c5_search_service(settings) is None
    case.load.assert_not_called()
    assert not (case.storage.parent / "missing").exists()


@pytest.mark.parametrize("damage", ["payload", "count", "vector"])
def test_cold_copy_data_drift_is_rejected_before_model_and_client_closed(c5_case, damage):
    case = c5_case
    point_id = index.submitted_records(case.inputs, "clip", [{
        "asset_id": r["asset_id"], "metadata": r,
        "vector": [1.0] + [0.0] * 511} for r in case.inputs.records])[0]["point_id"]
    with closing(QdrantClient(path=str(case.storage))) as client:
        collection = case.manifest["collection"]
        if damage == "payload":
            client.set_payload(collection, {"name": "changed"}, points=[point_id])
        elif damage == "count":
            client.delete(collection, models.PointIdsList(points=[point_id]))
        else:
            client.update_vectors(collection, [models.PointVectors(id=point_id,
                vector={case.manifest["vector_name"]: [0.0, 1.0] + [0.0] * 510})])
    assert runtime.build_c5_search_service(case.settings) is None
    case.load.assert_not_called()
    assert len(case.clients) == 1 and case.clients[0].closes == 1


@pytest.mark.parametrize("damage", ["load", "revision", "text_warmup", "image_warmup"])
def test_encoder_failure_never_advertises_ready_and_closes_once(c5_case, monkeypatch, caplog, damage):
    case = c5_case
    if damage == "load":
        case.load.side_effect = RuntimeError("private-cache-path")
    elif damage == "revision":
        case.encoder.revision = "wrong-revision"
    elif damage == "text_warmup":
        monkeypatch.setattr(case.encoder, "encode_text", Mock(side_effect=RuntimeError("private-text-error")))
    else:
        monkeypatch.setattr(case.encoder, "encode_images", Mock(side_effect=RuntimeError("private-image-error")))
    assert runtime.build_c5_search_service(case.settings) is None
    assert case.clients[0].closes == 1
    assert "private-" not in caplog.text


def test_wrong_profile_is_rejected_before_open(c5_case, monkeypatch):
    wrong = {**c5_case.manifest, "profile": "e5"}
    monkeypatch.setattr(index, "load_index", Mock(return_value=(wrong, c5_case.inputs)))
    assert runtime.build_c5_search_service(c5_case.settings) is None
    assert not c5_case.clients
    c5_case.load.assert_not_called()


def test_disabled_factory_does_no_io(monkeypatch):
    forbidden = Mock(side_effect=AssertionError("No C5 IO when disabled"))
    monkeypatch.setattr(index, "load_index", forbidden)
    monkeypatch.setattr(runtime, "load_encoder", forbidden)
    assert runtime.build_c5_search_service(Settings(_env_file=None)) is None
    forbidden.assert_not_called()


@pytest.mark.parametrize("change", [
    {"text_search_source": "mock"}, {"image_search_source": "mock"},
    {"text_search_mode": "rrf"}, {"text_threshold_enabled": True},
])
def test_c5_cannot_silently_use_mock_rrf_or_c4(change):
    with pytest.raises(ValueError, match="C5 requires"):
        Settings(_env_file=None, **{
            "c5_search_enabled": True, "text_search_source": "service",
            "image_search_source": "service", **change})


@pytest.mark.parametrize("operation", ["image", "close"])
def test_shared_lock_serializes_image_and_shutdown_with_active_text(c5_case, monkeypatch, operation):
    adapter = runtime.build_c5_search_service(c5_case.settings)
    entered, release, competing = Event(), Event(), Event()
    original = adapter.service.search_text

    def blocked(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        return original(*args, **kwargs)

    monkeypatch.setattr(adapter.service, "search_text", blocked)
    if operation == "image":
        image_original = adapter.image_service.search_image

        def image(*args, **kwargs):
            competing.set()
            return image_original(*args, **kwargs)

        monkeypatch.setattr(adapter.image_service, "search_image", image)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            text = pool.submit(adapter.search_text, "chair", TextSearchFilters())
            assert entered.wait(5)
            other = (pool.submit(adapter.search_image, png(), TextSearchFilters()) if operation == "image"
                     else pool.submit(adapter.close))
            assert not competing.wait(0.05) and not other.done()
            release.set()
            assert len(text.result(timeout=5).hits) == 2
            other.result(timeout=5)
    finally:
        release.set()
        adapter.close()
    assert c5_case.clients[0].closes == 1
