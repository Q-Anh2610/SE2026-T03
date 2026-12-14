"""SigLIP 2 text tests bằng model/tokenizer giả; không tải hoặc nạp weights."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import torch
from PIL import Image
from transformers.feature_extraction_utils import BatchFeature

from app.embedding import siglip2_encoder as module


@pytest.fixture
def setup_text(monkeypatch):
    features = torch.zeros((1, 768), dtype=torch.float64)
    features[0, :2] = torch.tensor([3.0, 4.0])
    image_processor = Mock()
    tokenizer = Mock(side_effect=lambda *args, **kwargs: BatchFeature({
        "input_ids": torch.tensor([[1, 2, 3]]),
        "attention_mask": torch.tensor([[1, 1, 1]]),
    }))

    def forward(**kwargs):
        assert torch.is_inference_mode_enabled()
        assert kwargs["input_ids"].device.type == "cpu"
        return features.clone()

    model = Mock()
    model.config.vision_config.hidden_size = 768
    model.config.text_config.max_position_embeddings = 64
    model.get_text_features.side_effect = forward
    image_loader, model_loader = Mock(return_value=image_processor), Mock(return_value=model)
    tokenizer_loader = Mock(return_value=tokenizer)
    monkeypatch.setattr(module.AutoImageProcessor, "from_pretrained", image_loader)
    monkeypatch.setattr(module.AutoModel, "from_pretrained", model_loader)
    monkeypatch.setattr(module.AutoTokenizer, "from_pretrained", tokenizer_loader)
    return SimpleNamespace(
        encoder=module.SigLIP2Encoder(local_files_only=True), model=model,
        tokenizer=tokenizer, tokenizer_loader=tokenizer_loader,
        image_processor=image_processor, image_loader=image_loader,
        model_loader=model_loader,
    )


def test_text_has_768_finite_unit_values_and_uses_text_forward(setup_text):
    vector = setup_text.encoder.encode_text("wooden chair")
    assert isinstance(vector, list)
    assert len(vector) == 768
    assert all(isinstance(value, float) for value in vector)
    assert vector == pytest.approx([0.6, 0.8] + [0.0] * 766)
    assert sum(value * value for value in vector) == pytest.approx(1.0)
    setup_text.model.get_image_features.assert_not_called()
    setup_text.image_processor.assert_not_called()


def test_lowercase_trim_fixed_padding_without_prompt(setup_text):
    query = "  A Wooden CHAIR  "
    setup_text.encoder.encode_text(query)
    setup_text.tokenizer.assert_called_once_with(
        ["a wooden chair"], padding="max_length", truncation=True,
        max_length=64, return_tensors="pt")
    assert query == "  A Wooden CHAIR  "
    assert setup_text.encoder.text_preprocessing_version == module.TEXT_PREPROCESSING_VERSION
    assert setup_text.encoder.preprocessing_version == module.PREPROCESSING_VERSION


def test_tokenizer_is_lazy_pinned_offline_and_reused(setup_text):
    setup_text.tokenizer_loader.assert_not_called()
    setup_text.encoder.encode_text("chair")
    setup_text.encoder.encode_text("table")
    setup_text.tokenizer_loader.assert_called_once_with(
        module.MODEL_ID, revision=module.MODEL_REVISION,
        use_fast=True, local_files_only=True)
    setup_text.model_loader.assert_called_once_with(
        module.MODEL_ID, revision=module.MODEL_REVISION, local_files_only=True)
    setup_text.model.eval.assert_called_once()


def test_token_limit_comes_from_checkpoint(setup_text):
    setup_text.model.config.text_config.max_position_embeddings = 19
    setup_text.encoder.encode_text("chair")
    assert setup_text.tokenizer.call_args.kwargs["max_length"] == 19


def test_explicit_cache_is_used_by_all_loaders(setup_text):
    setup_text.image_loader.reset_mock()
    setup_text.model_loader.reset_mock()
    encoder = module.SigLIP2Encoder(local_files_only=True, cache_dir="model-cache")
    encoder.encode_text("chair")
    shared = dict(revision=module.MODEL_REVISION, local_files_only=True, cache_dir="model-cache")
    setup_text.image_loader.assert_called_once_with(module.MODEL_ID, use_fast=False, **shared)
    setup_text.model_loader.assert_called_once_with(module.MODEL_ID, **shared)
    setup_text.tokenizer_loader.assert_called_once_with(module.MODEL_ID, use_fast=True, **shared)


@pytest.mark.parametrize("cache", ["", " ", False, 1, []])
def test_invalid_cache_is_rejected_before_loading(setup_text, cache):
    setup_text.image_loader.reset_mock()
    setup_text.model_loader.reset_mock()
    with pytest.raises(ValueError):
        module.SigLIP2Encoder(cache_dir=cache)
    setup_text.image_loader.assert_not_called()
    setup_text.model_loader.assert_not_called()


@pytest.mark.parametrize("query", [None, True, 1, ["chair"]])
def test_invalid_type_does_not_load_tokenizer(setup_text, query):
    with pytest.raises(TypeError):
        setup_text.encoder.encode_text(query)
    setup_text.tokenizer_loader.assert_not_called()
    setup_text.model.get_text_features.assert_not_called()


@pytest.mark.parametrize("query", ["", " \t\n ", "x" * 501])
def test_invalid_length_does_not_load_tokenizer(setup_text, query):
    with pytest.raises(ValueError):
        setup_text.encoder.encode_text(query)
    setup_text.tokenizer_loader.assert_not_called()
    setup_text.model.get_text_features.assert_not_called()


@pytest.mark.parametrize("query", ["  木  ", "  " + "木" * 500 + "  "])
def test_accepts_inclusive_unicode_length_bounds(setup_text, query):
    setup_text.encoder.encode_text(query)
    assert setup_text.tokenizer.call_args.args[0] == [query.strip().lower()]


@pytest.mark.parametrize("features", [
    torch.zeros((1, 768)), torch.full((1, 768), float("nan")),
    torch.full((1, 768), float("inf")), torch.full((1, 768), 3e38),
    torch.ones((1, 767)), torch.ones((2, 768)), torch.ones(768),
])
def test_invalid_text_output_is_rejected(setup_text, features):
    setup_text.model.get_text_features.side_effect = lambda **kwargs: features
    with pytest.raises(RuntimeError):
        setup_text.encoder.encode_text("chair")


def test_missing_offline_tokenizer_does_not_fall_back_or_run_model(setup_text):
    setup_text.tokenizer_loader.side_effect = OSError("missing local files")
    with pytest.raises(OSError):
        setup_text.encoder.encode_text("chair")
    setup_text.model.get_text_features.assert_not_called()
    assert setup_text.encoder.tokenizer is None


def test_image_only_call_does_not_require_tokenizer(setup_text, monkeypatch):
    encode_images = Mock(return_value=[[1.0]])
    monkeypatch.setattr(module, "encode_image_batches", encode_images)
    with Image.new("RGB", (1, 1)) as image:
        assert setup_text.encoder.encode_images([image]) == [[1.0]]
        encode_images.assert_called_once_with(setup_text.encoder, [image], batch_size=8)
    setup_text.tokenizer_loader.assert_not_called()


@pytest.fixture
def product_service(setup_text):
    from qdrant_client import QdrantClient
    from app.search.qdrant_store import IndexConfig, QdrantStore
    from app.search.text_search import TextSearchService

    encoder = setup_text.encoder
    client = QdrantClient(location=":memory:")
    store = QdrantStore(client, collection_name="siglip2_text_fixture", config=IndexConfig(
        model_id=encoder.model_id, model_revision=encoder.revision,
        dimension=encoder.dimension, preprocessing_version=encoder.preprocessing_version,
        dataset_snapshot="fixture-only", index_version="fixture-only",
    ))
    store.upsert([dict(asset_id="fixture-chair", metadata={"asset_id": "fixture-chair"},
                       vector=[0.6, 0.8] + [0.0] * 766)])
    try:
        yield TextSearchService(encoder, store)
    finally:
        client.close()


def test_adapter_works_with_product_text_search_service(product_service):
    from app.schemas.text_search import TextSearchFilters

    response = product_service.search_text("A CHAIR", TextSearchFilters())
    assert [hit.asset_id for hit in response.hits] == ["fixture-chair"]
    assert response.hits[0].score == pytest.approx(1.0)
    assert response.versions.model_version == f"{module.MODEL_ID}@{module.MODEL_REVISION}"


def test_missing_tokenizer_follows_product_unavailable_mapping(product_service, setup_text):
    from app.schemas.text_search import TextSearchFilters
    from app.search.vector_search import SearchUnavailableError

    setup_text.tokenizer_loader.side_effect = OSError("missing local files")
    with pytest.raises(SearchUnavailableError) as error:
        product_service.search_text("chair", TextSearchFilters())
    assert error.value.reason == "encoder_unavailable"
    setup_text.model.get_text_features.assert_not_called()
