"""Serialize actual service result types, with synthetic values, no model run."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path

import pytest

from app.search.experimental_text_search import (
    FusionSearchResult, RankedCandidate, SourceProvenance, SourceRanking,
)
from app.search.rrf import RRFConfig, reciprocal_rank_fusion
from evaluation.ood_threshold import observation_from_result


def profiles():
    path = Path(__file__).resolve().parents[3] / "evaluation/configs/issue209-ood-threshold.draft.json"
    return json.loads(path.read_bytes())["profiles"]


def clip_result():
    p = profiles()["clip"]["identity"]
    return SourceRanking("clip_text_to_preview", (RankedCandidate("a", 1, 0.5),), {},
                         SourceProvenance(**p["sources"][0]))


def rrf_result():
    p = profiles()["rrf"]["identity"]
    hits = reciprocal_rank_fusion(["a"], ["a"], config=RRFConfig(20, 200, 200, 200)).hits
    return FusionSearchResult(hits, p["config_version"], {}, p["parameters"],
        p["candidate_snapshot"], p["source_manifest_sha256"], p["candidate_ids_sha256"],
        p["corpus_sha256"], p["recipe_version"],
        tuple(SourceProvenance(**s) for s in p["sources"]), ())


@pytest.mark.parametrize("name,factory", [("clip", clip_result), ("rrf", rrf_result)])
def test_existing_result_types_preserve_scores_and_provenance(name, factory):
    result = factory()
    row = observation_from_result("fixture", result, profiles()[name])
    assert row["identity"] == profiles()[name]["identity"]
    assert row["hits"][0]["score"] == result.hits[0].score
    assert row["raw_result"]["score_type"] == result.score_type
    json.dumps(row, allow_nan=False)


def test_actual_c3_version_recipe_matches_protocol():
    from app.search.e5_index import digest, json_bytes
    from app.search.frozen_text_search import SERVICE_POLICY
    from app.search.experimental_text_search import AUDIT_POLICY

    p = profiles()["rrf"]["identity"]
    params = p["parameters"]
    assert params["service_policy"] == SERVICE_POLICY
    assert params["audit_policy"] == AUDIT_POLICY
    base = {k: v for k, v in params.items() if k not in {
        "fusion_config_version", "frozen_config_version", "frozen_config_sha256",
        "dependency_failure_policy", "service_policy"}}
    assert params["fusion_config_version"] == "experimental-fusion-v1-" + digest(json_bytes(base))[:16]
    assert p["config_version"] == "frozen-text-v1-" + digest(json_bytes(params))[:16]


@pytest.mark.parametrize("mutation", ["revision", "index", "score_type", "config", "filters", "parameters", "candidate_ids"])
def test_result_binding_mismatch_is_not_an_ood_rejection(mutation):
    result = rrf_result()
    if mutation in {"revision", "index"}:
        changed = replace(result.sources[0], **{
            "model_revision" if mutation == "revision" else "index_version": "different"})
        result = replace(result, sources=(changed, result.sources[1]))
    elif mutation == "score_type":
        result = replace(result, score_type="cosine")
    elif mutation == "config":
        result = replace(result, config_version="different")
    elif mutation == "filters":
        result = replace(result, filters={"category": "chair"})
    elif mutation == "candidate_ids":
        result = replace(result, candidate_ids_sha256="0" * 64)
    else:
        result = replace(result, parameters={**deepcopy(result.parameters), "rank_constant": 60})
    with pytest.raises(ValueError, match="mismatch"):
        observation_from_result("fixture", result, profiles()["rrf"])


def test_clip_and_rrf_profiles_are_not_interchangeable():
    with pytest.raises(ValueError, match="mismatch"):
        observation_from_result("fixture", clip_result(), profiles()["rrf"])
