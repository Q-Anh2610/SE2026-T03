"""C3: encoder fixtures + Qdrant tạm; không nạp weights/query reference index."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, fields, replace
from pathlib import Path
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from app.search.frozen_retrieval_config import (
    FrozenSourceBinding, load_frozen_config,
)
from app.search.frozen_text_search import (
    FrozenTextSearchService, create_frozen_text_search_service,
)
from app.search.experimental_text_search import RankedCandidate
from app.search.rrf import RRFConfig
from app.search.vector_search import SearchUnavailableError

from test_experimental_text_search import pair  # Reuse the existing isolated fixture.


ROOT = Path(__file__).resolve().parents[3]
SHA256 = "1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5"


@pytest.fixture
def frozen(pair):
    approved = load_frozen_config(ROOT / "evaluation/configs/issue114-w6-retrieval.frozen.json",
        expected_sha256=SHA256, repo_root=ROOT)
    # Synthetic source pins for the existing fixture, never advertised as live W6.
    pins = tuple(FrozenSourceBinding(**{
        field.name: getattr(source.provenance(200), field.name)
        for field in fields(FrozenSourceBinding)
    }) for source in (pair.clip, pair.e5))
    return replace(approved, source_bindings=pins, candidate_asset_ids=pair.clip.asset_ids,
        clip_index_root=pair.clip_root, clip_input_root=pair.clip_root,
        e5_index_root=pair.e5_root, artifact_sha256="f" * 64)


def service(pair, frozen):
    return FrozenTextSearchService(pair.clip, pair.e5, frozen=frozen)


def test_actual_w6_pins_reject_same_snapshot_pair_with_unapproved_indexes(pair):
    approved = load_frozen_config(ROOT / "evaluation/configs/issue114-w6-retrieval.frozen.json",
        expected_sha256=SHA256, repo_root=ROOT)
    with pytest.raises(SearchUnavailableError) as error:
        service(pair, approved)
    assert error.value.reason == "frozen_source_binding_mismatch"
    assert pair.clip_encoder.queries == pair.e5_encoder.queries == []


def test_factory_reuses_dependencies_and_returns_frozen_rrf_output(pair, frozen):
    runtime = create_frozen_text_search_service(frozen=frozen,
        clip_encoder=pair.clip_encoder, clip_client=pair.clip_client,
        e5_encoder=pair.e5_encoder, e5_client=pair.e5_client,
        clip_index_root=pair.clip_root, clip_input_root=pair.clip_root, e5_index_root=pair.e5_root)
    result = runtime.search_text("  chair  ", {"category": "chair"})
    original = pair.service.search_text("chair", {"category": "chair"}, config=frozen.rrf_config)
    assert result.hits == original.hits
    assert result.sources == original.sources
    assert result.raw_rankings == original.raw_rankings
    assert result.score_type == "rrf" and result.config_version.startswith("frozen-text-v1-")
    assert result.parameters["fusion_config_version"] == original.config_version
    assert result.parameters["frozen_config_sha256"] == "f" * 64
    assert result.parameters["rank_constant"] == 20
    assert result.parameters["weights"] == [1, 1]
    assert result.parameters["dependency_failure_policy"] == "error_no_silent_fallback"
    assert all(r.filters == {"category": "chair"} for r in result.raw_rankings)
    assert len(result.hits) == len({hit.asset_id for hit in result.hits}) == 100
    assert pair.clip_encoder.queries == pair.e5_encoder.queries == ["chair", "chair"]


@pytest.mark.parametrize("field", [field.name for field in fields(FrozenSourceBinding)])
@pytest.mark.parametrize("source", ["clip", "e5"])
def test_pin_drift_after_startup_fails_before_query(pair, frozen, monkeypatch, source, field):
    runtime = service(pair, frozen)
    provider = getattr(pair, source)
    provenance = provider.provenance(200)
    monkeypatch.setattr(provider, "provenance", lambda limit: replace(provenance, **{field: "changed"}))
    with pytest.raises(SearchUnavailableError) as error:
        runtime.search_text("chair", {})
    assert error.value.reason == "frozen_source_binding_mismatch"
    assert pair.clip_encoder.queries == pair.e5_encoder.queries == []


def test_candidates_and_config_cannot_drift(pair, frozen):
    with pytest.raises(SearchUnavailableError):
        service(pair, replace(frozen, candidate_asset_ids=frozen.candidate_asset_ids[:-1]))
    with pytest.raises(ValueError):
        service(pair, replace(frozen, rrf_config=RRFConfig(60, 200, 200, 200)))


def test_mathematical_tie_and_duplicates_keep_original_fusion_policy(pair, frozen, monkeypatch):
    runtime = service(pair, frozen)
    clip = pair.clip.search_text("chair", {})
    e5 = pair.e5.search_text("chair", {})
    clip = replace(clip, hits=(RankedCandidate("asset_000", 1, 1.0),
        RankedCandidate("asset_000", 2, 0.9), RankedCandidate("asset_001", 3, 0.8)))
    e5 = replace(e5, hits=(RankedCandidate("asset_001", 1, 1.0), RankedCandidate("asset_000", 2, 0.8)))
    monkeypatch.setattr(pair.clip, "search_text", lambda *a, **k: clip)
    monkeypatch.setattr(pair.e5, "search_text", lambda *a, **k: e5)
    result = runtime.search_text("chair", {})
    assert [h.asset_id for h in result.hits] == ["asset_000", "asset_001"]
    assert result.hits[0].score == result.hits[1].score == pytest.approx(1 / 21 + 1 / 22)
    assert [[c.rank for c in h.contributions] for h in result.hits] == [[1, 2], [2, 1]]


def test_valid_empty_keeps_both_sources_and_versions(pair, frozen):
    result = service(pair, frozen).search_text("chair", {"category": "absent"})
    assert result.hits == () and len(result.sources) == 2
    assert all(r.hits == () for r in result.raw_rankings)
    assert result.parameters["frozen_config_version"] == frozen.config_version


@pytest.mark.parametrize("source", ["clip", "e5"])
def test_source_failure_is_unavailable_without_partial_result(pair, frozen, monkeypatch, source):
    runtime = service(pair, frozen)
    monkeypatch.setattr(getattr(pair, source).encoder, "encode_text",
        Mock(side_effect=RuntimeError("private diagnostic")))
    with pytest.raises(SearchUnavailableError) as error:
        runtime.search_text("chair", {})
    assert error.value.reason == "encoder_unavailable"
    assert "private" not in str(error.value)


def test_first_source_drift_during_second_source_is_rejected(pair, frozen, monkeypatch):
    runtime = service(pair, frozen)
    original = pair.e5.search_text
    def changed(*args, **kwargs):
        result = original(*args, **kwargs)
        points, _ = pair.clip_client.scroll(pair.clip.store.collection_name, limit=1)
        pair.clip_client.set_payload(pair.clip.store.collection_name, {"category": "drift"},
            points=[points[0].id], wait=True)
        return result
    monkeypatch.setattr(pair.e5, "search_text", changed)
    with pytest.raises(SearchUnavailableError) as error:
        runtime.search_text("chair", {})
    assert error.value.reason == "clip_index_unavailable_or_incompatible"


def test_invalid_input_and_failure_release_lock_for_next_request(pair, frozen, monkeypatch):
    runtime = service(pair, frozen)
    with pytest.raises(ValidationError):
        runtime.search_text("   ", {})
    original = pair.e5_encoder.encode_text
    monkeypatch.setattr(pair.e5_encoder, "encode_text", Mock(side_effect=RuntimeError("failed")))
    with pytest.raises(SearchUnavailableError):
        runtime.search_text("chair", {})
    monkeypatch.setattr(pair.e5_encoder, "encode_text", original)
    with ThreadPoolExecutor(max_workers=1) as pool:
        assert pool.submit(runtime.search_text, "chair", {}).result(timeout=15).hits


@pytest.mark.parametrize("pair", ["dense"], indirect=True)
def test_concurrent_requests_and_no_writes_to_fixture_stores(pair, frozen, monkeypatch):
    runtime = service(pair, frozen)
    files = [p for root in (pair.clip_root, pair.e5_root) for p in root.iterdir() if p.is_file()]
    before = {p: p.read_bytes() for p in files}
    for client in (pair.clip_client, pair.e5_client):
        for method in ("upsert", "create_collection", "delete_collection", "set_payload", "delete"):
            monkeypatch.setattr(client, method, Mock(side_effect=AssertionError("write")))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: runtime.search_text("chair", {}), range(4)))
    assert all(asdict(result) == asdict(results[0]) for result in results)
    assert before == {p: p.read_bytes() for p in files}
    pair.clip.assert_ready()
    pair.e5.assert_ready()


def test_service_version_tracks_frozen_artifact_binding(pair, frozen):
    first = service(pair, frozen).search_text("chair", {})
    second = service(pair, replace(frozen, artifact_sha256="e" * 64)).search_text("chair", {})
    assert first.hits == second.hits
    assert first.config_version != second.config_version
