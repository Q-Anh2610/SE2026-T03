"""Issue #224 CLI tests with temporary fixture inputs."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

from backend.app.ingestion.source_adapter import SRS_18_FIELDS


REPO = Path(__file__).resolve().parents[4]
SCRIPT = REPO / "scripts/audit_snapshot_1000.py"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def cli_inputs(tmp_path):
    records = []
    for number in range(1000):
        row = dict.fromkeys(SRS_18_FIELDS)
        row.update({
            "asset_id": f"asset_{number:04d}",
            "source": "fixture",
            "source_id": f"source_{number:04d}",
            "source_url": "https://example.org/model",
            "license": "by",
            "name": "Chair",
            "description": "",
            "tags": [],
            "formats": ["glb"],
            "face_count": 0,
            "ingestion_status": "PENDING",
        })
        records.append(row)

    assets = tmp_path / "assets.json"
    ids = tmp_path / "candidate-ids.txt"

    def write():
        assets.write_bytes(
            (json.dumps(records, ensure_ascii=False, indent=2) + "\n")
            .encode("utf-8")
        )
        ids.write_bytes(
            ("".join(row["asset_id"] + "\n" for row in records)).encode("utf-8")
        )

    write()
    return records, assets, ids, write


def run_cli(assets, ids, output, assets_hash=None):
    return subprocess.run(
        [
            sys.executable, str(SCRIPT),
            "--assets", str(assets),
            "--candidate-ids", str(ids),
            "--assets-sha256", assets_hash or digest(assets.read_bytes()),
            "--ids-sha256", digest(ids.read_bytes()),
            "--output", str(output),
        ],
        cwd=REPO,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def test_valid_reference_stays_blocked_without_database_and_indexes(
    cli_inputs, tmp_path
):
    _, assets, ids, _ = cli_inputs
    before = (assets.read_bytes(), ids.read_bytes())
    output = tmp_path / "preflight"

    result = run_cli(assets, ids, output)
    report = json.loads((output / "preflight.json").read_bytes())

    assert result.returncode == 2
    assert report["status"] == "blocked"
    assert report["reference"]["status"] == "passed"
    assert report["reference"]["receipt"]["record_count"] == 1000
    assert all(
        source["status"] == "not_run"
        for source in report["sources"].values()
    )
    assert report["integrated_audit_performed"] is False
    assert report["evaluation_gate_open"] is False
    assert report["exit_code"] == 2
    assert before == (assets.read_bytes(), ids.read_bytes())


def test_wrong_hash_writes_blocked_report(cli_inputs, tmp_path):
    _, assets, ids, _ = cli_inputs
    output = tmp_path / "wrong-hash"

    result = run_cli(assets, ids, output, assets_hash="0" * 64)
    report = json.loads((output / "preflight.json").read_bytes())

    assert result.returncode == 2
    assert report["status"] == "blocked"
    assert "reference:input_contract_failed" in report["blocked_reasons"]


def test_invalid_metadata_returns_failure(cli_inputs, tmp_path):
    records, assets, ids, write = cli_inputs
    records[0]["license"] = None
    write()
    output = tmp_path / "invalid-metadata"

    result = run_cli(assets, ids, output)
    report = json.loads((output / "preflight.json").read_bytes())

    assert result.returncode == 1
    assert report["status"] == "failed"
    assert report["reference"]["metadata_validation"][
        "adapter_invalid_count"
    ] == 1


def test_missing_input_writes_blocked_report(cli_inputs, tmp_path):
    _, assets, ids, _ = cli_inputs
    output = tmp_path / "missing-input"
    assets.unlink()

    result = run_cli(assets, ids, output, assets_hash="0" * 64)
    report = json.loads((output / "preflight.json").read_bytes())

    assert result.returncode == 2
    assert report["status"] == "blocked"
    assert "reference:input_unavailable" in report["blocked_reasons"]


def test_existing_output_is_not_overwritten(cli_inputs, tmp_path):
    _, assets, ids, _ = cli_inputs
    output = tmp_path / "existing"
    output.mkdir()
    marker = output / "preflight.json"
    marker.write_bytes(b"original evidence\n")

    result = run_cli(assets, ids, output)

    assert result.returncode == 2
    assert marker.read_bytes() == b"original evidence\n"
    assert sorted(path.name for path in output.iterdir()) == ["preflight.json"]