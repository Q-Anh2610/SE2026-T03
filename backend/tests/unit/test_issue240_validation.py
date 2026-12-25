"""Offline input/receipt guards for the retrieval validation runner, no models."""

import csv
from hashlib import sha256
import json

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
