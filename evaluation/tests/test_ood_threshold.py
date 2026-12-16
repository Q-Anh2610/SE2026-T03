"""Arithmetic/contract fixtures only; no models, API or Qdrant."""

from copy import deepcopy
import json
from pathlib import Path

import pytest

from evaluation.ood_threshold import (
    SIGNAL_VERSION, check_lock, classify, evaluate, file_hash, operating_point, validate_queries,
)


def profile(score_type="cosine"):
    return {"identity": {"score_type": score_type, "config_version": "fixture", "filters": {}},
            "signal_version": SIGNAL_VERSION,
            "threshold_candidates": [0.3, 0.5, 0.7] if score_type == "cosine" else [0.05, 0.09]}


def query(qid, label):
    return {"query_id": qid, "query": "fixture " + qid, "query_group_id": qid,
            "label": label, "language": "en", "split": "validation",
            "provenance": "synthetic test fixture, not a reviewed real query",
            "relevant_asset_ids": ["a"] if label == "id" else [],
            "review": {"status": "reviewed", "reviewer": "fixture-reviewer",
                       "reviewed_at": "fixture-time", "rationale": "fixture",
                       "near_duplicate_groups_checked": True,
                       "candidate_coverage": "all_200_metadata_and_previews"}}


def observation(qid="q", score=0.5, *, p=None):
    return {"query_id": qid, "status": "success", "identity": (p or profile())["identity"],
            "hits": [{"asset_id": "a", "score": score}, {"asset_id": "b", "score": 0.1}]}


def criteria(**changes):
    return {"min_id": 1, "min_ood": 1, "max_id_false_rejection": 0.0,
            "max_ood_false_acceptance": 0.0, "min_ood_acceptance_drop": 0.5,
            "max_ndcg10_loss": 0.0, **changes}


@pytest.mark.parametrize("score,state", [(0.5, "accepted"), (0.499999999, "rejected_by_threshold"),
                                         (0.500000001, "accepted")])
def test_exact_boundary_and_whole_ranking(score, state):
    row = observation(score=score)
    original = deepcopy(row)
    assert classify(row, profile(), 0.5) == state
    assert row == original  # Lower-scoring hit stays in the raw ranking.


def test_empty_is_not_threshold_rejection_even_in_baseline():
    row = {**observation(), "hits": []}
    assert classify(row, profile(), 0.5) == "empty_before_threshold"
    assert classify(row, profile(), None) == "empty_before_threshold"


@pytest.mark.parametrize("status", ["dependency_error", "invalid_input"])
def test_errors_are_never_ood_rejections(status):
    row = {"query_id": "q", "status": status, "reason_code": "fixture_encoder_failure"}
    assert classify(row, profile(), 0.5) == status
    with pytest.raises(ValueError, match="invalid_error"):
        classify({**row, "hits": [{"asset_id": "a", "score": 0.5}]}, profile(), 0.5)


@pytest.mark.parametrize("change", [{"score_type": "rrf"}, {"config_version": "different"},
                                    {"filters": {"category": "chair"}}])
def test_identity_mismatch_aborts(change):
    row = observation()
    row["identity"] = {**row["identity"], **change}
    with pytest.raises(ValueError, match="mismatch"):
        classify(row, profile(), 0.5)


@pytest.mark.parametrize("score", [float("nan"), float("inf"), True, "0.5", 1.01, -1.01])
def test_malformed_scores_abort(score):
    with pytest.raises(ValueError, match="invalid_hit"):
        classify(observation(score=score), profile(), None)


@pytest.mark.parametrize("hits", [
    [{"asset_id": "a", "score": 0.5}, {"asset_id": "a", "score": 0.4}],
    [{"asset_id": "a", "score": 0.4}, {"asset_id": "b", "score": 0.5}],
    [{"asset_id": "b", "score": 0.5}, {"asset_id": "a", "score": 0.5}],
])
def test_duplicate_or_unsorted_rankings_abort(hits):
    with pytest.raises(ValueError, match="duplicate_or_unsorted"):
        classify({**observation(), "hits": hits}, profile(), 0.5)


def test_separate_rrf_scale_and_preregistered_thresholds():
    p = profile("rrf")
    row = {**observation(p=p), "hits": [{"asset_id": "a", "score": 0.09}]}
    assert classify(row, p, 0.09) == "accepted"
    with pytest.raises(ValueError, match="not_preregistered"):
        classify(row, p, 0.5)
    with pytest.raises(ValueError, match="invalid_hit"):
        classify(observation(p=p), p, None)


def test_all_id_denominator_and_distinct_no_match_groups():
    queries = [query("i1", "id"), query("i2", "id"), query("i3", "id"),
               query("i4", "id"), query("o", "ood"), query("s", "snapshot_missing"),
               query("u", "ambiguous")]
    rows = [observation("i1", 0.6), observation("i2", 0.4),
            {**observation("i3"), "hits": []},
            {"query_id": "i4", "status": "dependency_error", "reason_code": "fixture"},
            observation("o", 0.4), observation("s", 0.6), observation("u", 0.6)]
    point = operating_point(queries, rows, profile(), 0.5, {"a", "b"})
    assert point["id_retrieval"]["denominator"] == 4
    assert point["id_retrieval"]["ndcg@10"] == 0.25
    assert point["id_retrieval"]["recall@5"] == 0.25
    assert point["id_false_rejection"] == {"numerator": 1, "denominator": 3, "rate": 1/3}
    assert point["ood_false_acceptance"] == {"numerator": 0, "denominator": 1, "rate": 0.0}
    assert point["groups"]["snapshot_missing"]["accepted_all"]["numerator"] == 1
    assert point["groups"]["ambiguous"]["total"] == 1
    assert len(point["errors"]) == 1


def test_error_on_ood_cannot_make_threshold_eligible():
    rows = [observation("i", 0.6), {"query_id": "o", "status": "dependency_error", "reason_code": "fixture"}]
    report = evaluate([query("i", "id"), query("o", "ood")], rows, profile(), {"a", "b"}, criteria())
    assert report["decision"] == "insufficient_evidence"
    assert report["operating_points"][0]["ood_false_acceptance"]["rate"] is None


def test_no_ood_denominator_is_null_and_insufficient():
    report = evaluate([query("i", "id")], [observation("i")], profile(), {"a", "b"}, criteria())
    assert report["decision"] == "insufficient_evidence"
    assert report["operating_points"][0]["ood_false_acceptance"]["denominator"] == 0


def test_selection_and_no_threshold_baseline():
    queries = [query("i", "id"), query("o", "ood")]
    rows = [observation("i", 0.6), observation("o", 0.4)]
    report = evaluate(queries, rows, profile(), {"a", "b"}, criteria())
    assert report["decision"] == "use_within_evaluated_scope"
    assert report["threshold"] == 0.5
    assert report["operating_points"][0]["threshold"] is None
    assert report["operating_points"][0]["ood_false_acceptance"]["rate"] == 1.0


def test_constant_rrf_top1_cannot_separate_id_and_ood():
    p = profile("rrf")
    rows = [{**observation(qid, p=p), "hits": [{"asset_id": "a", "score": 0.09}]}
            for qid in ("i", "o")]
    assert evaluate([query("i", "id"), query("o", "ood")], rows, p, {"a"}, criteria())["decision"] == "do_not_use"


@pytest.mark.parametrize("mutation", ["unreviewed", "no_positive", "outside_candidate", "coverage", "duplicate", "groups"])
def test_review_and_label_checks(mutation):
    queries = [query("i", "id")]
    if mutation == "unreviewed":
        queries[0]["review"]["reviewer"] = None
    elif mutation == "no_positive":
        queries[0]["relevant_asset_ids"] = []
    elif mutation == "outside_candidate":
        queries[0]["relevant_asset_ids"] = ["outside"]
    elif mutation == "coverage":
        queries[0]["review"]["candidate_coverage"] = "metadata_only"
    elif mutation == "groups":
        queries[0]["review"]["near_duplicate_groups_checked"] = False
    else:
        queries.append(deepcopy(queries[0]))
    with pytest.raises(ValueError):
        validate_queries(queries, {"a"})


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "extra", "outside"])
def test_observation_coverage_checks(mutation):
    rows = [observation("i")]
    if mutation == "missing":
        rows = []
    elif mutation == "duplicate":
        rows *= 2
    elif mutation == "extra":
        rows.append(observation("o"))
    else:
        rows[0]["hits"][0]["asset_id"] = "outside"
    with pytest.raises(ValueError):
        operating_point([query("i", "id")], rows, profile(), None, {"a", "b"})


def test_checked_in_draft_cannot_be_used_as_locked_protocol():
    repo = Path(__file__).resolve().parents[2]
    path = repo / "evaluation/configs/issue209-ood-threshold.draft.json"
    with pytest.raises(ValueError, match="not_locked"):
        check_lock(path, repo / "data/benchmark/issue209-queries.draft.jsonl",
                   repo / "data/manifests/objaverse_200.json", expected_protocol_sha256=file_hash(path))
    with pytest.raises(ValueError, match="protocol_hash_mismatch"):
        check_lock(path, "unused", "unused", expected_protocol_sha256="0" * 64)


def test_draft_queries_remain_unreviewed():
    repo = Path(__file__).resolve().parents[2]
    queries = [json.loads(line) for line in
               (repo / "data/benchmark/issue209-queries.draft.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(queries) == 40
    assert all(q["label"] is None and q["review"]["reviewer"] is None for q in queries)
    assert all(q["relevant_asset_ids"] == [] for q in queries)
    validate_queries(queries, set(), reviewed=False)
    with pytest.raises(ValueError, match="unreviewed_label"):
        validate_queries(queries, set())


@pytest.fixture
def locked_inputs(tmp_path):
    queries_path, candidate_path, protocol_path = [tmp_path / name for name in ("queries.jsonl", "candidates.json", "protocol.json")]
    queries_path.write_text("\n".join(json.dumps(query(qid, label)) for qid, label in (("i", "id"), ("o", "ood"))), encoding="utf-8")
    candidate_path.write_text(json.dumps([{"asset_id": "a"}, {"asset_id": "b"}] +
                                         [{"asset_id": f"fixture-{i}"} for i in range(198)]), encoding="utf-8")
    document = {"schema_version": "issue209-ood-protocol-v1", "status": "locked",
                "language": "en", "filters": {}, "split": "validation",
                "run_authorization": {"approved_by": "fixture", "approved_at": "fixture-time", "scope": "synthetic only"},
                "queries_sha256": file_hash(queries_path), "candidate_sha256": file_hash(candidate_path),
                "query_count": 2, "label_counts": {"id": 1, "ood": 1},
                "profiles": {"clip": profile(), "rrf": profile("rrf")}, "criteria": criteria()}
    protocol_path.write_text(json.dumps(document), encoding="utf-8")
    return protocol_path, queries_path, candidate_path, document


def test_locked_reviewed_inputs_are_accepted(locked_inputs):
    path, queries, candidates, _ = locked_inputs
    _, rows, ids = check_lock(path, queries, candidates, expected_protocol_sha256=file_hash(path))
    assert len(rows) == 2 and len(ids) == 200


@pytest.mark.parametrize("mutation", ["authorization", "scope", "counts", "score_type", "queries_hash", "candidate_hash"])
def test_locked_input_mutation_is_refused(locked_inputs, mutation):
    path, queries, candidates, document = locked_inputs
    if mutation == "authorization":
        document["run_authorization"] = {}
    elif mutation == "scope":
        document["filters"] = {"category": "chair"}
    elif mutation == "counts":
        document["label_counts"] = {"id": 2}
    elif mutation == "score_type":
        document["profiles"]["clip"] = profile("rrf")
    elif mutation == "queries_hash":
        document["queries_sha256"] = "0" * 64
    else:
        document["candidate_sha256"] = "0" * 64
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ValueError):
        check_lock(path, queries, candidates, expected_protocol_sha256=file_hash(path))


def test_offline_cli_writes_bound_report_and_preserves_existing_output(locked_inputs, tmp_path):
    from scripts.evaluate_issue209_thresholds import main

    protocol, queries, candidates, _ = locked_inputs
    raw_path, output = tmp_path / "raw.json", tmp_path / "report.json"
    rows = [observation("i", 0.6), observation("o", 0.4)]
    rrf = [{**observation(qid, p=profile("rrf")), "hits": [{"asset_id": "a", "score": 0.09}]} for qid in ("i", "o")]
    raw_path.write_text(json.dumps({"protocol_sha256": file_hash(protocol), "queries_sha256": file_hash(queries),
                                    "profiles": {"clip": rows, "rrf": rrf}}), encoding="utf-8")
    args = ["--protocol", str(protocol), "--expected-protocol-sha256", file_hash(protocol),
            "--queries", str(queries), "--candidates", str(candidates), "--observations", str(raw_path),
            "--output", str(output)]
    assert main(args) == 0
    report = json.loads(output.read_bytes())
    assert report["profiles"]["clip"]["decision"] == "use_within_evaluated_scope"
    assert report["profiles"]["rrf"]["decision"] == "do_not_use"
    original = output.read_bytes()
    assert main(args) == 2
    assert output.read_bytes() == original
    raw_path.write_text(json.dumps({"protocol_sha256": "0" * 64, "queries_sha256": file_hash(queries),
                                    "profiles": {"clip": rows, "rrf": rrf}}), encoding="utf-8")
    assert main(args) == 2


@pytest.mark.parametrize("changes", [
    {"min_id": True}, {"min_ood": 0}, {"min_id": 1.0},
    {"max_id_false_rejection": -0.1}, {"max_ood_false_acceptance": 1.1},
    {"max_ndcg10_loss": float("nan")}, {"min_ood_acceptance_drop": False},
])
def test_lock_rejects_invalid_criteria_before_runtime(locked_inputs, changes):
    path, queries, candidates, document = locked_inputs
    document["criteria"].update(changes)
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid_selection_criteria"):
        check_lock(path, queries, candidates, expected_protocol_sha256=file_hash(path))


@pytest.mark.parametrize("criteria_value", [None, {}, [], "missing"])
def test_lock_requires_complete_criteria(locked_inputs, criteria_value):
    path, queries, candidates, document = locked_inputs
    document["criteria"] = criteria_value
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid_selection_criteria"):
        check_lock(path, queries, candidates, expected_protocol_sha256=file_hash(path))


@pytest.mark.parametrize("minimum", ["min_id", "min_ood"])
def test_preflight_rejects_insufficient_labels_before_budget_or_backend(
        locked_inputs, monkeypatch, minimum):
    from evaluation import ood_run

    path, queries, candidates, document = locked_inputs
    document["criteria"][minimum] = 16
    path.write_text(json.dumps(document), encoding="utf-8")
    # preflight resolves this exact candidate path; all files remain synthetic.
    root = path.parent
    target = root / "data/manifests/objaverse_200.json"
    target.parent.mkdir(parents=True)
    target.write_bytes(candidates.read_bytes())
    monkeypatch.setattr(ood_run, "budget_for", lambda *a: pytest.fail("runtime gate reached"))
    monkeypatch.setattr(ood_run, "cache_inventory", lambda *a: pytest.fail("cache touched"))
    with pytest.raises(ValueError, match="insufficient_reviewed_labels_before_run"):
        ood_run.preflight(root, path, queries, file_hash(path), root / "unused-cache")
