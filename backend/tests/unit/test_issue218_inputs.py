"""Fixtures cho inputs C5; không gọi Git/model/DB/Qdrant."""

import csv
from hashlib import sha256
import importlib.util
from io import StringIO
import json
from pathlib import Path
import subprocess

from PIL import Image
import pytest


ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location("issue218_inputs", ROOT / "scripts/prepare_issue218_inputs.py")
prep = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prep)


@pytest.fixture
def package(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Không được gọi subprocess/Git trong chuẩn bị C5.")

    monkeypatch.setattr(subprocess, "Popen", forbidden)
    root = tmp_path / "package"
    (root / "previews").mkdir(parents=True)
    assets, rows = [], []
    for n in range(2):
        aid = f"objaverse_{n:032x}"
        path = root / f"previews/{n}.png"
        with Image.new("RGB", (4 + n, 3), color=(40 * n, 30, 60)) as image:
            image.save(path)
        content = path.read_bytes()
        assets.append({"asset_id": aid, "source": "objaverse", "source_id": f"{n:032x}",
                       "source_url": f"https://example.org/{n}", "author": None, "license": "by",
                       "name": f"Chair {n}", "description": "", "tags": [], "category": None,
                       "thumbnail_path": f"https://example.org/{n}.png", "model_path": None,
                       "formats": ["glb"], "face_count": None, "checksum": None,
                       "ingestion_status": "PENDING", "model_version": None, "index_version": None})
        rows.append({"asset_id": aid, "preview_path": f"previews/{n}.png",
                     "sha256": sha256(content).hexdigest(), "bytes": len(content),
                     "width": 4 + n, "height": 3})
    (root / "assets.json").write_bytes(prep.json_bytes(assets, pretty=True))
    (root / "candidate-ids.txt").write_bytes(("\n".join(a["asset_id"] for a in assets) + "\n").encode())

    def save_map():
        stream = StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        (root / "package-preview-map.csv").write_bytes(stream.getvalue().encode())

    def repin():
        snapshot = {"snapshot": prep.SNAPSHOT, "record_count": 2, "unique_asset_ids": 2,
                    "unique_source_pairs": 2,
                    "assets_sha256": prep.digest((root / "assets.json").read_bytes()),
                    "candidate_ids_sha256": prep.digest((root / "candidate-ids.txt").read_bytes())}
        (root / "snapshot-manifest.json").write_bytes(prep.json_bytes(snapshot))
        monkeypatch.setattr(prep, "INPUT_PINS", {name: prep.digest((root / name).read_bytes())
                                                for name in prep.INPUT_PINS})

    save_map()
    monkeypatch.setattr(prep, "ASSET_COUNT", 2)
    repin()
    return root, rows, save_map, repin


def test_preparation_reuses_recipe_preserves_inputs_and_has_no_execution(package, tmp_path):
    root, _, _, _ = package
    before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    first, second = tmp_path / "first", tmp_path / "second"
    prep.prepare(root, first, "a" * 40)
    prep.prepare(root, second, "a" * 40)
    assert {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()} == before
    assert {p.relative_to(first): p.read_bytes() for p in first.rglob("*") if p.is_file()} == {
        p.relative_to(second): p.read_bytes() for p in second.rglob("*") if p.is_file()}
    config = json.loads((first / "config-draft.json").read_bytes())
    assert config["run_authorization"] is None
    assert not any(config["executed"].values())
    assert config["profiles"]["clip"]["dimension"] == 512
    assert config["profiles"]["e5"]["dimension"] == 384
    assert config["profiles"]["e5"]["index_version"] != config["profiles"]["clip"]["index_version"]
    recipe = prep.load_module("test_issue218_recipe", "scripts/build_metadata_corpus.py")
    source = json.loads((first / "source.json").read_bytes())
    corpus = [json.loads(line) for line in (first / "corpus.jsonl").read_bytes().splitlines()]
    assert corpus == [{"asset_id": row["asset_id"], "passage": recipe.make_passage(row)} for row in source]
    ready = json.loads((first / "ready.json").read_bytes())
    assert [row["metadata"] for row in ready] == source
    for row in ready:
        assert prep.digest((first / row["image_path"]).read_bytes()) == row["checksum"]
    mapping = json.loads((first / "point-id-map.json").read_bytes())
    assert len({row["point_id"] for row in mapping}) == 2
    for line in (first / "CHECKSUMS.sha256").read_text().splitlines():
        checksum, name = line.split("  ", 1)
        assert checksum == prep.digest((first / name).read_bytes())


def test_rejects_existing_output_without_modification(package, tmp_path):
    root, _, _, _ = package
    out = tmp_path / "existing"
    out.mkdir()
    (out / "sentinel").write_bytes(b"unchanged")
    with pytest.raises(FileExistsError):
        prep.prepare(root, out, "a" * 40)
    assert list(out.iterdir()) == [out / "sentinel"]
    assert (out / "sentinel").read_bytes() == b"unchanged"


@pytest.mark.parametrize("name", ["assets.json", "candidate-ids.txt", "package-preview-map.csv", "snapshot-manifest.json"])
def test_rejects_input_hash_mismatch_before_output(package, tmp_path, name):
    root, _, _, _ = package
    with (root / name).open("ab") as stream:
        stream.write(b" ")
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="hash mismatch"):
        prep.prepare(root, out, "a" * 40)
    assert not out.exists()


@pytest.mark.parametrize("case", ["duplicate_id", "candidate_order", "missing_preview", "duplicate_map",
                                  "traversal", "absolute", "broken_image", "wrong_dimensions", "empty_passage"])
def test_rejects_malformed_inputs_even_with_fixture_pins(package, tmp_path, case):
    root, rows, save_map, repin = package
    if case in {"duplicate_id", "empty_passage"}:
        records = json.loads((root / "assets.json").read_bytes())
        if case == "duplicate_id":
            records[1]["asset_id"] = records[0]["asset_id"]
        else:
            records[0].update(name="", description="", tags=[], category=None)
        (root / "assets.json").write_bytes(prep.json_bytes(records))
    elif case == "candidate_order":
        ids = (root / "candidate-ids.txt").read_text().splitlines()
        (root / "candidate-ids.txt").write_bytes(("\n".join(reversed(ids)) + "\n").encode())
    elif case == "missing_preview":
        (root / rows[0]["preview_path"]).unlink()
    elif case == "duplicate_map":
        rows[1] = dict(rows[0])
    elif case == "traversal":
        rows[0]["preview_path"] = "previews/../../outside.png"
    elif case == "absolute":
        rows[0]["preview_path"] = "C:/outside.png"
    elif case == "broken_image":
        content = b"not an image"
        (root / rows[0]["preview_path"]).write_bytes(content)
        rows[0].update(sha256=prep.digest(content), bytes=len(content))
    else:
        rows[0]["width"] = 999
    save_map()
    repin()
    out = tmp_path / "out"
    with pytest.raises((ValueError, OSError)):
        prep.prepare(root, out, "a" * 40)
    assert not out.exists()


def test_rejects_invalid_source_sha_and_output_in_package(package):
    root, _, _, _ = package
    with pytest.raises(ValueError, match="source-sha"):
        prep.make_artifacts(root, "not-a-sha")
    with pytest.raises(ValueError, match="gói nguồn"):
        prep.prepare(root, root / "out", "a" * 40)


def test_cli_rejects_output_outside_c5(package, tmp_path):
    root, _, _, _ = package
    with pytest.raises(SystemExit):
        prep.main(["--package-root", str(root), "--output", str(tmp_path / "out"),
                   "--source-sha", "a" * 40])
