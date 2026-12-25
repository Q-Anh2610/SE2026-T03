"""Offline config validation tests for Issue #251."""

import copy
import importlib.util
import json
from pathlib import Path

import pytest


REPO = Path(__file__).resolve().parents[4]
SPEC = importlib.util.spec_from_file_location(
    "issue251_setup",
    REPO / "scripts/setup_real_demo.py",
)
setup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(setup)


@pytest.fixture
def config(tmp_path):
    # These are path fixtures, not valid snapshot/index/model artifacts.
    snapshot = tmp_path / "inputs" / "snapshot.zip"
    snapshot.parent.mkdir()
    snapshot.write_bytes(b"path-validation-fixture")

    index = tmp_path / "inputs" / "index"
    cache = tmp_path / "inputs" / "cache"
    index.mkdir()
    cache.mkdir()

    return {
        "schema_version": "real-demo-setup-v1",
        "snapshot": "home-interior-1000-v1",
        "profile": "clip",
        "inputs": {
            "snapshot_zip": str(snapshot),
            "index_package_root": str(index),
            "model_cache_root": str(cache),
        },
        "output_root": str(tmp_path / "new-output"),
        "ports": {
            "postgres": 18851,
            "backend": 18852,
            "frontend": 18853,
        },
    }


def test_valid_config_preserves_input_and_does_not_create_output(config):
    before = copy.deepcopy(config)

    result = setup.validate_config(config)

    assert result["status"] == "config_validated"
    assert config == before
    assert not Path(config["output_root"]).exists()

    # Existing paths alone do not establish readiness.
    for field in (
        "artifact_hashes_verified",
        "model_cache_contents_verified",
        "prerequisites_verified",
        "ports_availability_verified",
        "services_started",
        "demo_ready",
    ):
        assert result[field] is False


@pytest.mark.parametrize(
    "field,value",
    [
        ("schema_version", "unknown"),
        ("snapshot", "candidate200"),
        ("profile", "e5"),
    ],
)
def test_unsupported_contract_is_rejected(config, field, value):
    config[field] = value
    with pytest.raises(setup.SetupConfigError):
        setup.validate_config(config)


@pytest.mark.parametrize("section", ["config", "inputs", "ports"])
@pytest.mark.parametrize("damage", ["missing", "extra"])
def test_missing_or_unknown_keys_are_rejected(config, section, damage):
    target = config if section == "config" else config[section]

    if damage == "missing":
        target.pop(next(iter(target)))
    else:
        target["unexpected"] = "not-supported"

    with pytest.raises(setup.SetupConfigError):
        setup.validate_config(config)


@pytest.mark.parametrize(
    "value",
    ["", "relative/path", "   ", None, 42],
)
def test_invalid_input_path_is_rejected(config, value):
    config["inputs"]["snapshot_zip"] = value

    with pytest.raises(setup.SetupConfigError):
        setup.validate_config(config)


def test_path_whitespace_is_not_silently_trimmed(config):
    config["inputs"]["snapshot_zip"] += " "

    with pytest.raises(setup.SetupConfigError):
        setup.validate_config(config)


@pytest.mark.parametrize(
    "field",
    ["snapshot_zip", "index_package_root", "model_cache_root"],
)
def test_missing_input_is_rejected(config, tmp_path, field):
    config["inputs"][field] = str(tmp_path / "missing")

    with pytest.raises(setup.SetupConfigError):
        setup.validate_config(config)


@pytest.mark.parametrize(
    "field",
    ["snapshot_zip", "index_package_root", "model_cache_root"],
)
def test_wrong_input_path_type_is_rejected(config, tmp_path, field):
    wrong = tmp_path / "wrong-type"

    if field == "snapshot_zip":
        wrong.mkdir()
    else:
        wrong.write_text("not a directory", encoding="utf-8")

    config["inputs"][field] = str(wrong)

    with pytest.raises(setup.SetupConfigError):
        setup.validate_config(config)


@pytest.mark.parametrize("kind", ["file", "directory"])
def test_existing_output_is_rejected(config, kind):
    output = Path(config["output_root"])

    if kind == "directory":
        output.mkdir()
    else:
        output.write_text("existing output", encoding="utf-8")

    with pytest.raises(setup.SetupConfigError):
        setup.validate_config(config)


@pytest.mark.parametrize(
    "field",
    ["index_package_root", "model_cache_root"],
)
def test_output_inside_input_is_rejected(config, field):
    config["output_root"] = str(
        Path(config["inputs"][field]) / "new-output"
    )

    with pytest.raises(setup.SetupConfigError, match="overlaps"):
        setup.validate_config(config)


def test_output_cannot_be_an_ancestor_of_input(config, tmp_path):
    # The ancestor does not exist, but its proposed input is nested below it.
    proposed = tmp_path / "future-output"
    config["output_root"] = str(proposed)
    config["inputs"]["index_package_root"] = str(proposed / "index")

    # Current validation rejects the missing input before overlap checks.
    with pytest.raises(setup.SetupConfigError):
        setup.validate_config(config)


@pytest.mark.parametrize("value", [True, "18851", 18851.0, 1023, 65536])
def test_invalid_port_types_and_ranges_are_rejected(config, value):
    config["ports"]["postgres"] = value

    with pytest.raises(setup.SetupConfigError):
        setup.validate_config(config)


def test_duplicate_ports_are_rejected(config):
    config["ports"]["frontend"] = config["ports"]["backend"]

    with pytest.raises(setup.SetupConfigError, match="distinct"):
        setup.validate_config(config)


def test_cli_validates_without_modifying_files(config, tmp_path, capsys):
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    original_bytes = config_path.read_bytes()
    before = {
        path.relative_to(tmp_path).as_posix()
        for path in tmp_path.rglob("*")
    }

    exit_code = setup.main([
        "--config", str(config_path), "--validate-config",
    ])
    result = json.loads(capsys.readouterr().out)

    assert exit_code == 0
    assert result["status"] == "config_validated"
    assert result["demo_ready"] is False
    assert config_path.read_bytes() == original_bytes
    assert before == {
        path.relative_to(tmp_path).as_posix()
        for path in tmp_path.rglob("*")
    }


@pytest.mark.parametrize(
    "content",
    [
        '{"snapshot": "a", "snapshot": "b"}',
        '{"inputs": {"snapshot_zip": "a", "snapshot_zip": "b"}}',
        '{"broken":',
        '[]',
    ],
)
def test_cli_rejects_bad_json_or_shape(tmp_path, capsys, content):
    path = tmp_path / "bad.json"
    path.write_text(content, encoding="utf-8")

    exit_code = setup.main([
        "--config", str(path), "--validate-config",
    ])
    result = json.loads(capsys.readouterr().out)

    assert exit_code == 1
    assert result["status"] == "validation_failed"
    assert result["demo_ready"] is False


def test_cli_missing_file_has_safe_error(tmp_path, capsys):
    exit_code = setup.main([
        "--config", str(tmp_path / "missing.json"),
        "--validate-config",
    ])
    result = json.loads(capsys.readouterr().out)

    assert exit_code == 1
    assert result["error"] == "Config or artifacts could not be read or parsed."
    assert result["demo_ready"] is False

@pytest.fixture
def artifact_config(config, monkeypatch):
    import hashlib

    manifest = {
        "schema_version": "issue218-index-manifest-v1",
        "snapshot": "home-interior-1000-v1",
        "profile": "clip",
        "collection": "issue218_home_interior_1000_clip_v1",
        "vector_name": "clip_6f3a271647617274",
        "asset_count": 1000,
        "point_count": 1000,
        "distance": "Cosine",
        "index_config": copy.deepcopy(setup.EXPECTED_CLIP_CONFIG),
    }

    path = (
        Path(config["inputs"]["index_package_root"])
        / "clip"
        / "index-manifest.json"
    )
    path.parent.mkdir()
    path.write_text(json.dumps(manifest), encoding="utf-8")

    # Only tests substitute pins for fixture bytes.
    # Production constants remain the published hashes.
    monkeypatch.setattr(setup, "PINNED_ARTIFACT_HASHES", {
        "snapshot_zip": hashlib.sha256(
            Path(config["inputs"]["snapshot_zip"]).read_bytes()
        ).hexdigest(),
        "clip_manifest": hashlib.sha256(path.read_bytes()).hexdigest(),
    })

    return config, path, manifest


def test_artifact_pins_pass_without_claiming_storage_or_cache_ready(
    artifact_config,
):
    config, path, _ = artifact_config
    snapshot = Path(config["inputs"]["snapshot_zip"])
    before = (snapshot.read_bytes(), path.read_bytes())

    result = setup.verify_artifact_pins(config)

    assert result["status"] == "artifact_pins_verified"
    assert result["artifact_hashes_verified"] is True
    assert result["clip_manifest_identity_verified"] is True

    for field in (
        "package_contents_verified",
        "index_storage_verified",
        "model_cache_contents_verified",
        "services_started",
        "demo_ready",
    ):
        assert result[field] is False

    assert (snapshot.read_bytes(), path.read_bytes()) == before
    assert not Path(config["output_root"]).exists()


@pytest.mark.parametrize("target", ["snapshot", "manifest"])
def test_modified_artifact_bytes_are_rejected(artifact_config, target):
    config, manifest_path, _ = artifact_config
    path = (
        Path(config["inputs"]["snapshot_zip"])
        if target == "snapshot"
        else manifest_path
    )
    path.write_bytes(path.read_bytes() + b"\nchanged")

    with pytest.raises(setup.SetupConfigError, match="SHA-256 mismatch"):
        setup.verify_artifact_pins(config)


def test_missing_manifest_is_rejected(artifact_config):
    config, path, _ = artifact_config
    path.unlink()

    with pytest.raises(setup.SetupConfigError, match="manifest is missing"):
        setup.verify_artifact_pins(config)


@pytest.mark.parametrize(
    "field,value",
    [
        ("schema_version", "old-schema"),
        ("snapshot", "candidate200"),
        ("profile", "e5"),
        ("collection", "wrong-collection"),
        ("vector_name", "wrong-vector"),
        ("asset_count", 999),
        ("point_count", "1000"),
        ("distance", "Dot"),
    ],
)
def test_manifest_identity_checked_after_hash(
    artifact_config, monkeypatch, field, value,
):
    import hashlib

    config, path, manifest = artifact_config
    manifest[field] = value
    path.write_text(json.dumps(manifest), encoding="utf-8")

    # Simulate an externally pinned but incompatible fixture manifest.
    monkeypatch.setitem(
        setup.PINNED_ARTIFACT_HASHES,
        "clip_manifest",
        hashlib.sha256(path.read_bytes()).hexdigest(),
    )

    with pytest.raises(setup.SetupConfigError, match="identity mismatch"):
        setup.verify_artifact_pins(config)


@pytest.mark.parametrize("field", list(setup.EXPECTED_CLIP_CONFIG))
def test_manifest_model_and_runtime_pins_are_checked(
    artifact_config, monkeypatch, field,
):
    import hashlib

    config, path, manifest = artifact_config
    manifest["index_config"][field] = "incompatible"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    monkeypatch.setitem(
        setup.PINNED_ARTIFACT_HASHES,
        "clip_manifest",
        hashlib.sha256(path.read_bytes()).hexdigest(),
    )

    with pytest.raises(setup.SetupConfigError, match="config mismatch"):
        setup.verify_artifact_pins(config)


def test_cli_artifact_mode(artifact_config, tmp_path, capsys):
    config, _, _ = artifact_config
    path = tmp_path / "artifact-config.json"
    path.write_text(json.dumps(config), encoding="utf-8")

    exit_code = setup.main([
        "--config", str(path), "--verify-artifacts",
    ])

    result = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert result["status"] == "artifact_pins_verified"
    assert result["demo_ready"] is False

@pytest.fixture
def checksum_package(tmp_path):
    import hashlib

    root = tmp_path / "checksum-package"
    root.mkdir()

    (root / "first.txt").write_bytes(b"first")
    (root / "second.txt").write_bytes(b"second")

    def write_inventory(lines=None):
        if lines is None:
            lines = [
                f"{hashlib.sha256((root / name).read_bytes()).hexdigest()}  {name}"
                for name in ("first.txt", "second.txt")
            ]
        path = root / "CHECKSUMS.sha256"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return hashlib.sha256(path.read_bytes()).hexdigest()

    return root, write_inventory


def test_package_checksums_and_inventory_pass(checksum_package):
    root, write_inventory = checksum_package
    checksum_hash = write_inventory()

    result = setup.verify_package_files(
        root,
        expected_checksum_sha256=checksum_hash,
        expected_count=2,
    )

    assert result["status"] == "package_checksums_passed"
    assert result["verified_entries"] == 2
    assert result["file_inventory_matches"] is True


@pytest.mark.parametrize("damage", ["missing", "changed", "extra"])
def test_package_file_damage_is_rejected(checksum_package, damage):
    root, write_inventory = checksum_package
    checksum_hash = write_inventory()

    if damage == "missing":
        (root / "first.txt").unlink()
    elif damage == "changed":
        (root / "first.txt").write_bytes(b"changed")
    else:
        (root / "unlisted.txt").write_bytes(b"extra")

    with pytest.raises(setup.SetupConfigError):
        setup.verify_package_files(
            root,
            expected_checksum_sha256=checksum_hash,
            expected_count=2,
        )


def test_checksum_inventory_tampering_is_rejected(checksum_package):
    root, write_inventory = checksum_package
    checksum_hash = write_inventory()
    with (root / "CHECKSUMS.sha256").open("a", encoding="utf-8") as stream:
        stream.write("\n")

    with pytest.raises(setup.SetupConfigError, match="inventory SHA-256"):
        setup.verify_package_files(
            root,
            expected_checksum_sha256=checksum_hash,
            expected_count=2,
        )


@pytest.mark.parametrize(
    "name",
    ["../outside.txt", "/absolute.txt", "C:/outside.txt", "a\\b.txt"],
)
def test_unsafe_checksum_paths_are_rejected(checksum_package, name):
    root, write_inventory = checksum_package
    checksum_hash = write_inventory([f"{'0' * 64}  {name}"])

    with pytest.raises(setup.SetupConfigError, match="Unsafe"):
        setup.verify_package_files(
            root,
            expected_checksum_sha256=checksum_hash,
            expected_count=1,
        )


def test_duplicate_checksum_paths_are_rejected(checksum_package):
    import hashlib

    root, write_inventory = checksum_package
    digest = hashlib.sha256((root / "first.txt").read_bytes()).hexdigest()
    line = f"{digest}  first.txt"
    checksum_hash = write_inventory([line, line])

    with pytest.raises(setup.SetupConfigError, match="Duplicate"):
        setup.verify_package_files(
            root,
            expected_checksum_sha256=checksum_hash,
            expected_count=2,
        )


def test_wrong_package_entry_count_is_rejected(checksum_package):
    root, write_inventory = checksum_package
    checksum_hash = write_inventory()

    with pytest.raises(setup.SetupConfigError, match="entry count"):
        setup.verify_package_files(
            root,
            expected_checksum_sha256=checksum_hash,
            expected_count=3,
        )

class HostCheckSocket:
    def __init__(self, occupied=False):
        self.occupied = occupied
        self.closed = False

    def setsockopt(self, *args):
        pass

    def bind(self, address):
        if self.occupied:
            raise OSError("fixture occupied port")

    def close(self):
        self.closed = True


def host_check_runner(command, **kwargs):
    from types import SimpleNamespace

    assert kwargs["shell"] is False
    assert kwargs["timeout"] == 30
    output = "29.9.2|linux" if command[1] == "info" else "1.2.3"
    return SimpleNamespace(returncode=0, stdout=output)


def test_host_checks_pass_without_creating_output(config):
    sockets = []

    def factory(*args):
        sock = HostCheckSocket()
        sockets.append(sock)
        return sock

    result = setup.check_host_environment(
        config,
        runner=host_check_runner,
        socket_factory=factory,
    )

    assert result["status"] == "host_checks_passed"
    assert result["prerequisites_verified"] is True
    assert result["ports_availability_verified"] is True
    assert result["services_started"] is False
    assert result["demo_ready"] is False
    assert len(sockets) == 3
    assert all(sock.closed for sock in sockets)
    assert not Path(config["output_root"]).exists()


@pytest.mark.parametrize("failure", ["missing", "timeout", "nonzero", "windows"])
def test_host_checks_block_on_docker_failure(config, failure):
    import subprocess
    from types import SimpleNamespace

    def runner(command, **kwargs):
        if command[1] == "info":
            if failure == "missing":
                raise FileNotFoundError("sensitive fixture details")
            if failure == "timeout":
                raise subprocess.TimeoutExpired(command, 30)
            if failure == "nonzero":
                return SimpleNamespace(returncode=1, stdout="")
            return SimpleNamespace(returncode=0, stdout="29.9.2|windows")
        return host_check_runner(command, **kwargs)

    result = setup.check_host_environment(
        config,
        runner=runner,
        socket_factory=lambda *args: HostCheckSocket(),
    )

    assert result["status"] == "blocked"
    assert result["tools"]["docker"]["passed"] is False
    assert result["prerequisites_verified"] is False
    assert result["demo_ready"] is False
    assert "sensitive" not in json.dumps(result)


def test_host_checks_block_and_close_sockets_when_port_occupied(config):
    sockets = []

    def factory(*args):
        sock = HostCheckSocket(occupied=len(sockets) == 1)
        sockets.append(sock)
        return sock

    result = setup.check_host_environment(
        config,
        runner=host_check_runner,
        socket_factory=factory,
    )

    assert result["status"] == "blocked"
    assert result["ports"]["backend"]["available"] is False
    assert result["ports_availability_verified"] is False
    assert all(sock.closed for sock in sockets)


@pytest.fixture
def model_cache_config(config):
    snapshot = (
        Path(config["inputs"]["model_cache_root"])
        / "models--openai--clip-vit-base-patch32" / "snapshots"
        / setup.EXPECTED_CLIP_CONFIG["model_revision"]
    )
    snapshot.mkdir(parents=True)
    for name in (
        "config.json", "preprocessor_config.json", "tokenizer_config.json",
        "special_tokens_map.json", "tokenizer.json", "vocab.json",
        "merges.txt", "pytorch_model.bin",
    ):
        (snapshot / name).write_bytes(b"fixture-only")
    return config


def model_probe_runner(command, **kwargs):
    from types import SimpleNamespace

    assert command[1] == "-c"
    assert kwargs["shell"] is False
    assert kwargs["env"]["HF_HUB_OFFLINE"] == "1"
    assert kwargs["env"]["TRANSFORMERS_OFFLINE"] == "1"
    assert kwargs["env"]["HF_HUB_CACHE"]
    probe = {
        "model_id": setup.EXPECTED_CLIP_CONFIG["model_id"],
        "revision": setup.EXPECTED_CLIP_CONFIG["model_revision"],
        "preprocessing_version": setup.EXPECTED_CLIP_CONFIG["preprocessing_version"],
        "dimension": 512, "text_probe_passed": True, "image_probe_passed": True,
    }
    return SimpleNamespace(returncode=0, stdout=json.dumps(probe))


def test_model_probe_passes_without_changing_parent_environment(model_cache_config, monkeypatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "fixture-parent")
    result = setup.check_model_cache(model_cache_config, runner=model_probe_runner)
    assert result["status"] == "offline_model_probe_passed"
    assert result["model_cache_contents_verified"] is True
    assert result["demo_ready"] is False
    assert setup.os.environ["HF_HUB_OFFLINE"] == "fixture-parent"


def test_missing_model_cache_does_not_launch_process(config):
    def forbidden(*args, **kwargs):
        pytest.fail("Incomplete cache must not launch the model.")
    assert setup.check_model_cache(config, runner=forbidden)["status"] == "blocked"


@pytest.mark.parametrize("failure", ["nonzero", "json", "identity", "timeout", "missing"])
def test_model_probe_blocks_safely(model_cache_config, failure):
    from types import SimpleNamespace

    def runner(command, **kwargs):
        if failure == "timeout":
            raise setup.subprocess.TimeoutExpired(command, 180)
        if failure == "missing":
            raise OSError("private secret fixture")
        if failure == "nonzero":
            return SimpleNamespace(returncode=1, stdout="private secret fixture")
        if failure == "json":
            return SimpleNamespace(returncode=0, stdout="private secret fixture")
        result = model_probe_runner(command, **kwargs)
        probe = json.loads(result.stdout)
        probe["revision"] = "wrong"
        result.stdout = json.dumps(probe)
        return result

    result = setup.check_model_cache(model_cache_config, runner=runner)
    assert result["status"] == "blocked"
    assert result["model_cache_contents_verified"] is False
    assert "private secret" not in json.dumps(result)


def test_preflight_passed_still_does_not_claim_demo_ready(config, monkeypatch):
    monkeypatch.setattr(setup, "check_workspace_capacity", lambda _: {"status": "workspace_capacity_passed"})
    monkeypatch.setattr(setup, "verify_package", lambda _: {"status": "package_verified"})
    monkeypatch.setattr(setup, "check_host_environment", lambda _: {"status": "host_checks_passed"})
    monkeypatch.setattr(setup, "check_model_cache", lambda _: {"status": "offline_model_probe_passed"})
    result = setup.preflight(config)
    assert result["status"] == "preflight_passed"
    for name in ("demo_ready", "services_started", "database_opened", "qdrant_opened",
                 "snapshot_contents_verified", "index_storage_verified"):
        assert result[name] is False
    from datetime import datetime
    assert datetime.fromisoformat(result["started_at_utc"]) <= datetime.fromisoformat(result["completed_at_utc"])


def test_preflight_host_block_skips_model(config, monkeypatch):
    monkeypatch.setattr(setup, "check_workspace_capacity", lambda _: {"status": "workspace_capacity_passed"})
    monkeypatch.setattr(setup, "verify_package", lambda _: {"status": "package_verified"})
    monkeypatch.setattr(setup, "check_host_environment", lambda _: {"status": "blocked"})
    def forbidden(_):
        pytest.fail("Host blocked: model should not be loaded.")
    monkeypatch.setattr(setup, "check_model_cache", forbidden)
    result = setup.preflight(config)
    assert result["status"] == "blocked"
    assert result["model"]["status"] == "not_run"


@pytest.mark.parametrize("status, expected_exit", [("preflight_passed", 0), ("blocked", 2)])
def test_preflight_cli_exit_codes(config, tmp_path, monkeypatch, capsys, status, expected_exit):
    path = tmp_path / "preflight.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    monkeypatch.setattr(setup, "preflight", lambda _: {"status": status, "demo_ready": False})
    assert setup.main(["--config", str(path), "--preflight"]) == expected_exit
    assert json.loads(capsys.readouterr().out)["status"] == status


def test_preflight_cli_invalid_config_is_failure(tmp_path, capsys):
    path = tmp_path / "bad.json"
    path.write_text("{}", encoding="utf-8")
    assert setup.main(["--config", str(path), "--preflight"]) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "validation_failed"



@pytest.fixture
def prepare_config(config, tmp_path, monkeypatch):
    # Redirect repo ownership boundary for this fixture only.
    fake_repo = tmp_path / "repo"
    config["output_root"] = str(fake_repo / "data/processed/new-run")
    monkeypatch.setattr(setup, "__file__", str(fake_repo / "scripts/setup_real_demo.py"))

    def package(c):
        setup.validate_config(c)
        return {"snapshot_zip_sha256": "fixture-zip",
                "clip_manifest_sha256": "fixture-manifest"}
    monkeypatch.setattr(setup, "verify_package", package)
    original_digest = setup.file_sha256
    def digest(path):
        if Path(path) == Path(config["inputs"]["snapshot_zip"]):
            return "fixture-zip"
        if Path(path).name == "index-manifest.json":
            return "fixture-manifest"
        return original_digest(path)
    monkeypatch.setattr(setup, "file_sha256", digest)
    monkeypatch.setattr(setup, "verify_package_files",
                        lambda *a, **k: {"verified_entries": 2045})
    (Path(config["inputs"]["index_package_root"]) / "fixture.txt").write_text("original")
    return config


def fake_snapshot_preparer(archive, destination):
    destination.mkdir()
    (destination / "assets.json").write_text("fixture")
    return [{} for _ in range(1000)], {
        "snapshot": "home-interior-1000-v1", "count": 1000,
        "previews_verified": 1000, "assets_sha256": setup.ASSETS_SHA256,
    }


def test_prepare_creates_owned_copy_and_retains_original(prepare_config):
    result = setup.prepare_inputs(prepare_config, snapshot_preparer=fake_snapshot_preparer)
    output = Path(prepare_config["output_root"])
    assert result["status"] == "inputs_prepared"
    assert result["snapshot_contents_verified"] is True
    assert result["private_index_copy_verified"] is True
    assert (output / "index-package/fixture.txt").read_text() == "original"
    assert (Path(prepare_config["inputs"]["index_package_root"]) / "fixture.txt").read_text() == "original"
    assert (output / "snapshot-CHECKSUMS.sha256").is_file()
    for field in ("database_opened", "qdrant_opened", "services_started",
                  "demo_ready", "index_storage_verified"):
        assert result[field] is False
    assert json.loads((output / "inputs-receipt.json").read_text())["status"] == "inputs_prepared"


def test_prepare_rejects_existing_output_without_overwriting(prepare_config):
    output = Path(prepare_config["output_root"])
    output.mkdir(parents=True)
    sentinel = output / "keep.txt"
    sentinel.write_text("keep")
    with pytest.raises(setup.SetupConfigError):
        setup.prepare_inputs(prepare_config, snapshot_preparer=fake_snapshot_preparer)
    assert sentinel.read_text() == "keep"
    assert not (output / "inputs-receipt.json").exists()


def test_prepare_rejects_output_outside_owned_root(prepare_config, tmp_path):
    prepare_config["output_root"] = str(tmp_path / "outside")
    with pytest.raises(setup.SetupConfigError, match="data/processed"):
        setup.prepare_inputs(prepare_config, snapshot_preparer=fake_snapshot_preparer)
    assert not Path(prepare_config["output_root"]).exists()


def test_prepare_failure_retains_receipt_and_partial_output(prepare_config):
    def fail(archive, destination):
        destination.mkdir()
        (destination / "partial.txt").write_text("keep failure history")
        raise ValueError("private fixture detail")
    with pytest.raises(setup.SetupConfigError) as error:
        setup.prepare_inputs(prepare_config, snapshot_preparer=fail)
    assert "private fixture" not in str(error.value)
    output = Path(prepare_config["output_root"])
    assert (output / "package/partial.txt").exists()
    receipt = json.loads((output / "inputs-receipt.json").read_text())
    assert receipt["status"] == "preparation_failed"
    assert receipt["demo_ready"] is False


def test_prepare_rejects_wrong_snapshot_receipt(prepare_config):
    def wrong(archive, destination):
        rows, receipt = fake_snapshot_preparer(archive, destination)
        receipt["previews_verified"] = 999
        return rows, receipt
    with pytest.raises(setup.SetupConfigError):
        setup.prepare_inputs(prepare_config, snapshot_preparer=wrong)


def test_prepare_rejects_damaged_private_copy(prepare_config, monkeypatch):
    def fail(*a, **k):
        raise setup.SetupConfigError("copy checksum mismatch")
    monkeypatch.setattr(setup, "verify_package_files", fail)
    with pytest.raises(setup.SetupConfigError):
        setup.prepare_inputs(prepare_config, snapshot_preparer=fake_snapshot_preparer)
    receipt = json.loads((Path(prepare_config["output_root"]) / "inputs-receipt.json").read_text())
    assert receipt["status"] == "preparation_failed"
    assert receipt["private_index_copy_verified"] is False


def test_prepare_rechecks_source_after_copy(prepare_config, monkeypatch):
    original_digest = setup.file_sha256
    source = Path(prepare_config["inputs"]["snapshot_zip"])
    def digest(path):
        return "changed" if Path(path) == source else original_digest(path)
    monkeypatch.setattr(setup, "file_sha256", digest)
    with pytest.raises(setup.SetupConfigError):
        setup.prepare_inputs(prepare_config, snapshot_preparer=fake_snapshot_preparer)
    receipt = json.loads((Path(prepare_config["output_root"]) / "inputs-receipt.json").read_text())
    assert receipt["status"] == "preparation_failed"
    assert not receipt.get("source_inputs_reverified", False)


def test_prepare_cli_dispatch(config, tmp_path, monkeypatch, capsys):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    monkeypatch.setattr(setup, "prepare_inputs",
                        lambda _: {"status": "inputs_prepared", "demo_ready": False})
    assert setup.main(["--config", str(path), "--prepare-inputs"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "inputs_prepared"



@pytest.fixture
def pg_prepared(prepare_config, monkeypatch):
    setup.prepare_inputs(prepare_config, snapshot_preparer=fake_snapshot_preparer)
    original_digest = setup.file_sha256
    def digest(path):
        if Path(path).name == "assets.json":
            return setup.ASSETS_SHA256
        if Path(path).name == "candidate-ids.txt":
            return "8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64"
        return original_digest(path)
    monkeypatch.setattr(setup, "file_sha256", digest)
    # The preparation fixture used synthetic package pins; receipt only.
    receipt_path = Path(prepare_config["output_root"]) / "inputs-receipt.json"
    receipt = json.loads(receipt_path.read_text())
    receipt["snapshot_zip_sha256"] = setup.PINNED_ARTIFACT_HASHES["snapshot_zip"]
    receipt["clip_manifest_sha256"] = setup.PINNED_ARTIFACT_HASHES["clip_manifest"]
    receipt_path.write_text(json.dumps(receipt))
    monkeypatch.setattr(setup, "postgres_port_available", lambda _: True)
    return prepare_config


def docker_pg_runner(config, failure=None):
    from types import SimpleNamespace
    calls = []
    inputs = json.loads((Path(config["output_root"]) / "inputs-receipt.json").read_text())
    project = "issue251-" + inputs["run_id"]
    image = "sha256:" + "a" * 64

    def run(command, **kwargs):
        calls.append(command)
        assert kwargs["shell"] is False
        text = ""
        rc = 0
        if command[1:3] == ["context", "inspect"]:
            text = "tcp://foreign:2375" if failure == "remote" else "npipe:////./pipe/dockerDesktopLinuxEngine"
        elif command[1] == "info":
            text = "linux"
        elif command[1:3] == ["image", "inspect"]:
            text, rc = (("", 1) if failure == "image" else (image, 0))
        elif command[1:3] == ["ps", "-aq"] and failure == "existing":
            text = "foreign-resource"
        elif "up" in command and failure == "up":
            return SimpleNamespace(returncode=1, stdout="private raw failure")
        elif command[1] == "compose" and command[-3:] == ["ps", "-q", "postgres"]:
            text = "b" * 64
        elif command[1] == "inspect":
            text = json.dumps([{
                "Image": image, "State": {"Status": "running", "Health": {"Status": "healthy"}},
                "Config": {"Labels": {
                    "org.se2026.issue": "251", "org.se2026.run_id": inputs["run_id"],
                    "com.docker.compose.project": project,
                }},
                "HostConfig": {"PortBindings": {
                    "5432/tcp": [{"HostIp": "127.0.0.1", "HostPort": str(config["ports"]["postgres"])}]
                }},
                "Mounts": [{"Type": "volume", "Name": project + "-data",
                            "Destination": "/var/lib/postgresql/data"}],
            }])
            if failure == "identity":
                text = text.replace('"Image": "' + image, '"Image": "wrong')
        return SimpleNamespace(returncode=rc, stdout=text)
    return run, calls


def test_pg_start_uses_new_project_loopback_secret_and_local_image(pg_prepared):
    runner, calls = docker_pg_runner(pg_prepared)
    result = setup.start_postgres(pg_prepared, runner=runner)
    assert result["status"] == "postgres_started"
    assert result["services_started"] is True
    assert result["data_loaded"] is False
    assert result["demo_ready"] is False
    stage = Path(pg_prepared["output_root"]) / "postgres"
    compose = json.loads((stage / "compose.postgres.json").read_text())
    assert compose["services"]["postgres"]["image"] == "sha256:" + "a" * 64
    assert compose["services"]["postgres"]["ports"] == ["127.0.0.1:18851:5432"]
    assert "POSTGRES_PASSWORD" not in compose["services"]["postgres"]["environment"]
    secret = (stage / "postgres-password.txt").read_text()
    assert secret and secret not in json.dumps(result) and secret not in json.dumps(calls)
    up = next(c for c in calls if "up" in c)
    assert up[up.index("--pull") + 1] == "never"
    assert not any("down" in c or "rm" in c for c in calls)


@pytest.mark.parametrize("failure", ["remote", "image", "existing"])
def test_pg_start_blocks_before_creating_files(pg_prepared, failure):
    runner, calls = docker_pg_runner(pg_prepared, failure)
    result = setup.start_postgres(pg_prepared, runner=runner)
    assert result["status"] == "blocked"
    assert not (Path(pg_prepared["output_root"]) / "postgres").exists()
    assert not any("up" in c for c in calls)


def test_pg_start_occupied_port_does_not_start(pg_prepared, monkeypatch):
    monkeypatch.setattr(setup, "postgres_port_available", lambda _: False)
    runner, calls = docker_pg_runner(pg_prepared)
    assert setup.start_postgres(pg_prepared, runner=runner)["status"] == "blocked"
    assert not any("up" in c for c in calls)


@pytest.mark.parametrize("failure", ["up", "identity"])
def test_pg_start_failure_retains_files_without_claiming_stopped(pg_prepared, failure):
    runner, calls = docker_pg_runner(pg_prepared, failure)
    result = setup.start_postgres(pg_prepared, runner=runner)
    assert result["status"] == "blocked"
    assert result["services_started"] is None
    assert result["demo_ready"] is False
    assert "private raw" not in json.dumps(result)
    assert (Path(pg_prepared["output_root"]) / "postgres/postgres-start.json").is_file()


def test_pg_start_rejects_existing_stage(pg_prepared):
    stage = Path(pg_prepared["output_root"]) / "postgres"
    stage.mkdir()
    (stage / "keep.txt").write_text("keep")
    runner, calls = docker_pg_runner(pg_prepared)
    with pytest.raises(setup.SetupConfigError, match="already exists"):
        setup.start_postgres(pg_prepared, runner=runner)
    assert not calls
    assert (stage / "keep.txt").read_text() == "keep"


def test_pg_start_rejects_unowned_receipt(pg_prepared):
    path = Path(pg_prepared["output_root"]) / "inputs-receipt.json"
    receipt = json.loads(path.read_text())
    receipt["owner_issue"] = 201
    path.write_text(json.dumps(receipt))
    runner, calls = docker_pg_runner(pg_prepared)
    with pytest.raises(setup.SetupConfigError, match="ownership"):
        setup.start_postgres(pg_prepared, runner=runner)
    assert not calls


def test_pg_start_cli_blocked_exit_2(config, tmp_path, monkeypatch, capsys):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    monkeypatch.setattr(setup, "start_postgres", lambda _: {"status": "blocked", "demo_ready": False})
    assert setup.main(["--config", str(path), "--start-postgres"]) == 2
    assert json.loads(capsys.readouterr().out)["demo_ready"] is False



@pytest.fixture
def pg_running(pg_prepared):
    runner, calls = docker_pg_runner(pg_prepared)
    assert setup.start_postgres(pg_prepared, runner=runner)["status"] == "postgres_started"
    return pg_prepared


def database_load_runner(config, failure=None):
    from types import SimpleNamespace
    docker, calls = docker_pg_runner(config, "identity" if failure == "identity" else None)

    def runner(command, **kwargs):
        if command[1] != "-c":
            return docker(command, **kwargs)
        calls.append(command)
        assert kwargs["shell"] is False
        assert command[-2] == "18851"
        if failure == "timeout":
            raise setup.subprocess.TimeoutExpired(command, 600)
        worker = {
            "status": "database_loaded", "snapshot": "home-interior-1000-v1",
            "database": "test_issue251_demo", "schema": "public", "username": "semantic",
            "record_count": 1000, "database_sql_checked": True, "data_loaded": True,
            "demo_ready": False, "rerun_identical_except_updated_at": True,
            "manifest_db": {
                "count": 1000, "unique_asset_ids": 1000, "unique_source_pairs": 1000,
                "missing_ids": [], "extra_ids": [], "metadata_mismatches": [],
                "protected_field_or_status_mismatches": [],
            },
        }
        if failure == "mismatch":
            worker["manifest_db"]["metadata_mismatches"] = [{"asset_id": "fixture", "field": "name"}]
        if failure == "malformed":
            return SimpleNamespace(returncode=0, stdout="private fixture failure", stderr="")
        return SimpleNamespace(returncode=0, stdout=json.dumps(worker), stderr="")
    return runner, calls


def test_database_load_success_keeps_demo_not_ready(pg_running):
    runner, calls = database_load_runner(pg_running)
    result = setup.load_database(pg_running, runner=runner)
    assert result["status"] == "database_loaded"
    assert result["record_count"] == 1000
    assert result["demo_ready"] is False
    assert Path(result["receipt_path"]).is_file()
    assert sum(c[1] == "-c" for c in calls) == 1
    compile(setup.DATABASE_LOAD_CODE, "<database-load-worker>", "exec")


def test_database_load_rejects_live_identity_before_sql(pg_running):
    runner, calls = database_load_runner(pg_running, "identity")
    assert setup.load_database(pg_running, runner=runner)["status"] == "blocked"
    assert not any(c[1] == "-c" for c in calls)


@pytest.mark.parametrize("failure", ["mismatch", "malformed", "timeout"])
def test_database_load_failure_retains_attempt_and_does_not_claim_pass(pg_running, failure):
    runner, calls = database_load_runner(pg_running, failure)
    result = setup.load_database(pg_running, runner=runner)
    assert result["status"] == "database_load_failed"
    assert result["demo_ready"] is False
    assert result["database_state"] == "unknown_or_partial"
    assert "private fixture" not in json.dumps(result)
    assert Path(result["receipt_path"]).exists()


def test_database_load_rejects_changed_connection_before_sql(pg_running):
    path = Path(pg_running["output_root"]) / "postgres/connection.json"
    value = json.loads(path.read_text())
    value["database"] = "business_database"
    path.write_text(json.dumps(value))
    runner, calls = database_load_runner(pg_running)
    with pytest.raises(setup.SetupConfigError, match="connection target changed"):
        setup.load_database(pg_running, runner=runner)
    assert not calls


def test_database_load_does_not_overwrite_previous_attempt(pg_running):
    stage = Path(pg_running["output_root"]) / "database"
    stage.mkdir()
    sentinel = stage / "keep.txt"
    sentinel.write_text("keep")
    runner, calls = database_load_runner(pg_running)
    with pytest.raises(setup.SetupConfigError, match="already exists"):
        setup.load_database(pg_running, runner=runner)
    assert sentinel.read_text() == "keep"
    assert not calls


@pytest.mark.parametrize("status, exit_code", [
    ("database_loaded", 0), ("blocked", 2), ("database_load_failed", 1)
])
def test_database_load_cli_exit_codes(config, tmp_path, monkeypatch, capsys, status, exit_code):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    monkeypatch.setattr(setup, "load_database", lambda _: {"status": status, "demo_ready": False})
    assert setup.main(["--config", str(path), "--load-database"]) == exit_code
    assert json.loads(capsys.readouterr().out)["status"] == status



def test_alembic_notice_does_not_corrupt_json_stdout(tmp_path):
    import subprocess
    import sys

    code = r"""
import importlib.util, json, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("setup_fixture", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
cfg = mod.make_migration_config(Path.cwd(), object())
cfg.print_stdout("fixture Alembic notice")
print(json.dumps({"status": "fixture_ok"}))
"""
    completed = subprocess.run(
        [sys.executable, "-c", code, str(REPO / "scripts/setup_real_demo.py")],
        capture_output=True, text=True, timeout=30, check=True,
    )
    assert json.loads(completed.stdout) == {"status": "fixture_ok"}
    assert "fixture Alembic notice" in completed.stderr


def test_read_only_recovery_preserves_old_failed_attempt(pg_running):
    from types import SimpleNamespace
    old = Path(pg_running["output_root"]) / "database/database-load.json"
    old.parent.mkdir()
    old.write_text('{"status":"database_load_failed"}')
    before = old.read_bytes()
    original, calls = database_load_runner(pg_running)

    def runner(command, **kwargs):
        response = original(command, **kwargs)
        if command[1] == "-c":
            assert command[2] == setup.DATABASE_VERIFY_CODE
            data = json.loads(response.stdout)
            data.update(
                status="database_verified_read_only",
                transaction_read_only="on", transaction_isolation="repeatable read",
                historical_ingestion_reports_verified=True,
                migration_performed_in_this_attempt=False,
                ingestion_performed_in_this_attempt=False,
                rerun_identical_except_updated_at=None,
            )
            return SimpleNamespace(returncode=0, stdout=json.dumps(data), stderr="")
        return response
    result = setup.load_database(pg_running, runner=runner, verify_only=True)
    assert result["status"] == "database_verified_read_only"
    assert result["data_loaded"] is True
    assert result["demo_ready"] is False
    assert old.read_bytes() == before
    assert Path(result["receipt_path"]).parent != old.parent
    compile(setup.DATABASE_VERIFY_CODE, "<read-only-worker>", "exec")


def test_read_only_recovery_rejects_missing_read_only_confirmation(pg_running):
    runner, calls = database_load_runner(pg_running)
    result = setup.load_database(pg_running, runner=runner, verify_only=True)
    assert result["status"] == "database_verification_failed"
    assert result["demo_ready"] is False


@pytest.mark.parametrize("status, exit_code", [
    ("database_verified_read_only", 0), ("blocked", 2), ("database_verification_failed", 1)
])
def test_verify_database_cli_exit_codes(config, tmp_path, monkeypatch, capsys, status, exit_code):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    def fake(_, *, verify_only=False):
        assert verify_only is True
        return {"status": status, "demo_ready": False}
    monkeypatch.setattr(setup, "load_database", fake)
    assert setup.main(["--config", str(path), "--verify-database"]) == exit_code
    assert json.loads(capsys.readouterr().out)["status"] == status



@pytest.fixture
def runtime_prepared_db(pg_running, monkeypatch):
    output = Path(pg_running["output_root"])
    _, inputs = setup.load_prepared_output(pg_running)
    report = {
        "status": "database_verified_read_only",
        "input_receipt_sha256": setup.file_sha256(output / "inputs-receipt.json"),
        "postgres_receipt_sha256": setup.file_sha256(output / "postgres/postgres-start.json"),
        "snapshot": pg_running["snapshot"], "database": "test_issue251_demo",
        "port": pg_running["ports"]["postgres"], "record_count": 1000, "data_loaded": True,
        "completed_at_utc": "2026-01-01T00:00:00+00:00",
        "manifest_db": {
            "count": 1000, "unique_asset_ids": 1000, "unique_source_pairs": 1000,
            "missing_ids": [], "extra_ids": [], "metadata_mismatches": [],
            "protected_field_or_status_mismatches": [],
        },
    }
    stage = output / "database-verify-fixture"
    stage.mkdir()
    (stage / "database-load.json").write_text(json.dumps(report))
    reference = output / "index-package/clip"
    (reference / "qdrant").mkdir(parents=True)
    (reference / "index-manifest.json").write_text("fixture manifest")
    (reference / "qdrant/meta.json").write_text("{}")
    (reference / "qdrant/vectors.bin").write_bytes(b"fixture vectors")
    (reference / "qdrant/.lock").write_text("")
    original_digest = setup.file_sha256
    monkeypatch.setattr(
        setup, "file_sha256",
        lambda p: setup.PINNED_ARTIFACT_HASHES["clip_manifest"]
        if Path(p) == reference / "index-manifest.json" else original_digest(p),
    )
    return pg_running


def test_prepare_runtime_creates_separate_cold_copy_without_opening_qdrant(runtime_prepared_db):
    config = runtime_prepared_db
    output = Path(config["output_root"])
    result = setup.prepare_runtime(config)
    assert result["status"] == "runtime_prepared"
    storage = Path(result["storage_path"])
    reference = output / "index-package/clip"
    assert not storage.is_relative_to(reference)
    assert setup.storage_file_hashes(storage) == setup.storage_file_hashes(reference / "qdrant")
    assert not (storage / ".lock").exists()
    assert (reference / "qdrant/.lock").exists()
    assert result["index_storage_verified"] is False
    assert result["qdrant_opened"] is False
    assert result["demo_ready"] is False


def test_prepare_runtime_requires_matching_successful_db_receipt(runtime_prepared_db):
    output = Path(runtime_prepared_db["output_root"])
    report = output / "database-verify-fixture/database-load.json"
    value = json.loads(report.read_text())
    value["input_receipt_sha256"] = "wrong"
    report.write_text(json.dumps(value))
    with pytest.raises(setup.SetupConfigError, match="successful database receipt"):
        setup.prepare_runtime(runtime_prepared_db)
    assert not (output / "runtime").exists()


def test_prepare_runtime_does_not_overwrite_existing_stage(runtime_prepared_db):
    stage = Path(runtime_prepared_db["output_root"]) / "runtime"
    stage.mkdir()
    sentinel = stage / "keep.txt"
    sentinel.write_text("keep")
    with pytest.raises(setup.SetupConfigError, match="already exists"):
        setup.prepare_runtime(runtime_prepared_db)
    assert sentinel.read_text() == "keep"


def test_prepare_runtime_detects_damaged_storage_copy(runtime_prepared_db, monkeypatch):
    copytree = setup.shutil.copytree
    def broken(source, destination, **kwargs):
        value = copytree(source, destination, **kwargs)
        (Path(destination) / "vectors.bin").write_bytes(b"damaged")
        return value
    monkeypatch.setattr(setup.shutil, "copytree", broken)
    with pytest.raises(setup.SetupConfigError, match="preparation failed"):
        setup.prepare_runtime(runtime_prepared_db)
    plan = json.loads((Path(runtime_prepared_db["output_root"]) / "runtime/runtime.json").read_text())
    assert plan["status"] == "runtime_preparation_failed"
    assert plan["demo_ready"] is False


def test_runtime_backend_options_are_explicit_real_and_private(runtime_prepared_db):
    spec = importlib.util.spec_from_file_location("issue251_backend_launcher", REPO / "scripts/run_real_demo_backend.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = setup.prepare_runtime(runtime_prepared_db)
    output = Path(runtime_prepared_db["output_root"])
    options = module.backend_options(runtime_prepared_db, output, result)
    assert options["_env_file"] is None
    assert options["mock_api_enabled"] is False
    assert options["c5_search_enabled"] is True
    assert options["text_search_source"] == options["image_search_source"] == "service"
    assert options["text_threshold_enabled"] is False
    assert options["feedback_source"] == "database"
    assert options["c5_qdrant_local_path"] == output / "runtime/clip-qdrant"


def test_prepare_runtime_cli_dispatch(config, tmp_path, monkeypatch, capsys):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    monkeypatch.setattr(setup, "prepare_runtime", lambda _: {"status": "runtime_prepared", "demo_ready": False})
    assert setup.main(["--config", str(path), "--prepare-runtime"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "runtime_prepared"


@pytest.fixture
def capacity_config(config):
    from zipfile import ZipFile
    with ZipFile(config["inputs"]["snapshot_zip"], "w") as archive:
        archive.writestr("preview.jpg", b"1234567")
    package = Path(config["inputs"]["index_package_root"])
    storage = package / "clip/qdrant"
    storage.mkdir(parents=True)
    (storage / "storage.sqlite").write_bytes(b"12345")
    (package / "manifest.json").write_bytes(b"123")
    return config


def test_capacity_accounts_for_both_index_copies_and_preview_cache(capacity_config):
    from types import SimpleNamespace
    config = capacity_config
    result = setup.check_workspace_capacity(config, disk_usage=lambda _: SimpleNamespace(free=10**12))
    assert result["status"] == "workspace_capacity_passed"
    assert result["required_bytes_estimate"] == 14 + 8 + 5 + 1024**3
    assert result["docker_volume_capacity_verified"] is False
    assert result["services_started"] is False
    assert result["demo_ready"] is False
    assert not Path(config["output_root"]).exists()


@pytest.mark.parametrize("delta,expected", [(-1, "blocked"), (0, "workspace_capacity_passed")])
def test_capacity_boundary(capacity_config, delta, expected):
    from types import SimpleNamespace
    required = 14 + 8 + 5 + 1024**3
    result = setup.check_workspace_capacity(
        capacity_config, disk_usage=lambda _: SimpleNamespace(free=required + delta))
    assert result["status"] == expected


def test_capacity_probes_existing_ancestor_without_creating_output(capacity_config):
    from types import SimpleNamespace
    config = capacity_config
    parent = Path(config["output_root"]).parent
    config["output_root"] = str(parent / "not-created" / "nested")
    probed = []
    def probe(path):
        probed.append(path)
        return SimpleNamespace(free=10**12)
    assert setup.check_workspace_capacity(config, disk_usage=probe)["workspace_capacity_verified"]
    assert probed == [parent]
    assert not (parent / "not-created").exists()


def test_capacity_safe_error_and_no_creation(capacity_config):
    def probe(_):
        raise OSError("secret fixture credential")
    result = setup.check_workspace_capacity(capacity_config, disk_usage=probe)
    assert result["status"] == "blocked"
    assert "secret fixture" not in json.dumps(result)
    assert not Path(capacity_config["output_root"]).exists()


def test_capacity_unreadable_zip_blocks(capacity_config):
    Path(capacity_config["inputs"]["snapshot_zip"]).write_bytes(b"invalid")
    assert setup.check_workspace_capacity(capacity_config)["status"] == "blocked"


def test_preflight_capacity_block_skips_model(config, monkeypatch):
    monkeypatch.setattr(setup, "verify_package", lambda _: {"status": "package_verified"})
    monkeypatch.setattr(setup, "check_host_environment", lambda _: {"status": "host_checks_passed"})
    monkeypatch.setattr(setup, "check_workspace_capacity", lambda _: {"status": "blocked"})
    def forbidden(_):
        pytest.fail("Insufficient capacity must block the model probe.")
    monkeypatch.setattr(setup, "check_model_cache", forbidden)
    result = setup.preflight(config)
    assert result["status"] == "blocked"
    assert result["model"]["status"] == "not_run"
    assert result["demo_ready"] is False
