"""Fixture report orchestration for Issue #224; no external I/O."""

import copy
import importlib.util
from pathlib import Path

import pytest

from backend.app.ingestion.source_adapter import SRS_18_FIELDS


REPO = Path(__file__).resolve().parents[4]
SPEC = importlib.util.spec_from_file_location(
    "issue224_report",
    REPO / "scripts/audit_snapshot_1000.py",
)
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)

FIELDS = ("source", "source_id", "name", "category", "tags")
FIELD_CONFIG = {source: FIELDS for source in ("postgresql", "clip", "e5")}
POLICIES = {"postgresql": "report", "clip": "fail", "e5": "fail"}


@pytest.fixture
def inputs():
    record = dict.fromkeys(SRS_18_FIELDS)
    record.update({
        "asset_id": "asset_001",
        "source": "fixture",
        "source_id": "source_001",
        "source_url": "https://example.org/model",
        "author": "Fixture author",
        "license": "by",
        "name": "Chair",
        "description": "",
        "tags": [],
        "formats": ["glb"],
        "face_count": 0,
        "ingestion_status": "PENDING",
    })
    reference = [record]
    database = {
        "records": copy.deepcopy(reference),
        "receipt": {
            "status": "database_read_completed",
            "transaction_read_only": True,
            "transaction_isolation": "repeatable read",
        },
    }
    checks = {
        name: {"status": "passed", "evidence_kind": "fixture"}
        for name in (
            "snapshot", "index_manifest", "point_id_mapping",
            "vector_config", "payload_versions",
        )
    }
    indexes = {
        name: {
            "records": copy.deepcopy(reference),
            "receipt": {"status": "index_read_completed"},
            "checks": copy.deepcopy(checks),
        }
        for name in ("clip", "e5")
    }
    indexes["e5"]["checks"]["corpus_provenance"] = {
        "status": "passed",
        "evidence_kind": "fixture",
    }
    return reference, database, indexes


def compose(reference, database, indexes):
    return audit.build_offline_report(
        reference,
        database=database,
        indexes=indexes,
        fields_by_source=FIELD_CONFIG,
        outside_policy_by_source=POLICIES,
    )


def test_all_fixture_checks_pass_without_opening_evaluation_gate(inputs):
    reference, database, indexes = inputs
    before = copy.deepcopy(inputs)

    result = compose(reference, database, indexes)

    assert result["status"] == "fixture_passed"
    assert result["mode"] == "offline_fixture"
    assert result["integrated_audit_performed"] is False
    assert result["evaluation_gate_open"] is False
    assert result["blocked_reasons"] == []
    assert result["failed_reasons"] == []
    assert inputs == before

    # Report edits must not mutate original evidence.
    result["sources"]["clip"]["receipt"]["changed"] = True
    assert "changed" not in indexes["clip"]["receipt"]


@pytest.mark.parametrize("missing", ["postgresql", "clip", "e5"])
def test_missing_source_blocks_report(inputs, missing):
    reference, database, indexes = inputs
    if missing == "postgresql":
        database = None
    else:
        del indexes[missing]

    result = compose(reference, database, indexes)

    assert result["status"] == "blocked"
    assert f"{missing}:missing_input" in result["blocked_reasons"]
    assert result["evaluation_gate_open"] is False


def test_no_database_or_indexes_cannot_pass(inputs):
    reference, _, _ = inputs

    result = compose(reference, None, {})

    assert result["status"] == "blocked"
    assert len(result["blocked_reasons"]) == 3


def test_missing_e5_corpus_evidence_blocks_report(inputs):
    reference, database, indexes = inputs
    del indexes["e5"]["checks"]["corpus_provenance"]

    result = compose(reference, database, indexes)

    assert result["status"] == "blocked"
    assert "e5:corpus_provenance:not_verified" in result["blocked_reasons"]


def test_completed_read_with_metadata_mismatch_fails(inputs):
    reference, database, indexes = inputs
    database["records"][0]["name"] = "Different"

    result = compose(reference, database, indexes)

    assert result["status"] == "failed"
    assert "postgresql:metadata_failed" in result["failed_reasons"]
    assert result["sources"]["postgresql"]["comparison"][
        "metadata_mismatches"
    ][0]["field"] == "name"


def test_failed_compatibility_check_fails(inputs):
    reference, database, indexes = inputs
    indexes["clip"]["checks"]["payload_versions"]["status"] = "failed"

    result = compose(reference, database, indexes)

    assert result["status"] == "failed"
    assert "clip:payload_versions:failed" in result["failed_reasons"]


def test_unverified_readonly_fails(inputs):
    reference, database, indexes = inputs
    database["receipt"]["transaction_read_only"] = False

    result = compose(reference, database, indexes)

    assert result["status"] == "failed"
    assert "postgresql:readonly_not_verified" in result["failed_reasons"]


def test_missing_source_does_not_hide_known_failures(inputs):
    reference, database, indexes = inputs
    database["records"][0]["name"] = "Different"
    del indexes["e5"]

    result = compose(reference, database, indexes)

    assert result["status"] == "blocked"
    assert "e5:missing_input" in result["blocked_reasons"]
    assert "postgresql:metadata_failed" in result["failed_reasons"]


def test_invalid_reference_cannot_pass(inputs):
    reference, database, indexes = inputs
    reference[0]["license"] = None

    result = compose(reference, database, indexes)

    assert result["status"] == "failed"
    assert "reference_metadata_invalid" in result["failed_reasons"]


def test_dedicated_index_cannot_use_report_only_policy(inputs):
    reference, database, indexes = inputs
    policies = {**POLICIES, "clip": "report"}

    with pytest.raises(audit.ReferenceError):
        audit.build_offline_report(
            reference,
            database=database,
            indexes=indexes,
            fields_by_source=FIELD_CONFIG,
            outside_policy_by_source=policies,
        )