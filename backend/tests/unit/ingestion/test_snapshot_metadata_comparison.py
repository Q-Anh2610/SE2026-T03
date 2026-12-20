"""Offline metadata comparison fixtures for Issue #224."""

import copy
import importlib.util
from pathlib import Path

import pytest


REPO = Path(__file__).resolve().parents[4]
SPEC = importlib.util.spec_from_file_location(
    "issue224_comparison",
    REPO / "scripts/audit_snapshot_1000.py",
)
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)

FIELDS = (
    "source", "source_id", "name", "description",
    "tags", "category", "face_count",
)


@pytest.fixture
def records():
    return [
        {
            "asset_id": f"asset_{number}",
            "source": "fixture",
            "source_id": f"source_{number}",
            "name": "Chair",
            "description": "",
            "tags": ["wood", "chair"],
            "category": None,
            "face_count": 1,
        }
        for number in range(3)
    ]


def compare(expected, actual, policy="fail"):
    return audit.compare_metadata(
        expected, actual, fields=FIELDS, outside_policy=policy
    )


def test_exact_match_order_independent_and_inputs_unchanged(records):
    actual = copy.deepcopy(list(reversed(records)))
    before = copy.deepcopy((records, actual))

    report = compare(records, actual)

    assert report["status"] == "passed"
    assert report["matched_candidate_ids"] == 3
    assert report["metadata_compared_candidate_count"] == 3
    assert report["metadata_mismatches"] == []
    assert (records, actual) == before


@pytest.mark.parametrize(
    "field,value",
    [
        ("name", " Chair "),
        ("category", ""),
        ("description", None),
        ("description", []),
        ("tags", ["chair", "wood"]),
        ("tags", []),
        ("face_count", True),
        ("face_count", 1.0),
    ],
)
def test_values_types_and_list_order_are_not_normalized(records, field, value):
    actual = copy.deepcopy(records)
    actual[0][field] = value

    report = compare(records, actual)

    assert report["status"] == "failed"
    assert len(report["metadata_mismatches"]) == 1
    assert report["metadata_mismatches"][0]["field"] == field


def test_missing_field_is_distinct_from_null(records):
    actual = copy.deepcopy(records)
    del actual[0]["category"]

    mismatch = compare(records, actual)["metadata_mismatches"][0]

    assert mismatch["expected_present"] is True
    assert mismatch["actual_present"] is False
    assert mismatch["expected"] is None


def test_missing_candidate_fails(records):
    report = compare(records, records[:-1])
    assert report["status"] == "failed"
    assert report["missing_ids"] == ["asset_2"]
    assert report["out_of_scope_ids"] == []


@pytest.mark.parametrize(
    "policy,expected_status",
    [("report", "passed"), ("fail", "failed")],
)
def test_outside_policy_is_explicit(records, policy, expected_status):
    outside = {
        "asset_id": "outside",
        "source": "other",
        "source_id": "outside_source",
    }
    report = compare(records, copy.deepcopy(records) + [outside], policy)
    assert report["status"] == expected_status
    assert report["missing_ids"] == []
    assert report["out_of_scope_ids"] == ["outside"]


def test_duplicate_actual_id_fails_without_selecting_a_winner(records):
    actual = copy.deepcopy(records)
    duplicate = copy.deepcopy(records[0])
    duplicate["name"] = "Different"
    actual.append(duplicate)

    report = compare(records, actual)

    assert report["status"] == "failed"
    assert report["duplicate_ids"] == ["asset_0"]
    assert report["metadata_comparison_skipped_duplicate_ids"] == ["asset_0"]
    assert report["metadata_compared_candidate_count"] == 2


def test_duplicate_actual_source_pair_fails(records):
    actual = copy.deepcopy(records)
    actual[1]["source_id"] = actual[0]["source_id"]

    report = compare(records, actual)

    assert report["status"] == "failed"
    assert report["duplicate_source_pairs"] == [{
        "source": "fixture",
        "source_id": "source_0",
        "asset_ids": ["asset_0", "asset_1"],
    }]


@pytest.mark.parametrize("bad_record", [None, [], {}, {"asset_id": " bad "}])
def test_invalid_actual_record_is_reported(records, bad_record):
    report = compare(records, copy.deepcopy(records) + [bad_record])
    assert report["status"] == "failed"
    assert len(report["invalid_records"]) == 1


def test_invalid_actual_source_pair_is_reported(records):
    actual = copy.deepcopy(records)
    actual[0]["source_id"] = None

    report = compare(records, actual)

    assert report["status"] == "failed"
    assert report["invalid_source_pair_ids"] == ["asset_0"]


@pytest.mark.parametrize("damage", ["duplicate_id", "duplicate_source"])
def test_invalid_reference_is_rejected(records, damage):
    expected = copy.deepcopy(records)
    field = "asset_id" if damage == "duplicate_id" else "source_id"
    expected[1][field] = expected[0][field]

    with pytest.raises(audit.ReferenceError):
        compare(expected, records)


def test_unknown_policy_is_rejected(records):
    with pytest.raises(audit.ReferenceError):
        compare(records, records, "ignore")


@pytest.mark.parametrize("fields", [[], ["name", "name"], ["asset_id"]])
def test_invalid_field_selection_is_rejected(records, fields):
    with pytest.raises(audit.ReferenceError):
        audit.compare_metadata(records, records, fields=fields)