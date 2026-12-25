"""#244 synthetic scores/fake translator only; no weights, model or DB/network."""

from dataclasses import asdict, replace
from hashlib import sha256
import json
from math import inf, nextafter
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from app.embedding import vi_translator as mt
from app.schemas.clip_threshold import ThresholdDecision
from app.schemas.text_search import SearchExecutionVersions, TextSearchCandidates, TextSearchHit
from app.search.qdrant_store import IndexConfig
from app.search.text_search import TextSearchService
from app.search.vi_query import QueryProcessingConfig, QueryProcessor, VITextSearchService
from app.search.vi_ood import (
    C5Binding, OODConfig, VIOODTextSearchService, decide_ood, processor_language, verify_c5_binding,
)
from app.search.vi_ood_policy import canonical, expected_identity, load_policy, PACKAGED_POLICY_SHA256
from app.search.vector_search import SearchUnavailableError


def candidate_scores(scores):
    identity = expected_identity()
    return TextSearchCandidates(hits=[TextSearchHit(asset_id=f"asset-{i}", score=s) for i, s in enumerate(scores)],
        versions=SearchExecutionVersions(model_version=identity["model_id"] + "@" + identity["model_revision"],
            index_version=identity["index_version"], config_version=identity["base_config_version"],
            dataset_snapshot=identity["dataset_snapshot"]))


@pytest.fixture
def rig(tmp_path):
    identity = expected_identity()
    encoder = SimpleNamespace(model_id=identity["model_id"], revision=identity["model_revision"],
                              dimension=512, preprocessing_version=identity["preprocessing_version"])
    config = IndexConfig(encoder.model_id, encoder.revision, 512, encoder.preprocessing_version,
                         identity["dataset_snapshot"], identity["index_version"])
    store = SimpleNamespace(config=config, collection_name=identity["collection"],
                            vector_name=identity["vector_name"], client=object())
    baseline = TextSearchService(encoder, store)
    baseline.search_text = Mock(return_value=candidate_scores([0.5, 0.1, -0.1]))
    translator = SimpleNamespace(model_id=mt.MODEL_ID, revision=mt.MODEL_REVISION,
                                 preprocessing_version=mt.PREPROCESSING_VERSION,
                                 translate=Mock(return_value="a chair"))
    service = VITextSearchService(baseline, QueryProcessor(QueryProcessingConfig(enabled=True), translator))
    # Explicit fake receipt: binding factory tests below separately exercise audit guards.
    binding = C5Binding(service, store, encoder, store.client, canonical(identity))
    value = json.loads((Path(__file__).parents[2] / "app/search/vi_ood_policy.json").read_bytes())
    value.update(status="validated_candidate", threshold=0.4, validation_report_sha256="0" * 64)
    policy_path = tmp_path / "synthetic-policy.json"
    policy_path.write_text(json.dumps(value), encoding="utf-8")
    policy = load_policy(policy_path, expected_sha256=sha256(policy_path.read_bytes()).hexdigest())
    return SimpleNamespace(service=service, baseline=baseline, binding=binding, policy=policy, translator=translator)


def wrapper(rig, **kwargs):
    return VIOODTextSearchService(rig.service, binding=rig.binding, policy=rig.policy,
                                  config=OODConfig(enabled=True), **kwargs)


def test_packaged_policy_disabled_and_hash_pinned():
    policy = load_policy()
    assert policy.sha256 == PACKAGED_POLICY_SHA256
    assert policy.status == "disabled_pending_validation" and policy.threshold is None


def test_rollback_and_pending_policy_keep_raw_ranking_and_versions(rig):
    for config, policy, reason in [(OODConfig(), rig.policy, "disabled"),
                                   (OODConfig(True), load_policy(), "policy_not_validated")]:
        result = VIOODTextSearchService(rig.service, binding=rig.binding, config=config, policy=policy).search_text(
            "  ghế  ", {}, query_language="vi")
        assert result.candidates is result.raw.candidates
        assert result.raw.query.original_query == "ghế" and result.raw.query.retrieval_query == "a chair"
        assert result.decision.state == "not_applied" and result.decision.reason == reason
        assert all(getattr(result.decision, k) is None for k in
                   ("policy_version", "signal_version", "policy_sha256", "threshold", "top1_score"))


@pytest.mark.parametrize("score,state", [(nextafter(0.4, -inf), "rejected_by_threshold"),
    (0.4, "accepted"), (nextafter(0.4, inf), "accepted")])
def test_full_precision_inclusive_boundary(rig, score, state):
    rig.baseline.search_text.return_value = candidate_scores([score, 0.01])
    result = wrapper(rig).search_text("ghế", {}, query_language="vi")
    assert result.decision.state == state and result.decision.top1_score == score
    assert len(result.candidates.hits) == (0 if state == "rejected_by_threshold" else 2)
    assert len(result.raw.candidates.hits) == 2  # API still validates raw metadata before any success.


def test_query_decision_precedes_pagination_and_retains_low_scoring_hits(rig):
    result = wrapper(rig).search_text("ghế", {}, query_language="vi")
    assert result.decision.state == "accepted"
    assert [h.score for h in result.candidates.hits] == [0.5, 0.1, -0.1]
    assert result.candidates.hits[1:]  # Later pages may contain scores below the threshold.
    with pytest.raises(ValidationError):
        ThresholdDecision(state="accepted", reason="at_or_above_threshold", query_language="vi",
            policy_version=result.decision.policy_version, signal_version=result.decision.signal_version,
            threshold=0.4, top1_score=0.5)  # C4 DTO cannot represent #244; left unchanged.


def test_empty_is_not_ood_rejection(rig):
    rig.baseline.search_text.return_value = candidate_scores([])
    result = wrapper(rig).search_text("ghế", {}, query_language="vi")
    assert result.decision.state == "empty_before_threshold" and result.decision.top1_score is None
    assert result.candidates is result.raw.candidates


@pytest.mark.parametrize("language,reason", [("en", "language_outside_scope"), (None, "language_not_declared")])
def test_input_language_stays_separate_from_retrieval_language(rig, language, reason):
    result = wrapper(rig).search_text("chair", {}, query_language=language)
    assert result.decision.reason == reason and result.candidates is result.raw.candidates
    rig.translator.translate.assert_not_called()


@pytest.mark.parametrize("api,internal", [("vi", "vi"), ("en", "en"), ("und", None)])
def test_api_language_mapping_is_explicit(api, internal):
    assert processor_language(api) == internal


@pytest.mark.parametrize("value", [None, "auto", "VI", True])
def test_invalid_api_language_not_guessed(value):
    with pytest.raises(ValueError):
        processor_language(value)


@pytest.mark.parametrize("mode", ["rrf", "clip_image_to_preview", "mock"])
def test_modes_outside_scope_preserve_ranking(rig, mode):
    raw = rig.service.search_text("ghế", {}, query_language="vi")
    result = decide_ood(raw, {}, service=rig.service, binding=rig.binding, policy=rig.policy,
                        config=OODConfig(True), mode=mode)
    assert result.decision.reason == "mode_outside_scope" and result.candidates is raw.candidates


def test_effective_filters_and_smaller_window_outside_scope(rig):
    assert wrapper(rig).search_text("ghế", {"category": None}, query_language="vi").decision.state == "accepted"
    result = wrapper(rig).search_text("ghế", {"category": "chair"}, query_language="vi")
    assert result.decision.reason == "filters_outside_scope" and result.candidates is result.raw.candidates
    assert wrapper(rig).search_text("ghế", {}, query_language="vi", candidate_limit=10).decision.reason == "candidate_window_outside_scope"


def test_unverified_identity_and_changed_store_cannot_apply(rig):
    result = VIOODTextSearchService(rig.service, config=OODConfig(True), policy=rig.policy).search_text(
        "ghế", {}, query_language="vi")
    assert result.decision.reason == "identity_unverified"
    rig.baseline.store.collection_name = "different-collection"
    result = wrapper(rig).search_text("ghế", {}, query_language="vi")
    assert result.decision.reason == "identity_outside_scope" and result.candidates is result.raw.candidates


@pytest.mark.parametrize("field,value", [("index_manifest_sha256", "a" * 64), ("candidate_count", 200),
    ("vector_name", "other"), ("processor_version", "other"), ("translator_revision", "other"),
    ("model_revision", "other"), ("source_manifest_sha256", "b" * 64), ("config_version", "other")])
def test_binding_identity_guards_all_pins(rig, field, value):
    identity = expected_identity()
    identity[field] = value
    rig.binding = replace(rig.binding, identity_json=canonical(identity))
    result = wrapper(rig).search_text("ghế", {}, query_language="vi")
    assert result.decision.reason == "identity_outside_scope"


def test_wrong_result_versions_or_processor_config_cannot_apply(rig):
    original = rig.baseline.search_text.return_value
    rig.baseline.search_text.return_value = original.model_copy(update={
        "versions": original.versions.model_copy(update={"index_version": "other"})})
    assert wrapper(rig).search_text("ghế", {}, query_language="vi").decision.reason == "identity_outside_scope"
    rig.baseline.search_text.return_value = original
    rig.service.processor.config = QueryProcessingConfig(enabled=True, cache_size=0)
    assert wrapper(rig).search_text("ghế", {}, query_language="vi").decision.reason == "identity_outside_scope"


def test_processing_disabled_never_relabels_vi_as_english(rig):
    rig.service.processor = QueryProcessor()
    result = wrapper(rig).search_text("ghế", {}, query_language="vi")
    assert result.decision.reason == "processing_outside_scope" and result.raw.query.input_language == "vi"


def test_dependency_error_propagates_and_does_not_retry_or_reject(rig):
    rig.translator.translate.side_effect = RuntimeError("private details")
    with pytest.raises(SearchUnavailableError) as error:
        wrapper(rig).search_text("ghế", {}, query_language="vi")
    assert error.value.reason == "translation_unavailable"
    rig.baseline.search_text.assert_not_called()
    rig.translator.translate.side_effect = None
    rig.baseline.search_text.side_effect = SearchUnavailableError("index_unavailable")
    with pytest.raises(SearchUnavailableError) as error:
        wrapper(rig).search_text("ghế", {}, query_language="vi")
    assert error.value.reason == "index_unavailable" and rig.baseline.search_text.call_count == 1


def test_input_error_propagates_before_translation(rig):
    with pytest.raises(ValueError):
        wrapper(rig).search_text(" ", {}, query_language="vi")
    rig.translator.translate.assert_not_called()


def test_invalid_score_cannot_become_a_rejection(rig):
    bad = candidate_scores([0.5]).model_copy(update={"hits": [TextSearchHit.model_construct(asset_id="x", score=float("nan"))]})
    rig.baseline.search_text.return_value = bad
    with pytest.raises(ValidationError):
        wrapper(rig).search_text("ghế", {}, query_language="vi")


def test_binding_factory_checks_native_manifest_and_audit(rig, monkeypatch, tmp_path):
    from app.search import snapshot_index as index
    audit = {"asset_count": 1000, "point_count": 1000, "point_payload_vector_sha256": "x"}
    manifest = {"profile": "clip", "asset_count": 1000, "audit": audit}
    loader, auditor = Mock(return_value=(manifest, object())), Mock(return_value=audit)
    monkeypatch.setattr(index, "load_index", loader)
    monkeypatch.setattr(index, "audit_index", auditor)
    binding = verify_c5_binding(rig.service, tmp_path)
    assert binding.service is rig.service
    assert loader.call_args.kwargs["expected_manifest_sha256"] == expected_identity()["index_manifest_sha256"]
    auditor.return_value = {**audit, "asset_count": 999}
    with pytest.raises(SearchUnavailableError):
        verify_c5_binding(rig.service, tmp_path)


def test_native_manifest_hash_failure_is_dependency_error(rig, tmp_path):
    (tmp_path / "index-manifest.json").write_bytes(b"{}")
    with pytest.raises(SearchUnavailableError) as error:
        verify_c5_binding(rig.service, tmp_path)
    assert error.value.reason == "ood_binding_unavailable_or_incompatible"


def test_custom_policy_requires_external_pin_and_rejects_tampering(rig, tmp_path):
    path = tmp_path / "changed.json"
    path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="external_policy_sha256_required"):
        load_policy(path)
    with pytest.raises(ValueError, match="ood_policy_hash_mismatch"):
        load_policy(path, expected_sha256=rig.policy.sha256)


@pytest.mark.parametrize("change", [lambda v: v.update(threshold=True), lambda v: v.update(threshold=float("inf")),
    lambda v: v["identity"].update(candidate_count=200), lambda v: v.update(extra="unused"),
    lambda v: v.update(status="disabled_pending_validation")])
def test_invalid_policy_never_loads_even_with_matching_byte_hash(tmp_path, change):
    value = {"schema": "issue244-vi-c5-ood-policy-v1", "policy_version": "issue244-vi-c5-ood-v1",
             "signal_version": "vi-translated-c5-top1-full-precision-ge-v1", "status": "validated_candidate",
             "threshold": 0.4, "identity": expected_identity(), "validation_report_sha256": "0" * 64}
    change(value)
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(ValueError):
        load_policy(path, expected_sha256=sha256(path.read_bytes()).hexdigest())
