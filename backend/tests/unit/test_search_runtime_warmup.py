"""A failed first inference must not publish a searchable runtime."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.core.config import Settings
from app.services import image_search_runtime, text_search_runtime


@pytest.fixture(params=["text", "image"])
def bootstrap(request, monkeypatch):
    kind = request.param
    runtime = text_search_runtime if kind == "text" else image_search_runtime
    if kind == "text":
        import app.search.index_manifest as manifest_module
        manifest_loader = "load_index_manifest"
    else:
        import app.search.image_index_manifest as manifest_module
        manifest_loader = "load_image_index_manifest"
    manifest = Mock()
    manifest.point_count = 2
    manifest.retrieval_config.candidate_limit = 200
    manifest.as_index_config.return_value.model_id = "openai/clip-vit-base-patch32"
    client = Mock()
    client.count.return_value = SimpleNamespace(count=2)
    encoder = Mock()
    monkeypatch.setattr(manifest_module, manifest_loader, Mock(return_value=manifest))
    monkeypatch.setattr(runtime, "open_client", Mock(return_value=client))
    monkeypatch.setattr(runtime, "load_encoder", Mock(return_value=encoder))
    settings = Settings(_env_file=None, **{
        f"{kind}_search_source": "service",
        f"{kind}_index_manifest": "index.json",
        f"{kind}_index_root": "handoff",
    })
    return SimpleNamespace(kind=kind, manifest=manifest, client=client, encoder=encoder,
        build=getattr(runtime, f"build_{kind}_search_service"), settings=settings)


def test_bootstrap_finishes_first_inference_before_publishing_service(bootstrap):
    case = bootstrap
    def first_inference(*args, **kwargs):
        case.manifest.check_encoder.assert_called_once_with(case.encoder)
        assert not case.client.close.called
        return [[1.0]] if case.kind == "image" else [1.0]
    encode = getattr(case.encoder, f"encode_{'images' if case.kind == 'image' else 'text'}")
    encode.side_effect = first_inference
    adapter = case.build(case.settings)
    assert adapter is not None
    encode.assert_called_once()
    case.manifest.make_store.return_value.upsert.assert_not_called()
    case.client.create_collection.assert_not_called()
    case.client.query_points.assert_not_called()
    if case.kind == "image":
        image = encode.call_args.args[0][0]
        with pytest.raises(ValueError, match="closed"):
            image.getpixel((0, 0))
    adapter.close()
    case.client.close.assert_called_once()


def test_first_inference_failure_keeps_search_unavailable_and_closes_client(bootstrap, caplog):
    case = bootstrap
    encode = getattr(case.encoder, f"encode_{'images' if case.kind == 'image' else 'text'}")
    encode.side_effect = RuntimeError("private-model-cache-path")
    assert case.build(case.settings) is None
    case.client.close.assert_called_once()
    case.client.query_points.assert_not_called()
    case.client.upsert.assert_not_called()
    assert "private-model-cache-path" not in caplog.text
