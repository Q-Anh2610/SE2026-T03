"""Offline reference-loader tests for Issue #224."""

import copy
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


REPO = Path(__file__).resolve().parents[4]
SPEC = importlib.util.spec_from_file_location(
    "issue224_reference",
    REPO / "scripts/audit_snapshot_1000.py",
)
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def reference_files(tmp_path):
    records = [
        {
            "asset_id": f"asset_{number:03d}",
            "source": "fixture",
            "source_id": f"source_{number:03d}",
            "description": "",
            "category": None,
            "tags": [],
        }
        for number in range(3)
    ]
    assets = tmp_path / "assets.json"
    ids = tmp_path / "candidate-ids.txt"

    def write(rows=None, candidate_ids=None):
        selected = copy.deepcopy(records if rows is None else rows)
        identifiers = (
            [row["asset_id"] for row in selected]
            if candidate_ids is None else candidate_ids
        )
        assets.write_bytes(
            (json.dumps(selected, ensure_ascii=False, indent=2) + "\n")
            .encode("utf-8")
        )
        ids.write_bytes(("\n".join(identifiers) + "\n").encode("utf-8"))
        return {
            "assets_sha256": digest(assets.read_bytes()),
            "ids_sha256": digest(ids.read_bytes()),
            "expected_count": 3,
        }

    return records, assets, ids, write


def test_reference_matches_and_input_bytes_are_unchanged(reference_files):
    records, assets, ids, write = reference_files
    options = write()
    before = (assets.read_bytes(), ids.read_bytes())

    actual, receipt = audit.load_reference(assets, ids, **options)

    assert actual == records
    assert actual[0]["description"] == ""
    assert actual[0]["category"] is None
    assert actual[0]["tags"] == []
    assert receipt["record_count"] == 3
    assert receipt["unique_source_pairs"] == 3
    assert receipt["database"] == receipt["qdrant"] == "not_run"
    assert before == (assets.read_bytes(), ids.read_bytes())


@pytest.mark.parametrize("target", ["assets", "ids"])
def test_wrong_hash_is_rejected(reference_files, target):
    _, assets, ids, write = reference_files
    options = write()
    options["assets_sha256" if target == "assets" else "ids_sha256"] = "0" * 64

    with pytest.raises(audit.ReferenceError, match="SHA-256 mismatch"):
        audit.load_reference(assets, ids, **options)


@pytest.mark.parametrize(
    "damage",
    [
        "wrong_count",
        "duplicate_id",
        "duplicate_source_pair",
        "invalid_id",
        "not_object",
        "unsorted_records",
    ],
)
def test_invalid_reference_is_rejected(reference_files, damage):
    records, assets, ids, write = reference_files
    rows = copy.deepcopy(records)

    if damage == "wrong_count":
        rows.pop()
    elif damage == "duplicate_id":
        rows[1]["asset_id"] = rows[0]["asset_id"]
    elif damage == "duplicate_source_pair":
        rows[1]["source_id"] = rows[0]["source_id"]
    elif damage == "invalid_id":
        rows[0]["asset_id"] = " asset_000 "
    elif damage == "not_object":
        rows[0] = None
    else:
        rows.reverse()

    options = write(
        rows,
        candidate_ids=[row["asset_id"] for row in records],
    )
    with pytest.raises(audit.ReferenceError):
        audit.load_reference(assets, ids, **options)


@pytest.mark.parametrize("damage", ["missing", "duplicate", "different", "reordered"])
def test_candidate_ids_must_match_reference(reference_files, damage):
    records, assets, ids, write = reference_files
    candidate_ids = [row["asset_id"] for row in records]

    if damage == "missing":
        candidate_ids.pop()
    elif damage == "duplicate":
        candidate_ids[1] = candidate_ids[0]
    elif damage == "different":
        candidate_ids[1] = "asset_999"
    else:
        candidate_ids.reverse()

    options = write(candidate_ids=candidate_ids)
    with pytest.raises(audit.ReferenceError):
        audit.load_reference(assets, ids, **options)


@pytest.mark.parametrize("damage", ["invalid_json", "duplicate_json_key", "not_array"])
def test_malformed_json_is_rejected(reference_files, damage):
    _, assets, ids, write = reference_files
    options = write()
    content = {
        "invalid_json": b"{\n",
        "duplicate_json_key": b'[{"asset_id":"a","asset_id":"b"}]\n',
        "not_array": b"{}\n",
    }[damage]
    assets.write_bytes(content)
    options["assets_sha256"] = digest(content)

    with pytest.raises(audit.ReferenceError):
        audit.load_reference(assets, ids, **options)


@pytest.mark.parametrize("target", ["assets", "ids"])
@pytest.mark.parametrize("damage", ["bom", "crlf", "no_final_lf"])
def test_encoding_contract_is_enforced(reference_files, target, damage):
    _, assets, ids, write = reference_files
    options = write()
    path = assets if target == "assets" else ids
    content = path.read_bytes()

    if damage == "bom":
        content = b"\xef\xbb\xbf" + content
    elif damage == "crlf":
        content = content.replace(b"\n", b"\r\n")
    else:
        content = content.rstrip(b"\n")

    path.write_bytes(content)
    options["assets_sha256" if target == "assets" else "ids_sha256"] = digest(content)

    with pytest.raises(audit.ReferenceError):
        audit.load_reference(assets, ids, **options)


def test_default_contract_requires_1000_records(reference_files):
    _, assets, ids, write = reference_files
    options = write()
    options.pop("expected_count")

    with pytest.raises(audit.ReferenceError, match="record count"):
        audit.load_reference(assets, ids, **options)