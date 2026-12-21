"""Offline metadata validation tests for Issue #224."""

import copy
import importlib.util
from pathlib import Path

import pytest

from backend.app.ingestion.source_adapter import SRS_18_FIELDS


REPO = Path(__file__).resolve().parents[4]
SPEC = importlib.util.spec_from_file_location(
    "issue224_validation",
    REPO / "scripts/audit_snapshot_1000.py",
)
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


@pytest.fixture
def records():
    record = dict.fromkeys(SRS_18_FIELDS)
    record.update({
        "asset_id": "asset_001",
        "source": "fixture",
        "source_id": "source_001",
        "source_url": "https://example.org/models/source_001",
        "author": "Fixture author",
        "license": "by",
        "name": "Chair",
        "description": "",
        "tags": [],
        "category": None,
        "thumbnail_path": "https://example.org/preview.png",
        "formats": ["glb"],
        "face_count": 0,
        "ingestion_status": "PENDING",
    })
    return [record]


def test_valid_18_fields_preserve_input(records):
    before = copy.deepcopy(records)

    result = audit.validate_reference_metadata(records)

    assert result["status"] == "passed"
    assert result["adapter_valid_count"] == 1
    assert result["adapter_invalid_count"] == 0
    assert result["normalization_changes"] == []
    assert records == before


@pytest.mark.parametrize(
    "field,value",
    [
        ("license", None),
        ("source_url", "not-a-url"),
        ("author", 123),
        ("tags", [1]),
        ("formats", "glb"),
        ("face_count", True),
        ("face_count", -1),
        ("checksum", "fake"),
    ],
)
def test_invalid_metadata_is_reported_without_mutation(records, field, value):
    records[0][field] = value
    before = copy.deepcopy(records)

    result = audit.validate_reference_metadata(records)

    assert result["status"] == "failed"
    assert result["adapter_invalid_count"] == 1
    assert result["invalid_records"]
    assert records == before


@pytest.mark.parametrize(
    "field,value",
    [
        ("name", " Chair "),
        ("tags", ["wood", "wood"]),
        ("formats", [" glb "]),
        ("ingestion_status", ""),
    ],
)
def test_silent_normalization_is_not_accepted(records, field, value):
    records[0][field] = value
    before = copy.deepcopy(records)

    result = audit.validate_reference_metadata(records)

    assert result["status"] == "failed"
    assert result["adapter_invalid_count"] == 0
    assert any(
        item["field"] == field
        for item in result["normalization_changes"]
    )
    assert records == before


def test_missing_optional_key_is_not_silently_filled(records):
    del records[0]["category"]

    result = audit.validate_reference_metadata(records)

    assert result["status"] == "failed"
    assert result["field_errors"][0]["missing_fields"] == ["category"]


def test_extra_field_is_not_silently_dropped(records):
    records[0]["unexpected"] = "value"

    result = audit.validate_reference_metadata(records)

    assert result["status"] == "failed"
    assert result["field_errors"][0]["extra_fields"] == ["unexpected"]


def test_non_object_record_is_reported():
    result = audit.validate_reference_metadata([None])

    assert result["status"] == "failed"
    assert result["adapter_invalid_count"] == 1