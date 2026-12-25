"""Offline input/receipt guards for the retrieval validation runner, no models."""

import csv
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from scripts import validate_issue240 as runner


def write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "REPO", tmp_path)
    queries = [{"query_id": f"q-{lang}", "split": "validation", "query_type": "text",
                "language": lang, "query_group_id": "group", "query_text": text}
               for lang, text in [("en", "chair"), ("vi", "ghế")]]
    rows = [{"query_id": f"q-{lang}", "asset_id": aid, "relevance": grade}
            for lang in ("en", "vi") for aid, grade in [("a", "1"), ("b", "0")]]
    query_sha = write_csv(tmp_path / "queries.csv", list(queries[0]), queries)
    qrel_sha = write_csv(tmp_path / "qrels.csv", list(rows[0]), rows)
    protocol = {"queries_path": "queries.csv", "receipt_path": "receipt.json", "queries_sha256": query_sha,
                "qrels_sha256": qrel_sha, "source_qrels_sha256": "source-qrels",
                "source_queries_sha256": "source-queries", "candidate_ids_sha256": "source-candidates",
                "snapshot": "fixture", "validation_queries_per_language": 1,
                "validation_group_ids": ["group"], "languages": ["en", "vi"]}
    receipt = {"source_sha256": {"qrels.csv": "source-qrels", "queries.csv": "source-queries",
                                "candidate-ids.txt": "source-candidates"},
               "output_sha256": {"queries.csv": query_sha, "qrels.csv": qrel_sha},
               "split": "validation", "snapshot": "fixture"}
    (tmp_path / "receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
    protocol["receipt_sha256"] = runner.mt.file_sha256(tmp_path / "receipt.json")
    return tmp_path, protocol, receipt, queries


def test_complete_validation_inputs_and_lineage(inputs):
    root, protocol, _, _ = inputs
    queries, labels = runner.read_quality_inputs(protocol, root / "qrels.csv", {"a", "b"})
    assert [r["query_id"] for r in queries] == ["q-en", "q-vi"]
    assert labels["q-vi"] == {"a": 1, "b": 0}


def test_qrels_file_tampering_fails_before_parsing(inputs):
    root, protocol, _, _ = inputs
    with (root / "qrels.csv").open("a") as stream:
        stream.write("bad\n")
    with pytest.raises(ValueError, match="qrels_hash_mismatch"):
        runner.read_quality_inputs(protocol, root / "qrels.csv", {"a", "b"})


def test_receipt_provenance_cannot_point_at_another_source(inputs):
    root, protocol, receipt, _ = inputs
    receipt["source_sha256"]["qrels.csv"] = "different"
    (root / "receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
    protocol["receipt_sha256"] = runner.mt.file_sha256(root / "receipt.json")
    with pytest.raises(ValueError, match="receipt_provenance_mismatch"):
        runner.read_quality_inputs(protocol, root / "qrels.csv", {"a", "b"})


def test_missing_candidate_labels_fail_instead_of_counting_unlabelled_as_negative(inputs):
    root, protocol, _, _ = inputs
    with pytest.raises(ValueError, match="incomplete_validation_qrels"):
        runner.read_quality_inputs(protocol, root / "qrels.csv", {"a", "b", "unlabelled"})


def test_export_with_test_queries_is_rejected_even_with_updated_file_hash(inputs):
    root, protocol, receipt, queries = inputs
    queries[0]["split"] = "test"
    query_sha = write_csv(root / "queries.csv", list(queries[0]), queries)
    protocol["queries_sha256"] = receipt["output_sha256"]["queries.csv"] = query_sha
    (root / "receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
    protocol["receipt_sha256"] = runner.mt.file_sha256(root / "receipt.json")
    with pytest.raises(ValueError, match="only_validation_text_queries_allowed"):
        runner.read_quality_inputs(protocol, root / "qrels.csv", {"a", "b"})


def test_stability_checks_full_ranking_and_score_tolerance():
    first = [{"asset_id": "a", "score": 0.9}, {"asset_id": "b", "score": 0.8}]
    assert runner.stable(first, [{"asset_id": "a", "score": 0.9000001}, first[1]])
    assert not runner.stable(first, list(reversed(first)))
    assert not runner.stable(first, first[:1])


@pytest.fixture
def coordinator_case(inputs, monkeypatch):
    root, protocol, receipt, _ = inputs
    index = root / "clip"
    (index / "inputs").mkdir(parents=True)
    (index / "inputs/candidate-ids.txt").write_bytes(b"a\nb\n")
    ids_pin = runner.mt.file_sha256(index / "inputs/candidate-ids.txt")
    manifest = {"schema_version": "issue218-index-manifest-v1", "snapshot": "fixture",
                "profile": "clip", "asset_ids": ["a", "b"], "asset_count": 2, "point_count": 2}
    (index / "index-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    protocol.update({"candidate_count": 2, "candidate_ids_sha256": ids_pin,
                     "index_manifest_sha256": runner.mt.file_sha256(index / "index-manifest.json"),
                     "budget": {"minimum_available_ram_bytes": 2 * 1024 ** 3, "minimum_free_disk_bytes": 0,
                                "maximum_wall_seconds": 600, "maximum_worker_peak_rss_bytes": 3 * 1024 ** 3}})
    receipt["source_sha256"]["candidate-ids.txt"] = ids_pin
    (root / "receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
    protocol["receipt_sha256"] = runner.mt.file_sha256(root / "receipt.json")
    monkeypatch.setattr(runner, "read_protocol", lambda expected=None: (protocol, "pin"))
    monkeypatch.setattr(runner, "version", lambda package: runner.mt.DEPENDENCIES[package])
    monkeypatch.setattr(runner.mt, "cached_snapshot", lambda: root)
    monkeypatch.setattr(runner.mt, "verify_snapshot", lambda path: path)
    monkeypatch.setattr(runner, "available_memory", lambda: {"total_ram_bytes": 8 * 1024 ** 3,
                                                          "available_ram_bytes": 2 * 1024 ** 3})
    args = SimpleNamespace(index_root=index, qrels=root / "qrels.csv", protocol_sha="pin",
                           acknowledge_model_run=True, source_sha=None,
                           output=root / "data/processed/issue240/fixture-run")
    return root, protocol, args


def test_coordinator_preflight_does_not_import_native_retrieval_or_models(coordinator_case, monkeypatch):
    import builtins
    _, _, args = coordinator_case
    actual_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        assert not name.startswith(("numpy", "torch", "transformers", "qdrant_client", "app.search")), name
        return actual_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    checks = runner.preflight(args)
    assert checks["ready"] and checks["validation_queries"] == 2
    assert checks["memory_gate_stage"] == "coordinator_before_worker_start"
    assert checks["native_index_audit"] == "worker_before_model_load"


@pytest.mark.parametrize("available,ready", [(2 * 1024 ** 3 - 1, False),
                                           (2 * 1024 ** 3, True), (3 * 1024 ** 3, True)])
def test_coordinator_preserves_exact_2_gib_admission_gate(coordinator_case, monkeypatch, available, ready):
    _, _, args = coordinator_case
    monkeypatch.setattr(runner, "available_memory", lambda: {"available_ram_bytes": available})
    checks = runner.preflight(args)
    assert checks["ready"] is ready
    assert ("available_ram_below_budget" in checks["blockers"]) is (not ready)


def test_coordinator_rejects_modified_candidate_ids_before_worker(coordinator_case):
    _, protocol, args = coordinator_case
    (args.index_root / "inputs/candidate-ids.txt").write_bytes(b"different\n")
    with pytest.raises(ValueError, match="candidate_ids_hash_mismatch"):
        runner.check_index_metadata(args.index_root, protocol)


def test_worker_receipt_does_not_request_a_second_2_gib_free(coordinator_case, monkeypatch):
    root, protocol, _ = coordinator_case
    checks = {"ready": True, "protocol_sha256": "pin", "available_ram_bytes": 2 * 1024 ** 3,
              "memory_gate_stage": "coordinator_before_worker_start"}
    runner.write_json(root / "preflight.json", checks)
    memory = Mock(side_effect=AssertionError("Do not count resident worker RAM as a new reservation"))
    monkeypatch.setattr(runner, "available_memory", memory)
    assert runner.worker_preflight_receipt(root, protocol, "pin") == checks
    memory.assert_not_called()
    with pytest.raises(ValueError, match="invalid_worker_admission_receipt"):
        runner.worker_preflight_receipt(root, protocol, "different-pin")


def test_blocked_run_reports_details_without_starting_worker(coordinator_case, monkeypatch, capsys):
    _, _, args = coordinator_case
    checks = {"ready": False, "blockers": ["available_ram_below_budget"], "available_ram_bytes": 123}
    monkeypatch.setattr(runner, "preflight", lambda _: checks)
    start = Mock()
    monkeypatch.setattr(runner.subprocess, "Popen", start)
    with pytest.raises(ValueError, match="preflight_blocked"):
        runner.run(args)
    assert json.loads(capsys.readouterr().err)["preflight"] == checks
    start.assert_not_called()
    assert not args.output.exists()


def test_parent_writes_admission_before_worker_and_checks_ram_once(coordinator_case, monkeypatch):
    _, _, args = coordinator_case
    checks = runner.preflight(args)
    check_call = Mock(return_value=checks)
    monkeypatch.setattr(runner, "preflight", check_call)

    def start_worker(command, **kwargs):
        assert json.loads((args.output / "preflight.json").read_bytes()) == checks
        assert "--_worker" in command and "--protocol-sha" in command
        return SimpleNamespace(poll=lambda: 0, wait=lambda: 0, returncode=0)

    monkeypatch.setattr(runner.subprocess, "Popen", start_worker)
    runner.run(args)
    check_call.assert_called_once_with(args)


def test_protocol_v2_changes_only_orchestration_before_any_model_result():
    repo = Path(__file__).resolve().parents[3]
    first = json.loads((repo / "docs/configs/issue240-validation-v1.json").read_bytes())
    second = json.loads((repo / "docs/configs/issue240-validation-v2.json").read_bytes())
    assert second["amendment"]["timing"] == "before_any_model_run_or_quality_result"
    assert first["budget"] == second["budget"]
    for key in first:
        if key not in {"schema", "source_base_sha"}:
            assert first[key] == second[key], key
