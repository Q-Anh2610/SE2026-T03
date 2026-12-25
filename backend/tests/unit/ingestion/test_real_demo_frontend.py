"""Offline fixtures for #251 frontend build and preview presentation mapping."""
import copy
import csv
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[4]
spec = importlib.util.spec_from_file_location("issue251_frontend", REPO / "scripts/run_real_demo_frontend.py")
frontend = importlib.util.module_from_spec(spec)
spec.loader.exec_module(frontend)


def test_thumbnail_mapping_preserves_metadata_versions_and_input():
    body = {"mock": False, "versions": {"index_version": "fixture-index"}, "results": [{
        "asset": {"asset_id": "fixture", "source_url": "https://example.org/source",
                  "thumbnail_url": "https://example.org/preview", "license": "by"}
    }]}
    before = copy.deepcopy(body)
    result = frontend.localize_thumbnails(body, {"fixture": Path("unused")}, "http://127.0.0.1:18853")
    assert result["results"][0]["asset"]["thumbnail_url"] == "http://127.0.0.1:18853/__demo/previews/fixture"
    assert result["results"][0]["asset"]["source_url"] == body["results"][0]["asset"]["source_url"]
    assert result["results"][0]["asset"]["license"] == "by"
    assert result["versions"] == body["versions"]
    assert body == before


def test_unknown_asset_does_not_fall_back_to_external_preview():
    with pytest.raises(frontend.FrontendError):
        frontend.localize_thumbnails({"asset_id": "outside", "thumbnail_url": "https://example.org/x"}, {}, "http://127.0.0.1:18853")


@pytest.mark.parametrize("path", ["/../secret", "/%2e%2e/secret", "/a/../../secret", "/a%5cb"])
def test_static_path_escape_is_rejected(tmp_path, path):
    with pytest.raises(frontend.FrontendError):
        frontend.static_member(tmp_path, path)


def test_static_spa_and_missing_asset(tmp_path):
    index = tmp_path / "index.html"
    index.write_text("fixture")
    assert frontend.static_member(tmp_path, "/") == index
    assert frontend.static_member(tmp_path, "/search?q=test") == index
    assert frontend.static_member(tmp_path, "/missing.js") is None


@pytest.fixture
def mapping(tmp_path):
    package = tmp_path / "package"
    (package / "previews").mkdir(parents=True)
    image = package / "previews/fixture.jpg"
    image.write_bytes(b"synthetic-byte-fixture")
    (package / "assets.json").write_text(json.dumps([{"asset_id": "fixture"}]))
    row = {"asset_id": "fixture", "preview_path": "previews/fixture.jpg",
           "sha256": sha256(image.read_bytes()).hexdigest()}
    def write(rows):
        with (package / "package-preview-map.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(row))
            writer.writeheader()
            writer.writerows(rows)
    write([row])
    return tmp_path, image, row, write


def test_checked_preview_mapping(mapping):
    output, image, _, _ = mapping
    assert frontend.load_preview_map(output, expected_count=1) == {"fixture": image}


@pytest.mark.parametrize("damage", ["hash", "escape", "duplicate", "missing"])
def test_invalid_preview_mapping_is_rejected(mapping, damage):
    output, image, row, write = mapping
    if damage == "hash":
        image.write_bytes(b"modified")
    elif damage == "escape":
        row["preview_path"] = "../outside"
        write([row])
    elif damage == "duplicate":
        write([row, row])
    else:
        write([])
    with pytest.raises(frontend.FrontendError):
        frontend.load_preview_map(output, expected_count=1)


@pytest.fixture
def build_case(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    output = root / "data/processed/fixture-run"
    (output / "runtime").mkdir(parents=True)
    (output / "runtime/runtime.json").write_text(json.dumps({"run_id": "fixture", "status": "runtime_prepared"}))
    (output / "inputs-receipt.json").write_text("{}")
    for name in ("typescript/bin/tsc", "vite/bin/vite.js"):
        path = root / "frontend/node_modules" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture")
    monkeypatch.setattr(frontend, "ROOT", root)
    monkeypatch.setattr(frontend.shutil, "which", lambda name: "fixture-node")
    config = {"snapshot": "home-interior-1000-v1", "ports": {"backend": 18852, "frontend": 18853}}
    return config, output, lambda _: (output, {"run_id": "fixture"})


def test_frontend_build_uses_real_api_env_and_owned_output(build_case):
    config, output, loader = build_case
    commands = []
    def runner(command, **kwargs):
        commands.append(command)
        assert kwargs["shell"] is False
        assert kwargs["env"]["VITE_SEARCH_MODE"] == "api"
        assert kwargs["env"]["VITE_API_BASE_URL"] == ""
        if "--outDir" in command:
            dist = Path(command[command.index("--outDir") + 1])
            dist.mkdir()
            (dist / "index.html").write_text("<html>fixture</html>")
        return SimpleNamespace(returncode=0, stdout="", stderr="")
    result = frontend.build_frontend(config, runner=runner, output_loader=loader)
    assert len(commands) == 2
    assert result["status"] == "frontend_built"
    assert result["frontend_verified"] is False
    assert result["demo_ready"] is False
    assert "index.html" in result["dist_file_hashes"]


def test_frontend_typecheck_failure_does_not_run_build(build_case):
    config, output, loader = build_case
    calls = []
    def runner(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=1, stdout="", stderr="fixture compile failure")
    result = frontend.build_frontend(config, runner=runner, output_loader=loader)
    assert len(calls) == 1
    assert result["status"] == "frontend_build_failed"
    assert not (output / "frontend/dist").exists()


def test_frontend_build_does_not_overwrite_existing_stage(build_case):
    config, output, loader = build_case
    stage = output / "frontend"
    stage.mkdir()
    (stage / "keep.txt").write_text("keep")
    with pytest.raises(frontend.FrontendError):
        frontend.build_frontend(config, output_loader=loader)
    assert (stage / "keep.txt").read_text() == "keep"
