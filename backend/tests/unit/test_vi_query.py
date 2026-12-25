"""#240 fixtures only: synthetic vectors, fake translator, no model/network/DB."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock
import sys
import time
import unicodedata

import pytest
from qdrant_client import QdrantClient

from app.embedding import vi_translator as mt
from app.schemas.text_search import TextSearchFilters
from app.search.qdrant_store import IndexConfig, QdrantStore
from app.search.text_search import TextSearchService
from app.search.vi_query import (
    C5_INDEX, C5_SNAPSHOT, CLIP_PIN, QueryProcessingConfig, QueryProcessor, VITextSearchService,
)
from app.search.vector_search import SearchUnavailableError


def translator(text="a blue chair"):
    return SimpleNamespace(model_id=mt.MODEL_ID, revision=mt.MODEL_REVISION,
                           preprocessing_version=mt.PREPROCESSING_VERSION,
                           translate=Mock(return_value=text))


def enabled(fake=None, **options):
    return QueryProcessor(QueryProcessingConfig(enabled=True, **options),
                          fake if fake is not None else translator())


@pytest.mark.parametrize("language,mode", [("vi", "disabled"), ("en", "disabled"), (None, "disabled")])
def test_disabled_needs_no_translator_and_preserves_internal_whitespace(language, mode):
    result = QueryProcessor().process("  bàn  gỗ  ", query_language=language)
    assert result.original_query == result.retrieval_query == "bàn  gỗ"
    assert result.input_language == result.retrieval_language == language
    assert result.mode == mode and result.translator_model is None


@pytest.mark.parametrize("language,mode", [("en", "english_passthrough"), (None, "unspecified_passthrough")])
def test_enabled_english_and_unspecified_never_call_translator(language, mode):
    fake = translator()
    result = enabled(fake).process("blue  sofa", query_language=language)
    assert result.retrieval_query == "blue  sofa" and result.mode == mode
    fake.translate.assert_not_called()


def test_nfc_whitespace_mixed_query_cache_and_provenance():
    fake = translator("  a blue  sofa ")
    processor = enabled(fake)
    original = unicodedata.normalize("NFD", "ghế sofa màu xanh")
    first = processor.process("  " + original + "  ", query_language="vi")
    second = processor.process("ghế\tsofa màu xanh", query_language="vi")
    assert first.original_query == original
    assert first.input_language == "vi" and first.retrieval_language == "en"
    assert first.retrieval_query == second.retrieval_query == "a blue sofa"
    assert not first.cache_hit and second.cache_hit
    assert first.translator_model == mt.MODEL_ID and first.translator_revision == mt.MODEL_REVISION
    assert first.translator_preprocessing == mt.PREPROCESSING_VERSION
    assert fake.translate.call_count == 1
    assert fake.translate.call_args.args == ("ghế sofa màu xanh",)


@pytest.mark.parametrize("query", [None, 12, "", "   ", "x" * 501, "a\x00b", "x\ud800"])
def test_invalid_query_never_calls_translator(query):
    fake = translator()
    with pytest.raises(ValueError):
        enabled(fake).process(query, query_language="vi")
    fake.translate.assert_not_called()


@pytest.mark.parametrize("language", ["VI", "auto", "fr", True, "vi-en"])
def test_unknown_language_is_explicit_error(language):
    with pytest.raises(ValueError):
        enabled().process("ghế", query_language=language)


@pytest.mark.parametrize("output", [None, "", " ", "a\x00b", "x" * 501])
def test_invalid_output_is_not_cached_and_does_not_fallback(output):
    fake = translator(output)
    processor = enabled(fake)
    for _ in range(2):
        with pytest.raises(SearchUnavailableError) as error:
            processor.process("ghế", query_language="vi")
        assert error.value.reason == "translation_unavailable"
        assert str(error.value) == "Dịch vụ tìm kiếm chưa sẵn sàng."
    assert fake.translate.call_count == 2


def test_dependency_and_timeout_errors_are_typed_without_exception_text():
    fake = translator()
    fake.translate.side_effect = RuntimeError("private path must not escape")
    processor = enabled(fake)
    with pytest.raises(SearchUnavailableError, match="Dịch vụ") as error:
        processor.process("ghế", query_language="vi")
    assert error.value.reason == "translation_unavailable" and error.value.__suppress_context__
    fake.translate.side_effect = TimeoutError()
    with pytest.raises(SearchUnavailableError) as error:
        processor.process("ghế", query_language="vi")
    assert error.value.reason == "translation_timeout"


def test_late_translation_is_rejected_and_not_cached(monkeypatch):
    fake = translator()
    processor = enabled(fake)
    clock = iter([0, 0, 11])
    monkeypatch.setattr("app.search.vi_query.time.monotonic", lambda: next(clock))
    with pytest.raises(SearchUnavailableError) as error:
        processor.process("ghế", query_language="vi")
    assert error.value.reason == "translation_timeout" and not processor._cache


def test_cache_is_bounded_lru_and_can_be_disabled():
    fake = translator()
    processor = enabled(fake, cache_size=2)
    for query in ("một", "hai", "một", "ba", "hai"):
        processor.process(query, query_language="vi")
    assert fake.translate.call_count == 4 and len(processor._cache) == 2
    processor = enabled(fake, cache_size=0)
    processor.process("một", query_language="vi")
    processor.process("một", query_language="vi")
    assert fake.translate.call_count == 6 and not processor._cache


def test_concurrent_same_query_translates_once():
    fake = translator()
    processor = enabled(fake)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: processor.process("ghế", query_language="vi"), range(8)))
    assert fake.translate.call_count == 1
    assert sum(not r.cache_hit for r in results) == 1


def test_lock_wait_is_bounded():
    processor = enabled(translation_timeout_seconds=0.01)
    with processor._lock, ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(processor.process, "ghế", query_language="vi")
        with pytest.raises(SearchUnavailableError) as error:
            future.result(timeout=2)
        assert error.value.reason == "translation_timeout"


@pytest.mark.parametrize("field,value", [("revision", "wrong"), ("model_id", "wrong"),
                                       ("preprocessing_version", "wrong")])
def test_translator_pin_checked_at_startup_and_again_before_cache(field, value):
    fake = translator()
    processor = enabled(fake)
    processor.process("ghế", query_language="vi")
    setattr(fake, field, value)
    with pytest.raises(SearchUnavailableError):
        processor.process("ghế", query_language="vi")
    with pytest.raises(SearchUnavailableError):
        enabled(fake)


@pytest.mark.parametrize("options", [{"enabled": 1}, {"cache_size": True}, {"cache_size": 513},
                                      {"translation_timeout_seconds": float("nan")},
                                      {"translation_timeout_seconds": 11}])
def test_invalid_config(options):
    with pytest.raises(ValueError):
        QueryProcessingConfig(**options)


def test_config_identity_changes_with_policy_options():
    config = QueryProcessingConfig(enabled=True)
    assert config.version != replace(config, enabled=False).version
    assert config.version != replace(config, cache_size=0).version
    assert config.version == QueryProcessingConfig(enabled=True).version


@pytest.fixture
def retrieval():
    client = QdrantClient(location=":memory:")
    config = IndexConfig(CLIP_PIN[0], CLIP_PIN[1], CLIP_PIN[2], CLIP_PIN[3], C5_SNAPSHOT, C5_INDEX)
    store = QdrantStore(client, collection_name="fixture_c5_not_real_index", config=config)
    store.ensure_collection()
    vector = [1.0] + [0.0] * 511
    store.upsert([{"asset_id": aid, "metadata": {"asset_id": aid, "category": category,
                  "formats": ["glb"], "face_count": 20}, "vector": vector}
                  for aid, category in [("z", "chair"), ("a", "chair"), ("b", "table")]])
    encoder = SimpleNamespace(model_id=CLIP_PIN[0], revision=CLIP_PIN[1], dimension=512,
                              preprocessing_version=CLIP_PIN[3], encode_text=Mock(return_value=vector))
    baseline = TextSearchService(encoder, store)
    try:
        yield baseline, client
    finally:
        client.close()


def test_translated_search_preserves_filters_ties_ids_and_versions(retrieval):
    baseline, client = retrieval
    before = client.scroll(baseline.store.collection_name, with_payload=True, with_vectors=True)[0]
    wrapper = VITextSearchService(baseline, enabled(translator("a blue chair")))
    result = wrapper.search_text("ghế xanh", {"category": "chair", "format": "glb", "face_count_min": 20},
                                 query_language="vi", candidate_limit=1)
    assert [h.asset_id for h in result.candidates.hits] == ["a"]
    assert result.candidates.hits[0].score == pytest.approx(1)
    baseline.encoder.encode_text.assert_called_once_with("a blue chair")
    versions = result.candidates.versions
    assert versions.model_version == f"{CLIP_PIN[0]}@{CLIP_PIN[1]}"
    assert versions.index_version == C5_INDEX and versions.dataset_snapshot == C5_SNAPSHOT
    assert versions.config_version.startswith("clip-text-exact-all-filtered-v1-k1+issue240-vi-query-v1-")
    assert before == client.scroll(baseline.store.collection_name, with_payload=True, with_vectors=True)[0]


def test_disabled_is_exact_baseline_and_enabled_english_has_identical_ranking(retrieval):
    baseline, _ = retrieval
    expected = baseline.search_text("blue  chair", TextSearchFilters())
    disabled = VITextSearchService(baseline, QueryProcessor()).search_text("blue  chair", {}, query_language="en")
    english = VITextSearchService(baseline, enabled()).search_text("blue  chair", {}, query_language="en")
    assert disabled.candidates == expected
    assert english.candidates.hits == expected.hits
    assert english.candidates.versions.config_version != expected.versions.config_version


def test_translation_error_stops_before_encoder_or_qdrant_query(retrieval, monkeypatch):
    baseline, client = retrieval
    fake = translator()
    fake.translate.side_effect = OSError("dependency missing")
    query = Mock(wraps=client.query_points)
    monkeypatch.setattr(client, "query_points", query)
    with pytest.raises(SearchUnavailableError):
        VITextSearchService(baseline, enabled(fake)).search_text("ghế", {}, query_language="vi")
    baseline.encoder.encode_text.assert_not_called()
    query.assert_not_called()


def test_encoder_and_index_pin_fail_before_translation(retrieval):
    baseline, _ = retrieval
    fake = translator()
    wrapper = VITextSearchService(baseline, enabled(fake))
    baseline.encoder.revision = "wrong"
    with pytest.raises(SearchUnavailableError) as error:
        wrapper.search_text("ghế", {}, query_language="vi")
    assert error.value.reason == "translation_requires_pinned_clip"
    baseline.encoder.revision = CLIP_PIN[1]
    baseline.store.config = replace(baseline.store.config, index_version="candidate200")
    with pytest.raises(SearchUnavailableError) as error:
        wrapper.search_text("ghế", {}, query_language="vi")
    assert error.value.reason == "translation_requires_c5_index"
    fake.translate.assert_not_called()


def test_existing_collection_guard_remains_active(retrieval):
    baseline, client = retrieval
    client.delete_collection(baseline.store.collection_name)
    with pytest.raises(SearchUnavailableError) as error:
        VITextSearchService(baseline, enabled()).search_text("ghế", {}, query_language="vi")
    assert error.value.reason == "index_unavailable_or_incompatible"


def test_snapshot_file_hash_guard_without_weights(tmp_path, monkeypatch):
    monkeypatch.setattr(mt, "FILES", {"source.spm": "0" * 64})
    (tmp_path / "source.spm").write_bytes(b"fixture")
    with pytest.raises(ValueError, match="snapshot"):
        mt.verify_snapshot(tmp_path)


def test_real_translator_generation_policy_with_fake_model(monkeypatch):
    # Exercise actual adapter method, not actual weights/tokenizer.
    monkeypatch.setitem(sys.modules, "transformers", SimpleNamespace(
        StoppingCriteria=object, StoppingCriteriaList=list))
    instance = object.__new__(mt.MarianVITranslator)
    tokens = SimpleNamespace(shape=(1, 4))
    output = Mock()
    output.shape = (1, 5)
    output.__getitem__ = Mock(return_value=[1, 2, 0])
    instance.tokenizer = Mock(return_value={"input_ids": tokens})
    instance.tokenizer.decode.return_value = "a chair"
    instance.model = SimpleNamespace(generate=Mock(return_value=output))
    instance.torch = SimpleNamespace(inference_mode=nullcontext)
    assert instance.translate("ghế", deadline=time.monotonic() + 10) == "a chair"
    assert instance.tokenizer.call_args.kwargs["truncation"] is False
    options = instance.model.generate.call_args.kwargs
    assert options["num_beams"] == 1 and options["do_sample"] is False
    assert options["max_new_tokens"] == 96
    tokens.shape = (1, 129)
    with pytest.raises(ValueError, match="input_token_limit"):
        instance.translate("ghế", deadline=time.monotonic() + 10)
    tokens.shape = (1, 4)
    output.shape = (1, 97)
    with pytest.raises(ValueError, match="output_token_limit"):
        instance.translate("ghế", deadline=time.monotonic() + 10)
