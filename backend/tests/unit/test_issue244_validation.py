"""Synthetic input/selection fixtures; no model, benchmark, network or index opened."""

from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from scripts import issue244_inputs as inputs
from scripts import validate_issue244 as runner
from app.search.vi_ood_policy import CANDIDATES_SHA256, expected_identity, strict_json


@pytest.fixture
def dataset():
    protocol, _ = inputs.read_protocol()
    seed = inputs.read_rows(inputs.REPO / protocol["seed_path"])
    candidates = sorted({a for r in seed for a in r["relevant_asset_ids"]})
    candidates += [f"fixture-asset-{i:04}" for i in range(1000 - len(candidates))]
    rows = deepcopy(seed)
    for label, count in protocol["missing_counts"].items():
        for i in range(count):
            name = f"synthetic-{label}-{i}"
            rows.append({"query_id": name, "query_group_id": name, "query": f"truy vấn giả lập {label} {i}",
                "language": "vi", "split": "validation", "label": label,
                "relevant_asset_ids": [candidates[0]] if label == "id" else [],
                "qrels_scope": "known_positives" if label == "id" else "not_applicable",
                "review_status": "reviewed", "reviewed_by": "synthetic_fixture_not_human_evidence",
                "evidence": "fixture://synthetic-label", "rationale": "Nhãn giả lập dành riêng cho unit test."})
    receipt = {"schema": "issue244-label-receipt-v1", "snapshot": "home-interior-1000-v1",
        "candidate_ids_sha256": CANDIDATES_SHA256, "queries_sha256": "0" * 64,
        "validation_only": True, "near_duplicate_groups_reviewed": True, "published_test_intents_excluded": True,
        "domain_labels_from_scores": False, "query_group_ids": sorted(r["query_group_id"] for r in rows),
        "reviewed_by": "synthetic_fixture", "review_reference": "fixture://synthetic-review"}
    return SimpleNamespace(protocol=protocol, seed=seed, rows=rows, receipt=receipt, candidates=candidates)


def validate(data):
    return inputs.validate_rows(data.protocol, data.rows, data.receipt, data.seed, data.candidates, "0" * 64)


def observations(data, *, id_score=0.6, ood_score=0.2):
    identity = expected_identity()
    result = []
    for row in data.rows:
        score = id_score if row["label"] == "id" else ood_score if row["label"] == "ood" else 0.65
        aid = row["relevant_asset_ids"][0] if row["label"] == "id" else data.candidates[0]
        result.append({"query_id": row["query_id"], "status": "ok", "ranking": [{"asset_id": aid, "score": score}],
            "query_processing": {"original_query": row["query"], "input_language": "vi", "retrieval_language": "en",
                "retrieval_query": "synthetic generated translation", "mode": "translated", "cache_hit": False,
                **{k: identity[k] for k in ("processor_version", "translator_model", "translator_revision", "translator_preprocessing")}},
            "versions": {"model_version": identity["model_id"] + "@" + identity["model_revision"],
                "index_version": identity["index_version"], "config_version": identity["config_version"],
                "dataset_snapshot": identity["dataset_snapshot"]}, "identity": identity,
            "decision": {"state": "not_applied", "reason": "policy_not_validated"}})
    return result


def test_complete_fixture_and_historical_seed_have_expected_counts(dataset):
    rows = validate(dataset)
    assert len(rows) == 40 and rows == sorted(rows, key=lambda r: r["query_id"])
    assert len(dataset.seed) == 6
    assert sorted(len(r["relevant_asset_ids"]) for r in dataset.seed) == [2, 4, 6, 7, 12, 16]


@pytest.mark.parametrize("change", [
    lambda d: d.rows[-1].update(split="test"),
    lambda d: d.rows[-1].update(language="en"),
    lambda d: d.rows[-1].update(review_status="draft"),
    lambda d: d.rows[-1].update(query_group_id=d.rows[0]["query_group_id"]),
    lambda d: d.rows[-1].update(query_group_id=d.protocol["published_k3_test_group_ids_excluded"][0]),
    lambda d: d.rows[-1].update(query=d.rows[0]["query"]),
    lambda d: d.rows[-1].update(label="ood", relevant_asset_ids=[d.candidates[0]]),
    lambda d: d.rows[-1].update(rationale=""),
    lambda d: d.rows[0].update(query="thay câu lịch sử"),
    lambda d: d.receipt.update(domain_labels_from_scores=True),
    lambda d: d.receipt.update(near_duplicate_groups_reviewed=False),
    lambda d: d.receipt.update(queries_sha256="1" * 64),
])
def test_unreviewed_leaking_or_relabelled_inputs_block(dataset, change):
    change(dataset)
    with pytest.raises(ValueError):
        validate(dataset)


def test_id_cannot_be_inferred_without_positives(dataset):
    row = next(r for r in dataset.rows if r["label"] == "id" and r["query_id"].startswith("synthetic"))
    row["relevant_asset_ids"] = []
    with pytest.raises(ValueError, match="id_requires_positive_evidence"):
        validate(dataset)


def test_new_input_lock_requires_exact_bytes_and_immutable_protocol(dataset, tmp_path):
    path = tmp_path / "protocol.json"
    inputs.write_json(path, dataset.protocol)
    with pytest.raises(ValueError, match="protocol_hash_mismatch"):
        inputs.read_protocol(path, "0" * 64)
    changed = deepcopy(dataset.protocol)
    changed["selection"]["maximum_ood_false_acceptance_rate"] = 1.0
    changed_path = tmp_path / "changed.json"
    inputs.write_json(changed_path, changed)
    with pytest.raises(ValueError, match="protocol_changed_requires_new_version"):
        inputs.read_protocol(changed_path, inputs.file_hash(changed_path))


def test_missing_labels_preflight_stops_before_cache_memory_or_model_imports(dataset, monkeypatch):
    monkeypatch.setattr(runner, "index_metadata", lambda root, protocol: dataset.candidates)
    cache = Mock(side_effect=AssertionError("no cache/model access"))
    memory = Mock(side_effect=AssertionError("no worker admission without labels"))
    monkeypatch.setattr(runner.mt, "cached_snapshot", cache)
    monkeypatch.setattr(runner, "available_memory", memory)
    args = SimpleNamespace(protocol=inputs.TEMPLATE, protocol_sha=None, index_root="unused")
    result = runner.preflight(args)
    assert not result["ready"] and not result["model_loaded"]
    assert result["missing_counts"] == {"id": 9, "ood": 16, "snapshot_missing": 5, "ambiguous": 4}
    cache.assert_not_called()
    memory.assert_not_called()


def test_offline_selection_separates_diagnostic_labels_and_keeps_id_quality(dataset):
    samples = observations(dataset)
    report = inputs.operating_points(dataset.rows, samples, dataset.protocol)
    assert report["selected_threshold"] == 0.21 and report["eligibility_coverage"] == 1
    selected = report["selected_operating_point"]
    assert selected["id_false_rejection"] == {"count": 0, "denominator": 15, "rate": 0}
    assert selected["ood_false_acceptance"] == {"count": 0, "denominator": 16, "rate": 0}
    assert selected["snapshot_missing"] == {"accepted": 5, "denominator": 5}
    assert selected["ambiguous"] == {"accepted": 4, "denominator": 4}
    assert selected["id_quality_before"] == selected["id_quality_after"]


def test_no_valid_operating_point_keeps_disabled(dataset):
    report = inputs.operating_points(dataset.rows, observations(dataset, id_score=0.2, ood_score=0.8), dataset.protocol)
    assert report["decision"] == "keep_disabled" and report["selected_threshold"] is None


def test_dependency_errors_reduce_coverage_without_counting_as_ood(dataset):
    samples = observations(dataset)
    samples[-1] = {"query_id": samples[-1]["query_id"], "status": "error", "reason": "translation_timeout"}
    report = inputs.operating_points(dataset.rows, samples, dataset.protocol)
    assert report["decision"] == "keep_disabled" and report["query_errors"] == 1
    assert report["eligibility_coverage"] == 39 / 40 and not report["operating_points"]


@pytest.mark.parametrize("change", [
    lambda s: s[0]["query_processing"].update(input_language="en"),
    lambda s: s[0]["query_processing"].update(cache_hit=True),
    lambda s: s[0]["query_processing"].update(translator_revision="other"),
    lambda s: s[0]["versions"].update(config_version="other"),
    lambda s: s[0].update(ranking=[{"asset_id": "x", "score": float("nan")}]),
    lambda s: s[0].update(ranking=[{"asset_id": "x", "score": True}]),
])
def test_stale_identity_invalid_score_or_pipeline_cannot_select(dataset, change):
    samples = observations(dataset)
    change(samples)
    with pytest.raises(ValueError):
        inputs.operating_points(dataset.rows, samples, dataset.protocol)


def test_preexisting_empty_remains_distinct_in_operating_points(dataset):
    samples = observations(dataset)
    diagnostic = next(i for i, row in enumerate(dataset.rows) if row["label"] == "ambiguous")
    samples[diagnostic]["ranking"] = []
    report = inputs.operating_points(dataset.rows, samples, dataset.protocol)
    assert report["decision"] == "keep_disabled" and report["signal_coverage"] == 39 / 40
    point = next(p for p in report["operating_points"] if p["threshold"] == 0.21)
    assert point["empty_before_threshold"] == 1 and point["ambiguous"]["accepted"] == 3


def test_duplicate_json_keys_and_nonfinite_numbers_are_rejected():
    for raw in (b'{"threshold":0.1,"threshold":0.2}', b'{"score":NaN}'):
        with pytest.raises(ValueError):
            strict_json(raw)



def test_v2_amends_counts_before_run_and_preserves_frozen_plan():
    protocol, _ = inputs.read_protocol()
    prior_path = inputs.REPO / "docs/configs/issue244-ood-validation-v1.json"
    prior = strict_json(prior_path.read_bytes())
    assert protocol["schema"] == "issue244-ood-validation-v2"
    assert protocol["supersedes_protocol_sha256"] == inputs.file_hash(prior_path)
    assert prior["required_counts"] == {"id": 16, "ood": 16, "snapshot_missing": 4, "ambiguous": 4}
    assert protocol["required_counts"] == {"id": 15, "ood": 16, "snapshot_missing": 5, "ambiguous": 4}
    for key in ("identity", "signal_version", "seed_sha256", "existing_seed_counts",
                "selection", "budget", "threshold_grid", "published_k3_test_group_ids_excluded"):
        assert protocol[key] == prior[key]
    assert all(protocol[k] is None for k in ("queries_path", "queries_sha256", "receipt_path", "receipt_sha256"))


def test_historical_v1_cannot_be_used_by_v2_runner():
    prior_path = inputs.REPO / "docs/configs/issue244-ood-validation-v1.json"
    with pytest.raises(ValueError, match="protocol_changed_requires_new_version"):
        inputs.read_protocol(prior_path, inputs.file_hash(prior_path))


def test_old_label_counts_cannot_enter_validation_or_metric_denominators(dataset):
    row = next(r for r in dataset.rows if r["label"] == "snapshot_missing")
    row.update(label="id", relevant_asset_ids=[dataset.candidates[0]], qrels_scope="known_positives")
    with pytest.raises(ValueError, match="label_counts_mismatch"):
        validate(dataset)
    with pytest.raises(ValueError, match="observation_label_counts_mismatch"):
        inputs.operating_points(dataset.rows, observations(dataset), dataset.protocol)


def test_one_policy_false_rejection_uses_fifteen_id_queries(dataset):
    samples = observations(dataset)
    i = next(i for i, row in enumerate(dataset.rows) if row["label"] == "id")
    samples[i]["ranking"][0]["score"] = 0.1
    report = inputs.operating_points(dataset.rows, samples, dataset.protocol)
    point = next(p for p in report["operating_points"] if p["threshold"] == 0.21)
    assert point["id_false_rejection"] == {"count": 1, "denominator": 15, "rate": 1 / 15}
    assert point["ood_false_acceptance"]["denominator"] == 16
    assert not point["passes"]



@pytest.fixture
def additional_slot(tmp_path, monkeypatch):
    # Synthetic receipt/claim files only: never touch real claims or models.
    monkeypatch.setattr(runner, "REPO", tmp_path)
    protocol = {"budget": {"maximum_model_runs": 1, "retrieval_calls": 40}}
    pin = "a" * 64
    prior_path = tmp_path / f"data/processed/issue244/run-claims/{pin}.json"
    prior_path.parent.mkdir(parents=True)
    prior = {"protocol_sha256": pin, "output": "data/processed/issue244/validation-v2-01", "maximum_model_runs": 1}
    inputs.write_json(prior_path, prior)
    fixed = tmp_path / "fixed-source.py"
    fixed.write_text("unchanged = True\n", encoding="utf-8")
    evidence = tmp_path / "old-evidence.json"
    inputs.write_json(evidence, {"complete": False})
    authorization = {
        "protocol_sha256": pin, "per_run_budget": deepcopy(protocol["budget"]), "additional_model_runs": 1,
        "new_output": "data/processed/issue244/validation-v2-02",
        "prior_claim_path": prior_path.relative_to(tmp_path).as_posix(),
        "prior_claim_sha256": inputs.file_hash(prior_path), "prior_output": prior["output"],
        "prior_evidence_sha256": {"old-evidence.json": inputs.file_hash(evidence)},
        "unchanged_source_files_sha256": {"fixed-source.py": inputs.file_hash(fixed)},
        "new_claim_path": f"data/processed/issue244/run-claims/{pin}-additional-01.json",
        "authorization_reference": "fixture://synthetic-authorization"}
    auth_path = tmp_path / runner.ADDITIONAL_RUN_AUTHORIZATION
    auth_path.parent.mkdir(parents=True)
    inputs.write_json(auth_path, authorization)
    monkeypatch.setattr(runner, "ADDITIONAL_RUN_AUTHORIZATION_SHA256", inputs.file_hash(auth_path))
    args = SimpleNamespace(protocol_sha=pin, additional_run_01=True, output=tmp_path / authorization["new_output"])
    return SimpleNamespace(args=args, protocol=protocol, prior=prior_path, auth=auth_path,
                           evidence=evidence, fixed=fixed, authorization=authorization)


def test_additional_slot_is_separate_once_only_and_preserves_original(additional_slot):
    data = additional_slot
    original = data.prior.read_bytes()
    claim_path, claim, raw = runner.plan_run_claim(data.args, data.protocol)
    assert not claim_path.exists() and not data.args.output.exists()
    assert claim_path != data.prior and claim["additional_model_runs"] == 1
    assert raw == data.auth.read_bytes() and claim["prior_claim_sha256"] == inputs.file_hash(data.prior)
    inputs.write_json(claim_path, claim)
    with pytest.raises(ValueError, match="model_run_budget_already_claimed"):
        runner.plan_run_claim(data.args, data.protocol)
    assert data.prior.read_bytes() == original


def test_original_slot_stays_exhausted_without_explicit_flag(additional_slot):
    data = additional_slot
    data.args.additional_run_01 = False
    with pytest.raises(ValueError, match="model_run_budget_already_claimed"):
        runner.plan_run_claim(data.args, data.protocol)


@pytest.mark.parametrize("changed", ["auth", "prior", "evidence", "fixed"])
def test_changed_authorization_or_history_or_pipeline_blocks_additional_slot(additional_slot, changed):
    data = additional_slot
    target = getattr(data, changed)
    target.write_bytes(target.read_bytes() + b" ")
    with pytest.raises(ValueError):
        runner.plan_run_claim(data.args, data.protocol)


@pytest.mark.parametrize("changed", ["protocol", "budget", "output", "existing_output"])
def test_additional_slot_cannot_change_scope_budget_or_output(additional_slot, changed):
    data = additional_slot
    if changed == "protocol":
        data.args.protocol_sha = "b" * 64
    elif changed == "budget":
        data.protocol["budget"]["retrieval_calls"] = 41
    elif changed == "output":
        data.args.output = data.args.output.parent / "another-run"
    else:
        data.args.output.mkdir(parents=True)
    with pytest.raises(ValueError):
        runner.plan_run_claim(data.args, data.protocol)


def test_exhausted_slot_run_stops_before_preflight_or_worker(additional_slot, monkeypatch):
    data = additional_slot
    data.args.additional_run_01 = False
    data.args.acknowledge_model_run = True
    data.args.source_sha = "c" * 40
    data.args.protocol = "unused"
    data.args.index_root = data.args.output.parent / "reference"
    (data.args.index_root / "qdrant").mkdir(parents=True)
    monkeypatch.setattr(runner, "read_protocol", lambda *args: (data.protocol, data.args.protocol_sha))
    preflight = Mock(side_effect=AssertionError("must not touch model cache/resources"))
    launch = Mock(side_effect=AssertionError("must not launch worker"))
    monkeypatch.setattr(runner, "preflight", preflight)
    monkeypatch.setattr(runner.subprocess, "Popen", launch)
    with pytest.raises(ValueError, match="model_run_budget_already_claimed"):
        runner.run(data.args)
    preflight.assert_not_called()
    launch.assert_not_called()
    assert not data.args.output.exists()



def test_additional_slot_resource_block_does_not_consume_claim(additional_slot, monkeypatch):
    data = additional_slot
    data.args.acknowledge_model_run = True
    data.args.source_sha = "c" * 40
    data.args.protocol = "unused"
    data.args.index_root = data.args.output.parent / "reference"
    (data.args.index_root / "qdrant").mkdir(parents=True)
    monkeypatch.setattr(runner, "read_protocol", lambda *args: (data.protocol, data.args.protocol_sha))
    monkeypatch.setattr(runner, "preflight", lambda args: {"ready": False})
    launch = Mock(side_effect=AssertionError("must not launch worker"))
    monkeypatch.setattr(runner.subprocess, "Popen", launch)
    claim_path, _, _ = runner.plan_run_claim(data.args, data.protocol)
    with pytest.raises(ValueError, match="preflight_blocked_no_model_run"):
        runner.run(data.args)
    assert not claim_path.exists() and not data.args.output.exists()
    launch.assert_not_called()


def test_additional_run_orchestration_records_grant_and_cannot_retry(additional_slot, monkeypatch):
    data = additional_slot
    data.args.acknowledge_model_run = True
    data.args.source_sha = "c" * 40
    data.args.protocol = "unused"
    data.args.index_root = data.args.output.parent / "reference"
    (data.args.index_root / "qdrant").mkdir(parents=True)
    original_claim = data.prior.read_bytes()
    monkeypatch.setattr(runner, "read_protocol", lambda *args: (data.protocol, data.args.protocol_sha))
    monkeypatch.setattr(runner, "preflight", lambda args: {"ready": True})
    monkeypatch.setattr(runner, "SOURCE_FILES", ["fixed-source.py"])
    data.protocol.update(queries_sha256="d" * 64, receipt_sha256="e" * 64)
    data.args.protocol = data.args.index_root.parent / "fixture.locked.json"
    inputs.write_json(data.args.protocol, data.protocol)
    def launch_fixture(*args, **kwargs):
        # Fixture observations/receipts only; no child process or model started.
        inputs.write_json(data.args.output / "worker-pid.json", {"pid": 78})
        inputs.write_json(data.args.output / "worker-report.json", {
            "worker_memory": {"pid": 78, "peak_rss_bytes": 100},
            "selection": {"selected_threshold": None, "decision": "keep_disabled"}})
        (data.args.output / "samples.jsonl").write_text("", encoding="utf-8")
        return SimpleNamespace(pid=77)
    launch = Mock(side_effect=launch_fixture)
    monkeypatch.setattr(runner.subprocess, "Popen", launch)
    monkeypatch.setattr(runner, "supervise_worker", lambda *args: {
        "launcher_exit_code": 0, "worker_exit_code": 0, "worker_pid": 78,
        "worker_parent_chain_verified": True, "rss_measurements": 2,
        "observed_peak_worker_rss_bytes": 100, "supervisor_failure": None})
    runner.run(data.args)
    report = strict_json((data.args.output / "report.json").read_bytes())
    assert report["supervisor"]["complete"] is True
    assert report["run_authorization"]["authorization_reference"] == "fixture://synthetic-authorization"
    assert (data.args.output / "additional-run-authorization.json").read_bytes() == data.auth.read_bytes()
    assert (data.args.output / "run-claim.json").exists()
    assert data.prior.read_bytes() == original_claim
    with pytest.raises(ValueError, match="model_run_budget_already_claimed"):
        runner.run(data.args)
    assert launch.call_count == 1
