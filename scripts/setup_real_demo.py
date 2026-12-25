"""Issue #251 staged setup: validate, preflight, prepare inputs and start owned PostgreSQL."""

import os
import socket
import shutil
import secrets
from uuid import uuid4
import subprocess
import sys
from datetime import datetime, timezone
import argparse
import hashlib
import json
import re
from pathlib import PurePosixPath
from pathlib import Path


class SetupConfigError(ValueError):
    """Configuration error safe to display without credentials."""


def require(condition, message):
    if not condition:
        raise SetupConfigError(message)


def exact_keys(value, expected, label):
    require(
        isinstance(value, dict) and set(value) == set(expected),
        f"{label}: missing or unsupported fields.",
    )


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Config contains duplicate JSON keys.")
        result[key] = value
    return result


def absolute_path(value, label):
    require(
        isinstance(value, str) and value and value == value.strip(),
        f"{label}: provide a nonempty path without surrounding whitespace.",
    )
    path = Path(value)
    require(path.is_absolute(), f"{label}: absolute path required.")
    return path.resolve()


def overlaps(left, right):
    return (
        left == right
        or left.is_relative_to(right)
        or right.is_relative_to(left)
    )


def validate_config(config, *, existing_output=False):
    exact_keys(
        config,
        (
            "schema_version",
            "snapshot",
            "profile",
            "inputs",
            "output_root",
            "ports",
        ),
        "config",
    )
    require(
        config["schema_version"] == "real-demo-setup-v1",
        "Unsupported schema_version.",
    )
    require(
        config["snapshot"] == "home-interior-1000-v1",
        "Unsupported snapshot.",
    )
    require(config["profile"] == "clip", "Only CLIP is supported.")

    exact_keys(
        config["inputs"],
        ("snapshot_zip", "index_package_root", "model_cache_root"),
        "inputs",
    )
    paths = {
        key: absolute_path(value, f"inputs.{key}")
        for key, value in config["inputs"].items()
    }

    require(
        paths["snapshot_zip"].is_file(),
        "Snapshot ZIP file is missing.",
    )
    require(
        paths["index_package_root"].is_dir(),
        "Index package directory is missing.",
    )
    require(
        paths["model_cache_root"].is_dir(),
        "Model cache directory is missing.",
    )

    output = absolute_path(config["output_root"], "output_root")
    require(
        output.is_dir() if existing_output else not output.exists(),
        "Output must be an existing prepared directory." if existing_output
        else "Output already exists; choose a new dedicated directory.",
    )
    for key, path in paths.items():
        require(
            not overlaps(output, path),
            f"Output overlaps input: {key}.",
        )

    exact_keys(
        config["ports"],
        ("postgres", "backend", "frontend"),
        "ports",
    )
    ports = list(config["ports"].values())
    require(
        all(type(port) is int and 1024 <= port <= 65535 for port in ports),
        "Ports must be integers between 1024 and 65535.",
    )
    require(len(set(ports)) == len(ports), "Ports must be distinct.")

    return {
        "status": "config_validated",
        "snapshot": config["snapshot"],
        "profile": config["profile"],
        "config_shape_valid": True,
        "input_paths_exist": True,
        "output_path_is_new": not output.exists(),
        "output_does_not_overlap_inputs": True,
        "ports_have_valid_distinct_values": True,
        "artifact_hashes_verified": False,
        "model_cache_contents_verified": False,
        "prerequisites_verified": False,
        "ports_availability_verified": False,
        "services_started": False,
        "demo_ready": False,
    }

PINNED_ARTIFACT_HASHES = {
    "snapshot_zip": (
        "909ca80fadfb6082ec09515f26fc267ee0"
        "cbc263fc72d940e77ff32b075d02ad"
    ),
    "clip_manifest": (
        "8f14d72383ca0d390664be93d5d2ef19c"
        "31cb74749ec9b6b63636c96e30120cd"
    ),
}

ASSETS_SHA256 = (
    "7aae62dd8ccc581c30eb0e33d5452977c"
    "fa0e7d35672e2c84371faf22bbd8d73"
)

EXPECTED_CLIP_CONFIG = {
    "dataset_snapshot": (
        "home-interior-1000-v1-sha256:" + ASSETS_SHA256
    ),
    "dimension": 512,
    "index_version": "issue218-home-interior-1000-v1-clip-v1",
    "model_id": "openai/clip-vit-base-patch32",
    "model_revision": (
        "3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268"
    ),
    "preprocessing_version": "clip-slow-processor-rgb-l2-v1",
}


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_artifact_pins(config):
    """Check pinned files and manifest identity without opening storage."""
    validation = validate_config(config)

    snapshot = Path(config["inputs"]["snapshot_zip"]).resolve()
    package = Path(config["inputs"]["index_package_root"]).resolve()
    manifest_path = (package / "clip" / "index-manifest.json").resolve()

    require(
        manifest_path.is_relative_to(package),
        "CLIP manifest escapes package directory.",
    )
    require(manifest_path.is_file(), "CLIP manifest is missing.")

    snapshot_hash = file_sha256(snapshot)
    require(
        snapshot_hash == PINNED_ARTIFACT_HASHES["snapshot_zip"],
        "Snapshot ZIP SHA-256 mismatch.",
    )

    manifest_bytes = manifest_path.read_bytes()
    manifest_hash = hashlib.sha256(manifest_bytes).hexdigest()
    require(
        manifest_hash == PINNED_ARTIFACT_HASHES["clip_manifest"],
        "CLIP manifest SHA-256 mismatch.",
    )

    try:
        manifest = json.loads(
            manifest_bytes.decode("utf-8"),
            object_pairs_hook=unique_object,
        )
    except (UnicodeError, ValueError):
        raise SetupConfigError("CLIP manifest is not valid JSON.") from None

    require(isinstance(manifest, dict), "CLIP manifest must be an object.")

    expected = {
        "schema_version": "issue218-index-manifest-v1",
        "snapshot": "home-interior-1000-v1",
        "profile": "clip",
        "collection": "issue218_home_interior_1000_clip_v1",
        "vector_name": "clip_6f3a271647617274",
        "asset_count": 1000,
        "point_count": 1000,
        "distance": "Cosine",
    }

    for field, wanted in expected.items():
        actual = manifest.get(field)
        require(
            type(actual) is type(wanted) and actual == wanted,
            f"CLIP manifest identity mismatch: {field}.",
        )

    config_actual = manifest.get("index_config")
    require(
        isinstance(config_actual, dict),
        "CLIP manifest index_config is missing.",
    )

    for field, wanted in EXPECTED_CLIP_CONFIG.items():
        actual = config_actual.get(field)
        require(
            type(actual) is type(wanted) and actual == wanted,
            f"CLIP index config mismatch: {field}.",
        )

    return {
        **validation,
        "status": "artifact_pins_verified",
        "artifact_hashes_verified": True,
        "snapshot_zip_sha256": snapshot_hash,
        "clip_manifest_sha256": manifest_hash,
        "clip_manifest_identity_verified": True,
        "package_contents_verified": False,
        "index_storage_verified": False,
        "model_cache_contents_verified": False,
        "services_started": False,
        "demo_ready": False,
    }

INDEX_CHECKSUMS_SHA256 = (
    "dc0a442a0f8656d30eed6c157a6f52b6cf"
    "5ebe104323fc2289fd2f125a17d0de"
)


def verify_package_files(root, *, expected_checksum_sha256, expected_count):
    """Verify a pinned checksum inventory without opening storage."""
    root = Path(root).resolve()
    checksum_path = root / "CHECKSUMS.sha256"

    require(root.is_dir(), "Index package directory is missing.")
    require(checksum_path.is_file(), "Package checksum file is missing.")
    require(
        file_sha256(checksum_path) == expected_checksum_sha256,
        "Package checksum inventory SHA-256 mismatch.",
    )

    entries = {}
    casefold_names = set()

    for line in checksum_path.read_text(
        encoding="utf-8-sig"
    ).splitlines():
        if not line.strip():
            continue

        match = re.fullmatch(r"([0-9a-fA-F]{64}) [ *](.+)", line)
        require(match is not None, "Malformed package checksum entry.")
        expected, name = match.groups()
        relative = PurePosixPath(name)

        require(
            "\\" not in name
            and ":" not in name
            and not relative.is_absolute()
            and all(
                part not in {"", ".", ".."}
                for part in name.split("/")
            ),
            "Unsafe package checksum path.",
        )
        require(
            name.casefold() not in casefold_names,
            "Duplicate package checksum path.",
        )
        casefold_names.add(name.casefold())

        path = root / Path(*relative.parts)
        require(
            not path.is_symlink()
            and path.resolve().is_relative_to(root),
            "Package member escapes root or is a symlink.",
        )
        require(path.is_file(), "Package member is missing.")
        require(
            file_sha256(path) == expected.lower(),
            "Package member SHA-256 mismatch.",
        )
        entries[name] = expected.lower()

    require(
        len(entries) == expected_count,
        "Unexpected package checksum entry count.",
    )

    inventory = set()
    for path in root.rglob("*"):
        require(
            not path.is_symlink(),
            "Package inventory contains a symlink.",
        )
        require(
            path.resolve().is_relative_to(root),
            "Package inventory escapes root.",
        )
        if path.is_file():
            inventory.add(path.relative_to(root).as_posix())

    require(
        inventory == set(entries) | {"CHECKSUMS.sha256"},
        "Package has missing or unlisted files.",
    )

    return {
        "status": "package_checksums_passed",
        "verified_entries": len(entries),
        "checksum_file_sha256": expected_checksum_sha256,
        "file_inventory_matches": True,
    }


def verify_package(config):
    pins = verify_artifact_pins(config)
    package = verify_package_files(
        config["inputs"]["index_package_root"],
        expected_checksum_sha256=INDEX_CHECKSUMS_SHA256,
        expected_count=2045,
    )

    return {
        **pins,
        "status": "package_verified",
        "package_contents_verified": True,
        "package_checks": package,
        "index_storage_verified": False,
        "model_cache_contents_verified": False,
        "services_started": False,
        "demo_ready": False,
    }

def check_host_environment(config, *, runner=None, socket_factory=None, existing_output=False):
    """Check tools and loopback ports without starting services."""
    validate_config(config, existing_output=existing_output)

    if runner is None:
        runner = subprocess.run
    if socket_factory is None:
        socket_factory = socket.socket

    commands = {
        "docker": [
            "docker", "info",
            "--format", "{{.ServerVersion}}|{{.OSType}}",
        ],
        "compose": ["docker", "compose", "version", "--short"],
        "node": ["node", "--version"],
        "npm": ["npm.cmd" if os.name == "nt" else "npm", "--version"],
    }

    tools = {}
    for name, command in commands.items():
        try:
            completed = runner(
                command,
                capture_output=True,
                text=True,
                timeout=30,
                shell=False,
            )
            output = completed.stdout.strip()
            passed = completed.returncode == 0 and bool(output)
            if name == "docker":
                version, separator, system = output.partition("|")
                passed = passed and bool(version) and separator == "|"
                passed = passed and system == "linux"
            tools[name] = {"passed": bool(passed)}
        except (OSError, subprocess.SubprocessError):
            # Do not expose raw command errors or environment contents.
            tools[name] = {"passed": False}

    ports = {}
    opened = []
    try:
        for name, port in config["ports"].items():
            try:
                sock = socket_factory(socket.AF_INET, socket.SOCK_STREAM)
                opened.append(sock)
                if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    sock.setsockopt(
                        socket.SOL_SOCKET,
                        socket.SO_EXCLUSIVEADDRUSE,
                        1,
                    )
                sock.bind(("127.0.0.1", port))
                available = True
            except OSError:
                available = False
            ports[name] = {"port": port, "available": available}
    finally:
        for sock in opened:
            sock.close()

    prerequisites_passed = all(item["passed"] for item in tools.values())
    ports_passed = all(item["available"] for item in ports.values())

    return {
        "status": (
            "host_checks_passed"
            if prerequisites_passed and ports_passed
            else "blocked"
        ),
        "tools": tools,
        "ports": ports,
        "prerequisites_verified": prerequisites_passed,
        "ports_availability_verified": ports_passed,
        "port_check_scope": "IPv4 loopback availability at check time",
        "services_started": False,
        "demo_ready": False,
    }


MODEL_PROBE_CODE = r"""
import contextlib
import json
import math
import sys

with contextlib.redirect_stdout(sys.stderr):
    sys.path.insert(0, sys.argv[1])
    from PIL import Image
    from app.embedding.clip_encoder import CLIPEncoder
    encoder = CLIPEncoder(device="cpu", local_files_only=True)
    text = encoder.encode_text("a wooden chair")
    images = encoder.encode_images([Image.new("RGB", (32, 32), (128, 128, 128))])

def valid(vector):
    return (
        isinstance(vector, list) and len(vector) == 512
        and all(type(v) in (int, float) and math.isfinite(v) for v in vector)
        and abs(sum(v * v for v in vector) - 1.0) < 0.001
    )

print(json.dumps({
    "model_id": encoder.model_id,
    "revision": encoder.revision,
    "preprocessing_version": encoder.preprocessing_version,
    "dimension": encoder.dimension,
    "text_probe_passed": valid(text),
    "image_probe_passed": len(images) == 1 and valid(images[0]),
}))
"""


def check_model_cache(config, *, runner=None, existing_output=False):
    """Load pinned CLIP offline in an isolated child environment."""
    validate_config(config, existing_output=existing_output)
    if runner is None:
        runner = subprocess.run
    result = {
        "status": "blocked",
        "model_cache_contents_verified": False,
        "network_downloads_allowed": False,
        "asset_vectors_encoded": 0,
        "database_opened": False,
        "qdrant_opened": False,
        "demo_ready": False,
    }
    cache = Path(config["inputs"]["model_cache_root"]).resolve()
    snapshot = (
        cache / "models--openai--clip-vit-base-patch32" / "snapshots"
        / EXPECTED_CLIP_CONFIG["model_revision"]
    )
    names = (
        "config.json", "preprocessor_config.json", "tokenizer_config.json",
        "special_tokens_map.json", "tokenizer.json", "vocab.json", "merges.txt",
    )
    weights = [snapshot / name for name in ("model.safetensors", "pytorch_model.bin")]
    if not all((snapshot / name).is_file() and (snapshot / name).stat().st_size
               for name in names) or not any(p.is_file() and p.stat().st_size for p in weights):
        return {**result, "reason": "Pinned model cache is missing or incomplete."}

    env = os.environ.copy()
    env.update({
        "HF_HUB_CACHE": str(cache),
        "HF_HOME": str(cache.parent),
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1",
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
    })
    env.pop("TRANSFORMERS_CACHE", None)
    try:
        completed = runner(
            [sys.executable, "-c", MODEL_PROBE_CODE,
             str(Path(__file__).resolve().parents[1] / "backend")],
            env=env, capture_output=True, text=True,
            encoding="utf-8", timeout=180, shell=False,
        )
        if completed.returncode != 0:
            return {**result, "reason": "Offline model load/probe failed."}
        probe = json.loads(completed.stdout, object_pairs_hook=unique_object)
        expected = {
            "model_id": EXPECTED_CLIP_CONFIG["model_id"],
            "revision": EXPECTED_CLIP_CONFIG["model_revision"],
            "preprocessing_version": EXPECTED_CLIP_CONFIG["preprocessing_version"],
            "dimension": 512,
            "text_probe_passed": True,
            "image_probe_passed": True,
        }
        if not isinstance(probe, dict) or any(
            type(probe.get(k)) is not type(v) or probe.get(k) != v
            for k, v in expected.items()
        ):
            return {**result, "reason": "Offline model identity/vector checks failed."}
        return {
            **result,
            "status": "offline_model_probe_passed",
            "model_cache_contents_verified": True,
            "probe": probe,
        }
    except (OSError, subprocess.SubprocessError, UnicodeError, ValueError):
        return {**result, "reason": "Offline model probe unavailable or unreadable."}



def check_workspace_capacity(config, *, disk_usage=None):
    """Estimate new workspace allocation without extraction or opening storage.

    Called after pinned package verification. This is a point-in-time workspace
    estimate, not a reservation or a check of Docker Desktop's virtual disk.
    """
    from zipfile import ZipFile, BadZipFile
    disk_usage = disk_usage or shutil.disk_usage
    result = {
        "status": "blocked",
        "workspace_capacity_verified": False,
        "docker_volume_capacity_verified": False,
        "services_started": False,
        "demo_ready": False,
        "scope": "Estimated allocation on output workspace filesystem only; not reserved.",
    }
    try:
        validate_config(config)
        output = Path(config["output_root"]).resolve()
        ancestor = output.parent
        while not ancestor.exists():
            ancestor = ancestor.parent
        require(ancestor.is_dir(), "Output ancestor must be a directory.")
        package = Path(config["inputs"]["index_package_root"]).resolve()
        require(not package.is_symlink(), "Unsafe package root.")
        storage = package / "clip/qdrant"
        require(storage.is_dir(), "Missing CLIP storage directory.")
        package_bytes = 0
        storage_bytes = 0
        for path in package.rglob("*"):
            require(not path.is_symlink() and path.resolve().is_relative_to(package),
                    "Unsafe package member.")
            if path.is_file():
                size = path.stat().st_size
                package_bytes += size
                if path.is_relative_to(storage):
                    storage_bytes += size
        with ZipFile(config["inputs"]["snapshot_zip"]) as archive:
            # Count full archive twice, conservatively allowing extracted files
            # and the offline preview cache. No members are extracted here.
            archive_bytes = sum(item.file_size for item in archive.infolist())
        components = {
            "snapshot_and_cache_estimate": 2 * archive_bytes,
            "private_index_package": package_bytes,
            "runtime_clip_storage_copy": storage_bytes,
            "build_logs_growth_reserve": 1024 ** 3,
        }
        required = sum(components.values())
        free = disk_usage(ancestor).free
        require(type(free) is int and free >= 0, "Invalid free-space result.")
        passed = free >= required
        result.update(
            status="workspace_capacity_passed" if passed else "blocked",
            workspace_capacity_verified=passed,
            filesystem_probe_path=str(ancestor),
            required_bytes_estimate=required, free_bytes_at_check=free,
            estimate_components=components,
        )
        if not passed:
            result["reason"] = "Insufficient free workspace capacity for the configured estimate."
    except (OSError, ValueError, BadZipFile, RuntimeError):
        result["reason"] = "Workspace capacity could not be checked safely."
    return result


def preflight(config):
    """Check inputs/host/model; do not create or start a demo stack."""
    started = datetime.now(timezone.utc).isoformat()
    package = verify_package(config)
    capacity = check_workspace_capacity(config)
    host = check_host_environment(config)
    model = (
        check_model_cache(config)
        if host["status"] == "host_checks_passed"
        and capacity["status"] == "workspace_capacity_passed"
        else {"status": "not_run", "model_cache_contents_verified": False}
    )
    passed = (
        host["status"] == "host_checks_passed"
        and capacity["status"] == "workspace_capacity_passed"
        and model["status"] == "offline_model_probe_passed"
    )
    return {
        "status": "preflight_passed" if passed else "blocked",
        "started_at_utc": started,
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        "package": package,
        "host": host,
        "capacity": capacity,
        "model": model,
        "snapshot_contents_verified": False,
        "index_storage_verified": False,
        "database_opened": False,
        "qdrant_opened": False,
        "services_started": False,
        "demo_ready": False,
        "scope": (
            "Pinned artifact hashes, index-package inventory, host tools/ports "
            "workspace capacity estimate and offline model probes only; no stack or retrieval smoke."
        ),
    }



def _prepare_snapshot_for_setup(archive, destination):
    """Reuse #201's pinned, offline snapshot validator/extractor."""
    backend = str(Path(__file__).resolve().parents[1] / "backend")
    if backend not in sys.path:
        sys.path.insert(0, backend)
    from app.services.snapshot_package import prepare_snapshot_package
    return prepare_snapshot_package(archive, destination)


def prepare_inputs(config, *, snapshot_preparer=None):
    """Create a new owned output; preserve failed attempts for inspection."""
    package = verify_package(config)
    output = Path(config["output_root"]).resolve()
    allowed = Path(__file__).resolve().parents[1] / "data" / "processed"
    require(
        output.is_relative_to(allowed.resolve()) and output != allowed.resolve(),
        "Preparation output must be a new directory under repo data/processed.",
    )
    if snapshot_preparer is None:
        snapshot_preparer = _prepare_snapshot_for_setup
    output.mkdir(parents=True, exist_ok=False)
    receipt_path = output / "inputs-receipt.json"
    receipt = {
        "schema_version": "real-demo-inputs-v1",
        "status": "preparing",
        "owner_issue": 251,
        "run_id": uuid4().hex,
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "output_root": str(output),
        "snapshot": config["snapshot"],
        "profile": config["profile"],
        "snapshot_contents_verified": False,
        "private_index_copy_verified": False,
        "index_storage_verified": False,
        "database_opened": False,
        "qdrant_opened": False,
        "services_started": False,
        "demo_ready": False,
    }

    def save():
        receipt_path.write_text(
            json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    try:
        save()
        rows, snapshot_receipt = snapshot_preparer(
            Path(config["inputs"]["snapshot_zip"]), output / "package",
        )
        require(
            isinstance(rows, list) and len(rows) == 1000
            and snapshot_receipt.get("snapshot") == config["snapshot"]
            and snapshot_receipt.get("count") == 1000
            and snapshot_receipt.get("previews_verified") == 1000
            and snapshot_receipt.get("assets_sha256") == ASSETS_SHA256,
            "Prepared snapshot count, identity or preview checks failed.",
        )
        receipt["snapshot_receipt"] = snapshot_receipt
        receipt["snapshot_contents_verified"] = True
        save()

        private = output / "index-package"
        shutil.copytree(config["inputs"]["index_package_root"], private)
        copy_checks = verify_package_files(
            private,
            expected_checksum_sha256=INDEX_CHECKSUMS_SHA256,
            expected_count=2045,
        )
        # Recheck source inputs after extraction/copy. Do not rewrite them.
        verify_package_files(
            config["inputs"]["index_package_root"],
            expected_checksum_sha256=INDEX_CHECKSUMS_SHA256,
            expected_count=2045,
        )
        after = {
            "snapshot_zip_sha256": file_sha256(Path(config["inputs"]["snapshot_zip"])),
            "clip_manifest_sha256": file_sha256(
                Path(config["inputs"]["index_package_root"]) / "clip/index-manifest.json"
            ),
        }
        require(
            after["snapshot_zip_sha256"] == package["snapshot_zip_sha256"]
            and after["clip_manifest_sha256"] == package["clip_manifest_sha256"],
            "Source artifact changed during preparation.",
        )
        # Inventory only the prepared snapshot, not future mutable DB/storage.
        snapshot_files = sorted(p for p in (output / "package").rglob("*") if p.is_file())
        checksums = "".join(
            f"{file_sha256(p)}  {p.relative_to(output / 'package').as_posix()}\n"
            for p in snapshot_files
        )
        (output / "snapshot-CHECKSUMS.sha256").write_text(checksums, encoding="utf-8")
        receipt.update({
            "status": "inputs_prepared",
            "private_index_copy_verified": True,
            "source_inputs_reverified": True,
            "private_index_checks": copy_checks,
            "snapshot_file_count": len(snapshot_files),
            "snapshot_checksum_file": "snapshot-CHECKSUMS.sha256",
            "snapshot_zip_sha256": package["snapshot_zip_sha256"],
            "clip_manifest_sha256": package["clip_manifest_sha256"],
            "private_index_root": str(private),
            "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        })
        save()
    except Exception:
        receipt["status"] = "preparation_failed"
        receipt["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
        save()
        raise SetupConfigError(
            "Input preparation failed; retained output and inputs-receipt.json. "
            "Use a new output directory after inspecting this attempt."
        ) from None
    return {**receipt, "receipt_path": str(receipt_path)}



def load_prepared_output(config):
    validate_config(config, existing_output=True)
    output = Path(config["output_root"]).resolve()
    allowed = Path(__file__).resolve().parents[1] / "data/processed"
    require(output.is_relative_to(allowed.resolve()) and output != allowed.resolve(),
            "Prepared output must belong to repo data/processed.")
    receipt = json.loads((output / "inputs-receipt.json").read_text(encoding="utf-8-sig"),
                         object_pairs_hook=unique_object)
    require(
        receipt.get("schema_version") == "real-demo-inputs-v1"
        and receipt.get("owner_issue") == 251
        and receipt.get("status") == "inputs_prepared"
        and receipt.get("snapshot") == config["snapshot"]
        and receipt.get("profile") == config["profile"]
        and receipt.get("snapshot_contents_verified") is True
        and receipt.get("private_index_copy_verified") is True
        and receipt.get("source_inputs_reverified") is True
        and receipt.get("snapshot_zip_sha256") == PINNED_ARTIFACT_HASHES["snapshot_zip"]
        and receipt.get("clip_manifest_sha256") == PINNED_ARTIFACT_HASHES["clip_manifest"]
        and Path(receipt.get("output_root", "")).resolve() == output
        and re.fullmatch(r"[0-9a-f]{32}", receipt.get("run_id", "")),
        "Prepared output ownership, state or pins do not match.",
    )
    require(file_sha256(output / "package/assets.json") == ASSETS_SHA256,
            "Prepared assets hash mismatch.")
    require(
        file_sha256(output / "package/candidate-ids.txt")
        == "8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64",
        "Prepared candidate IDs hash mismatch.",
    )
    return output, receipt


def postgres_port_available(port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        sock.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def start_postgres(config, *, runner=None):
    """Start only a new, locally owned PostgreSQL project; no SQL/migrations yet."""
    output, inputs = load_prepared_output(config)
    stage = output / "postgres"
    require(not stage.exists(), "PostgreSQL stage already exists; inspect its receipt before retry.")
    if runner is None:
        runner = subprocess.run
    project = "issue251-" + inputs["run_id"]
    volume = project + "-data"
    labels = {"org.se2026.issue": "251", "org.se2026.run_id": inputs["run_id"]}
    port = config["ports"]["postgres"]
    result = {
        "status": "blocked", "stage": "postgres_start",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "project": project, "volume": volume,
        "host": "127.0.0.1", "port": port,
        "database": "test_issue251_demo", "username": "semantic",
        "input_receipt_sha256": file_sha256(output / "inputs-receipt.json"),
        "services_started": False,
        "database_sql_checked": False, "data_loaded": False,
        "qdrant_opened": False, "demo_ready": False,
    }
    attempted_start = False

    def call(command, message, *, timeout=30):
        try:
            completed = runner(command, capture_output=True, text=True,
                               encoding="utf-8", timeout=timeout, shell=False)
        except (OSError, subprocess.SubprocessError, UnicodeError):
            raise SetupConfigError(message) from None
        require(completed.returncode == 0, message)
        return completed.stdout.strip()

    try:
        endpoint = call(
            ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
            "Docker context unavailable.",
        )
        require(endpoint.startswith(("npipe://", "unix://")),
                "A local Docker endpoint is required.")
        require(call(["docker", "info", "--format", "{{.OSType}}"],
                     "Docker Engine unavailable.") == "linux", "Linux Docker Engine required.")
        image_id = call(["docker", "image", "inspect", "postgres:17", "--format", "{{.Id}}"],
                        "Local postgres:17 image missing; obtain the image explicitly, then retry.")
        require(re.fullmatch(r"sha256:[0-9a-f]{64}", image_id),
                "Cannot identify local PostgreSQL image.")
        result["image_id"] = image_id
        for resource in ("container", "volume", "network"):
            command = (["docker", "ps", "-aq"] if resource == "container"
                       else ["docker", resource, "ls", "-q"])
            existing = call(command + ["--filter", "label=com.docker.compose.project=" + project],
                            "Cannot inventory Docker project resources.")
            require(not existing, "Project resources already exist; no adoption or deletion performed.")
        require(postgres_port_available(port), "PostgreSQL loopback port is occupied.")

        stage.mkdir(exist_ok=False)
        password_path = stage / "postgres-password.txt"
        with password_path.open("x", encoding="ascii") as stream:
            stream.write(secrets.token_urlsafe(32))
        os.chmod(password_path, 0o600)
        compose = {
            "services": {
                "postgres": {
                    "image": image_id,
                    "environment": {
                        "POSTGRES_USER": "semantic",
                        "POSTGRES_DB": "test_issue251_demo",
                        "POSTGRES_PASSWORD_FILE": "/run/secrets/postgres_password",
                    },
                    "secrets": ["postgres_password"],
                    "ports": [f"127.0.0.1:{port}:5432"],
                    "volumes": ["postgres_data:/var/lib/postgresql/data"],
                    "labels": labels,
                    "healthcheck": {
                        "test": ["CMD", "pg_isready", "-U", "semantic", "-d", "test_issue251_demo"],
                        "interval": "2s", "timeout": "3s", "retries": 30,
                    },
                }
            },
            "volumes": {"postgres_data": {"name": volume, "labels": labels}},
            "secrets": {"postgres_password": {"file": "./postgres-password.txt"}},
        }
        compose_path = stage / "compose.postgres.json"
        compose_path.write_text(json.dumps(compose, indent=2) + "\n", encoding="utf-8")
        (stage / "connection.json").write_text(json.dumps({
            "host": "127.0.0.1", "port": port, "database": "test_issue251_demo",
            "username": "semantic", "password_file": str(password_path),
        }, indent=2) + "\n", encoding="utf-8")
        receipt_path = stage / "postgres-start.json"
        result["receipt_path"] = str(receipt_path)
        result["compose_path"] = str(compose_path)
        result["status"] = "starting"
        receipt_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        prefix = ["docker", "compose", "-p", project, "-f", str(compose_path)]
        call(prefix + ["config", "--quiet"], "Generated PostgreSQL Compose config is invalid.")
        attempted_start = True
        # No pulls/builds, no removal of orphans, no existing project adoption.
        call(prefix + ["up", "--wait", "--wait-timeout", "90", "--pull", "never",
                       "--no-build", "postgres"],
             "PostgreSQL start/health failed; inspect the retained project and receipt.", timeout=120)
        cid = call(prefix + ["ps", "-q", "postgres"], "Cannot identify PostgreSQL container.")
        require(re.fullmatch(r"[0-9a-f]{12,64}", cid), "Unexpected PostgreSQL container identity.")
        actual = json.loads(call(["docker", "inspect", cid], "Cannot inspect PostgreSQL container."))
        require(isinstance(actual, list) and len(actual) == 1, "Unexpected container inspection result.")
        actual = actual[0]
        actual_labels = actual.get("Config", {}).get("Labels", {})
        bindings = actual.get("HostConfig", {}).get("PortBindings", {}).get("5432/tcp", [])
        mounts = actual.get("Mounts", [])
        require(
            actual.get("Image") == image_id
            and actual.get("State", {}).get("Status") == "running"
            and actual.get("State", {}).get("Health", {}).get("Status") == "healthy"
            and all(actual_labels.get(k) == v for k, v in labels.items())
            and actual_labels.get("com.docker.compose.project") == project
            and len(bindings) == 1 and bindings[0] == {"HostIp": "127.0.0.1", "HostPort": str(port)}
            and any(m.get("Type") == "volume" and m.get("Name") == volume
                    and m.get("Destination") == "/var/lib/postgresql/data" for m in mounts),
            "Started container identity, ownership, health, port or volume mismatch.",
        )
        result.update(status="postgres_started", services_started=True, container_id=cid)
    except (SetupConfigError, OSError, ValueError) as error:
        result.update(
            status="blocked",
            services_started=None if attempted_start else False,
            reason=str(error) if isinstance(error, SetupConfigError)
            else "PostgreSQL preparation/inspection failed; inspect local stage files.",
        )
    result["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
    if "receipt_path" in result:
        Path(result["receipt_path"]).write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
        )
    return result




def make_migration_config(repo, connection):
    """Keep Alembic status text off the machine-readable stdout stream."""
    from alembic.config import Config
    cfg = Config(str(Path(repo) / "backend/alembic.ini"), stdout=sys.stderr)
    cfg.attributes["connection"] = connection
    return cfg


DATABASE_LOAD_CODE = r"""
import contextlib
import json
import sys
from pathlib import Path
from datetime import datetime, timezone

root, work, port, run_id = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
sys.path[:0] = [str(root), str(root / "backend")]
result = {"status": "database_load_failed", "demo_ready": False}
engine = None
try:
    from sqlalchemy import URL, create_engine, inspect, text
    from alembic import command
    from scripts.setup_real_demo import make_migration_config
    from scripts.prepare_issue201_db import snapshot_rows, verify_metadata, run_ingestion

    def require(condition, message):
        if not condition:
            raise ValueError(message)

    inputs = json.loads((work / "inputs-receipt.json").read_text(encoding="utf-8-sig"))
    require(inputs["owner_issue"] == 251 and inputs["run_id"] == run_id
            and inputs["status"] == "inputs_prepared", "input_receipt_changed")
    connection = json.loads((work / "postgres/connection.json").read_text(encoding="utf-8-sig"))
    password_path = work / "postgres/postgres-password.txt"
    require(
        connection == {
            "host": "127.0.0.1", "port": port, "database": "test_issue251_demo",
            "username": "semantic", "password_file": str(password_path)
        }, "unexpected_connection_target",
    )
    password = password_path.read_text(encoding="ascii")
    require(len(password) >= 32, "invalid_local_password_file")
    url = URL.create(
        "postgresql+psycopg", host="127.0.0.1", port=port,
        database="test_issue251_demo", username="semantic", password=password,
        query={"options": "-csearch_path=public"},
    )
    require(not (work / "ingest-1.json").exists() and not (work / "ingest-2.json").exists(),
            "ingestion_report_already_exists")
    rows = json.loads((work / "package/assets.json").read_text(encoding="utf-8"))
    require(len(rows) == 1000, "unexpected_reference_count")
    engine = create_engine(url, hide_parameters=True, connect_args={"connect_timeout": 5})
    with engine.begin() as con:
        identity = con.execute(text("SELECT current_database(), current_user")).one()
        require(tuple(identity) == ("test_issue251_demo", "semantic"), "database_identity_mismatch")
        require(not inspect(con).get_table_names(schema="public"), "new_empty_database_required")
        version = con.scalar(text("SHOW server_version"))
        cfg = make_migration_config(root, con)
        with contextlib.redirect_stdout(sys.stderr):
            command.upgrade(cfg, "head")
            command.check(cfg)
        revision = con.scalar(text("SELECT version_num FROM public.alembic_version"))
    first_report, first_ingestion = run_ingestion(work, url, 1, work / "package/offline-cache.json")
    first = snapshot_rows(engine)
    manifest_db = verify_metadata(first, rows)
    _, second_ingestion = run_ingestion(work, url, 2, first_report)
    second = snapshot_rows(engine)
    verify_metadata(second, rows)
    without_update = lambda values: {
        key: {field: value for field, value in row.items() if field != "updated_at"}
        for key, row in values.items()
    }
    require(without_update(first) == without_update(second), "rerun_changed_metadata_or_protected_fields")
    result = {
        "status": "database_loaded", "snapshot": "home-interior-1000-v1",
        "database": "test_issue251_demo", "schema": "public", "username": "semantic",
        "postgresql_version": version, "migration_revision": revision,
        "record_count": len(second), "manifest_db": manifest_db,
        "first_ingestion": first_ingestion, "second_ingestion": second_ingestion,
        "rerun_identical_except_updated_at": True,
        "database_sql_checked": True, "data_loaded": True,
        "qdrant_opened": False, "demo_ready": False,
    }
except Exception as error:
    result["error_type"] = type(error).__name__
    result["error"] = "Migration/ingestion/verification failed; retain this attempt for inspection."
finally:
    if engine is not None:
        engine.dispose()
result["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
print(json.dumps(result, ensure_ascii=False, indent=2))
raise SystemExit(0 if result["status"] == "database_loaded" else 1)
"""



DATABASE_VERIFY_CODE = r"""
import json
import sys
from hashlib import sha256
from pathlib import Path
from datetime import datetime, timezone

root, work, port, run_id = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
sys.path[:0] = [str(root), str(root / "backend")]
result = {"status": "database_verification_failed", "demo_ready": False}
engine = None
try:
    from sqlalchemy import URL, create_engine, select, text
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from app.models import Asset
    from scripts.prepare_issue201_db import verify_metadata

    def require(condition, message):
        if not condition:
            raise ValueError(message)

    inputs = json.loads((work / "inputs-receipt.json").read_text(encoding="utf-8-sig"))
    require(inputs["owner_issue"] == 251 and inputs["run_id"] == run_id
            and inputs["status"] == "inputs_prepared", "input_receipt_changed")
    password_path = work / "postgres/postgres-password.txt"
    connection = json.loads((work / "postgres/connection.json").read_text(encoding="utf-8-sig"))
    require(connection == {
        "host": "127.0.0.1", "port": port, "database": "test_issue251_demo",
        "username": "semantic", "password_file": str(password_path),
    }, "unexpected_connection_target")
    assets_raw = (work / "package/assets.json").read_bytes()
    require(sha256(assets_raw).hexdigest() ==
            "7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73",
            "reference_hash_mismatch")
    rows = json.loads(assets_raw)
    expected = {(r["asset_id"], r["source"], r["source_id"]) for r in rows}
    history = []
    for name in ("ingest-1.json", "ingest-2.json"):
        raw = (work / name).read_bytes()
        report = json.loads(raw)
        values = report["results"]
        require(report["manifest_sha256"] == sha256(assets_raw).hexdigest()
                and report["summary"] == {
                    "input_count": 1000, "succeeded": 0, "failed": 0, "skipped": 1000
                }
                and len(values) == 1000
                and {(r["asset_id"], r["source"], r["source_id"]) for r in values} == expected
                and all(r.get("database_status") == "saved" and r.get("attempts") == 0
                        for r in values), "historical_ingestion_report_not_complete")
        history.append({"file": name, "sha256": sha256(raw).hexdigest(),
                        "database_saved": 1000, "network_attempts": 0})
    url = URL.create(
        "postgresql+psycopg", host="127.0.0.1", port=port,
        database="test_issue251_demo", username="semantic",
        password=password_path.read_text(encoding="ascii"),
        query={"options": "-csearch_path=public"},
    )
    engine = create_engine(url, hide_parameters=True, connect_args={"connect_timeout": 5})
    with engine.connect() as con:
        try:
            con.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
            read_only = con.scalar(text("SHOW transaction_read_only"))
            isolation = con.scalar(text("SHOW transaction_isolation"))
            require(read_only == "on" and isolation == "repeatable read", "read_only_guard_failed")
            identity = con.execute(text("SELECT current_database(), current_user")).one()
            require(tuple(identity) == ("test_issue251_demo", "semantic"), "database_identity_mismatch")
            version = con.scalar(text("SHOW server_version"))
            revision = con.scalar(text("SELECT version_num FROM public.alembic_version"))
            cfg = Config(str(root / "backend/alembic.ini"), stdout=sys.stderr)
            require([revision] == ScriptDirectory.from_config(cfg).get_heads(), "migration_head_mismatch")
            actual_rows = con.execute(select(Asset.__table__).order_by(Asset.asset_id)).mappings().all()
            stored = {r["asset_id"]: dict(r) for r in actual_rows}
            require(len(actual_rows) == len(stored) == 1000, "unexpected_or_duplicate_actual_ids")
            checked = verify_metadata(stored, rows)
        finally:
            con.rollback()
    result = {
        "status": "database_verified_read_only", "snapshot": "home-interior-1000-v1",
        "database": "test_issue251_demo", "schema": "public", "username": "semantic",
        "postgresql_version": version, "migration_revision": revision,
        "record_count": len(stored), "manifest_db": checked,
        "database_sql_checked": True, "data_loaded": True,
        "transaction_read_only": read_only, "transaction_isolation": isolation,
        "historical_ingestion_reports_verified": True, "historical_ingestion_reports": history,
        "rerun_identical_except_updated_at": None,
        "rerun_verified_in_this_attempt": False,
        "limitation": "Two ingestion reports passed; the original first-read in-memory DB snapshot was not retained.",
        "migration_performed_in_this_attempt": False,
        "ingestion_performed_in_this_attempt": False,
        "qdrant_opened": False, "demo_ready": False,
    }
except Exception as error:
    result["error_type"] = type(error).__name__
    result["error"] = "Read-only verification failed; retain the database and historical evidence."
finally:
    if engine is not None:
        engine.dispose()
result["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
print(json.dumps(result, ensure_ascii=False, indent=2))
raise SystemExit(0 if result["status"] == "database_verified_read_only" else 1)
"""


def load_database(config, *, runner=None, verify_only=False):
    """Validate the owned live container, then migrate and ingest offline."""
    output, inputs = load_prepared_output(config)
    if runner is None:
        runner = subprocess.run
    pg_path = output / "postgres/postgres-start.json"
    pg = json.loads(pg_path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)
    project = "issue251-" + inputs["run_id"]
    port = config["ports"]["postgres"]
    require(
        pg.get("status") == "postgres_started" and pg.get("project") == project
        and pg.get("host") == "127.0.0.1" and pg.get("port") == port
        and pg.get("database") == "test_issue251_demo" and pg.get("username") == "semantic"
        and pg.get("input_receipt_sha256") == file_sha256(output / "inputs-receipt.json")
        and re.fullmatch(r"[0-9a-f]{12,64}", pg.get("container_id", ""))
        and re.fullmatch(r"sha256:[0-9a-f]{64}", pg.get("image_id", "")),
        "PostgreSQL receipt does not match prepared inputs or target.",
    )
    stage = output / ("database-verify-" + uuid4().hex if verify_only else "database")
    require(not stage.exists(), "Database load attempt already exists; inspect it before retrying.")
    result = {
        "status": "blocked", "stage": "database_verify" if verify_only else "database_load",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "project": project, "port": port,
        "input_receipt_sha256": file_sha256(output / "inputs-receipt.json"),
        "postgres_receipt_sha256": file_sha256(pg_path),
        "database_sql_checked": False, "data_loaded": False,
        "qdrant_opened": False, "demo_ready": False,
    }
    # Keep the generated connection target fixed; do not accept ambient DATABASE_URL.
    connection = json.loads((output / "postgres/connection.json").read_text(encoding="utf-8-sig"),
                            object_pairs_hook=unique_object)
    require(connection == {
        "host": "127.0.0.1", "port": port, "database": "test_issue251_demo",
        "username": "semantic", "password_file": str(output / "postgres/postgres-password.txt"),
    }, "Generated connection target changed.")

    try:
        endpoint = runner(
            ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
            capture_output=True, text=True, encoding="utf-8", timeout=30, shell=False,
        )
        require(endpoint.returncode == 0 and endpoint.stdout.strip().startswith(("npipe://", "unix://")),
                "A local Docker endpoint is required for database loading.")
        inspected = runner(
            ["docker", "inspect", pg["container_id"]],
            capture_output=True, text=True, encoding="utf-8", timeout=30, shell=False,
        )
        require(inspected.returncode == 0, "Cannot inspect owned PostgreSQL container.")
        actual = json.loads(inspected.stdout)
        require(isinstance(actual, list) and len(actual) == 1, "Unexpected PostgreSQL container inspection.")
        actual = actual[0]
        labels = actual.get("Config", {}).get("Labels", {})
        require(
            actual.get("Image") == pg["image_id"]
            and actual.get("State", {}).get("Status") == "running"
            and actual.get("State", {}).get("Health", {}).get("Status") == "healthy"
            and labels.get("com.docker.compose.project") == project
            and labels.get("org.se2026.issue") == "251"
            and labels.get("org.se2026.run_id") == inputs["run_id"]
            and actual.get("HostConfig", {}).get("PortBindings", {}).get("5432/tcp")
                == [{"HostIp": "127.0.0.1", "HostPort": str(port)}]
            and any(m.get("Type") == "volume" and m.get("Name") == project + "-data"
                    and m.get("Destination") == "/var/lib/postgresql/data"
                    for m in actual.get("Mounts", [])),
            "Live PostgreSQL target no longer matches its ownership/identity receipt.",
        )
    except (SetupConfigError, OSError, ValueError, subprocess.SubprocessError) as error:
        result["reason"] = str(error) if isinstance(error, SetupConfigError) else "Owned Docker target unavailable."
        result["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
        return result

    stage.mkdir(exist_ok=False)
    report_path = stage / "database-load.json"
    result.update(status="database_loading", receipt_path=str(report_path))
    report_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    try:
        env = os.environ.copy()
        env.update({"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
        completed = runner(
            [sys.executable, "-c", DATABASE_VERIFY_CODE if verify_only else DATABASE_LOAD_CODE,
             str(Path(__file__).resolve().parents[1]), str(output), str(port), inputs["run_id"]],
            env=env, capture_output=True, text=True, encoding="utf-8", timeout=600, shell=False,
        )
        (stage / "worker.stderr.log").write_text(completed.stderr or "", encoding="utf-8")
        worker = json.loads(completed.stdout, object_pairs_hook=unique_object)
        if isinstance(worker, dict):
            (stage / "worker-result.json").write_text(
                json.dumps(worker, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        checked = worker.get("manifest_db", {}) if isinstance(worker, dict) else {}
        require(
            completed.returncode == 0 and isinstance(worker, dict)
            and worker.get("status") == ("database_verified_read_only" if verify_only else "database_loaded")
            and worker.get("snapshot") == config["snapshot"] and worker.get("record_count") == 1000
            and worker.get("database") == "test_issue251_demo" and worker.get("schema") == "public"
            and worker.get("username") == "semantic" and worker.get("database_sql_checked") is True
            and worker.get("data_loaded") is True and worker.get("demo_ready") is False
            and (
                worker.get("transaction_read_only") == "on"
                and worker.get("transaction_isolation") == "repeatable read"
                and worker.get("historical_ingestion_reports_verified") is True
                and worker.get("migration_performed_in_this_attempt") is False
                and worker.get("ingestion_performed_in_this_attempt") is False
                if verify_only else worker.get("rerun_identical_except_updated_at") is True
            )
            and checked.get("count") == checked.get("unique_asset_ids") == checked.get("unique_source_pairs") == 1000
            and all(checked.get(key) == [] for key in (
                "missing_ids", "extra_ids", "metadata_mismatches", "protected_field_or_status_mismatches"
            )),
            "Migration/ingestion/metadata checks failed; retain database and local attempt evidence.",
        )
        result.update(worker)
        result["status"] = "database_verified_read_only" if verify_only else "database_loaded"
    except (SetupConfigError, OSError, ValueError, subprocess.SubprocessError):
        result.update(
            status="database_verification_failed" if verify_only else "database_load_failed",
            reason="Load or verification did not complete; inspect retained local attempt before retrying.",
            database_state="unknown_or_partial",
            demo_ready=False,
        )
    result["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
    report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result



def select_database_receipt(config, output):
    candidates = []
    input_hash = file_sha256(output / "inputs-receipt.json")
    pg_hash = file_sha256(output / "postgres/postgres-start.json")
    for path in output.glob("database*/database-load.json"):
        try:
            report = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)
            checked = report.get("manifest_db", {})
            completed = datetime.fromisoformat(report["completed_at_utc"])
            if (
                completed.tzinfo is not None
                and report.get("status") in {"database_loaded", "database_verified_read_only"}
                and report.get("input_receipt_sha256") == input_hash
                and report.get("postgres_receipt_sha256") == pg_hash
                and report.get("snapshot") == config["snapshot"]
                and report.get("database") == "test_issue251_demo"
                and report.get("port") == config["ports"]["postgres"]
                and report.get("record_count") == 1000 and report.get("data_loaded") is True
                and checked.get("count") == checked.get("unique_asset_ids") == checked.get("unique_source_pairs") == 1000
                and all(checked.get(k) == [] for k in (
                    "missing_ids", "extra_ids", "metadata_mismatches", "protected_field_or_status_mismatches"
                ))
            ):
                candidates.append((completed, str(path), path))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    require(bool(candidates), "No matching successful database receipt; verify the owned database first.")
    return max(candidates)[2]


def storage_file_hashes(root):
    root = Path(root).resolve()
    require(root.is_dir() and (root / "meta.json").is_file(), "Existing local storage is required.")
    result = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink() and path.resolve().is_relative_to(root),
                "Unsafe storage member.")
        if path.is_file() and path.name != ".lock":
            result[path.relative_to(root).as_posix()] = file_sha256(path)
    return result


def prepare_runtime(config):
    output, inputs = load_prepared_output(config)
    db_receipt = select_database_receipt(config, output)
    reference = output / "index-package"
    verify_package_files(reference, expected_checksum_sha256=INDEX_CHECKSUMS_SHA256, expected_count=2045)
    manifest = reference / "clip/index-manifest.json"
    require(file_sha256(manifest) == PINNED_ARTIFACT_HASHES["clip_manifest"], "Runtime manifest pin mismatch.")
    stage = output / "runtime"
    require(not stage.exists(), "Runtime stage already exists; inspect it before preparing another copy.")
    before = storage_file_hashes(reference / "clip/qdrant")
    stage.mkdir(exist_ok=False)
    plan_path = stage / "runtime.json"
    plan = {
        "schema_version": "real-demo-runtime-v1", "status": "runtime_preparing",
        "run_id": inputs["run_id"], "snapshot": config["snapshot"], "profile": "clip",
        "input_receipt_sha256": file_sha256(output / "inputs-receipt.json"),
        "postgres_receipt_sha256": file_sha256(output / "postgres/postgres-start.json"),
        "database_receipt": str(db_receipt), "database_receipt_sha256": file_sha256(db_receipt),
        "manifest_path": str(manifest), "manifest_sha256": PINNED_ARTIFACT_HASHES["clip_manifest"],
        "storage_path": str(stage / "clip-qdrant"), "backend_port": config["ports"]["backend"],
        "frontend_port": config["ports"]["frontend"],
        "model_cache_root": str(Path(config["inputs"]["model_cache_root"]).resolve()),
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "database_record_count": 1000, "index_storage_verified": False,
        "qdrant_opened": False, "backend_started": False, "demo_ready": False,
    }
    try:
        plan_path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
        shutil.copytree(reference / "clip/qdrant", stage / "clip-qdrant",
                        ignore=shutil.ignore_patterns(".lock"))
        require(storage_file_hashes(stage / "clip-qdrant") == before, "Runtime cold storage copy mismatch.")
        require(storage_file_hashes(reference / "clip/qdrant") == before, "Reference storage changed.")
        verify_package_files(reference, expected_checksum_sha256=INDEX_CHECKSUMS_SHA256, expected_count=2045)
        plan.update(status="runtime_prepared", cold_storage_hashes=before,
                    completed_at_utc=datetime.now(timezone.utc).isoformat())
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except Exception:
        plan.update(status="runtime_preparation_failed",
                    completed_at_utc=datetime.now(timezone.utc).isoformat())
        plan_path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
        raise SetupConfigError("Runtime preparation failed; retained partial stage for inspection.") from None
    return {**plan, "runtime_plan": str(plan_path)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)

    modes = parser.add_mutually_exclusive_group(required=False)
    modes.add_argument(
        "--validate-config",
        action="store_true",
        help="Validate configuration only.",
    )
    modes.add_argument(
        "--verify-artifacts",
        action="store_true",
        help="Validate config and pinned snapshot/CLIP manifest.",
    )
    modes.add_argument(
        "--verify-package",
        action="store_true",
        help="Verify artifact pins and the complete index package.",
    )
    modes.add_argument(
        "--preflight", action="store_true",
        help="Check artifacts, host and offline CLIP without starting services.",
    )
    modes.add_argument(
        "--prepare-inputs", action="store_true",
        help="Prepare pinned snapshot and private index copy in a new owned output.",
    )
    modes.add_argument(
        "--start-postgres", action="store_true",
        help="Start a new owned local PostgreSQL project from prepared inputs.",
    )
    modes.add_argument(
        "--load-database", action="store_true",
        help="Migrate the owned empty database and ingest/verify snapshot offline twice.",
    )
    modes.add_argument(
        "--verify-database", action="store_true",
        help="Verify the owned existing database in a read-only transaction; preserve history.",
    )
    modes.add_argument(
        "--prepare-runtime", action="store_true",
        help="Prepare a separate runtime storage copy and pinned local plan.",
    )
    parser.add_argument("--resume", action="store_true",
                        help="Resume a stopped, complete run after verifying owner/config/source pins.")
    args = parser.parse_args(argv)
    mode_names = (
        "validate_config", "verify_artifacts", "verify_package", "preflight",
        "prepare_inputs", "start_postgres", "load_database", "verify_database", "prepare_runtime",
    )
    selected_mode = next((name for name in mode_names if getattr(args, name)), "full_setup")
    if args.resume and selected_mode != "full_setup":
        parser.error("--resume is only supported by the full setup command.")

    try:
        config = json.loads(
            args.config.read_text(encoding="utf-8-sig"),
            object_pairs_hook=unique_object,
        )

        if args.prepare_runtime:
            result = prepare_runtime(config)
        elif args.verify_database:
            result = load_database(config, verify_only=True)
        elif args.load_database:
            result = load_database(config)
        elif args.start_postgres:
            result = start_postgres(config)
        elif args.prepare_inputs:
            result = prepare_inputs(config)
        elif args.preflight:
            result = preflight(config)
        elif args.verify_package:
            result = verify_package(config)
        elif args.verify_artifacts:
            result = verify_artifact_pins(config)
        elif args.validate_config:
            result = validate_config(config)
        else:
            from real_demo_orchestrator import run_setup
            result = run_setup(config, args.config, resume=args.resume)

    except SetupConfigError as error:
        print(json.dumps(
            {
                "status": "validation_failed",
                "mode": selected_mode,
                "error": str(error),
                "demo_ready": False,
            },
            ensure_ascii=False,
            indent=2,
        ))
        return 1

    except (OSError, UnicodeError, ValueError, RuntimeError):
        print(json.dumps(
            {
                "status": "validation_failed",
                "error": "Config or artifacts could not be read or parsed.",
                "demo_ready": False,
            },
            indent=2,
        ))
        return 1

    print(json.dumps(result, ensure_ascii=False, indent=2))
    if selected_mode == "full_setup":
        return result["exit_code"]
    if (args.load_database or args.verify_database) and result["status"] in (
        "database_load_failed", "database_verification_failed"
    ):
        return 1
    return 2 if (args.preflight or args.start_postgres or args.load_database or args.verify_database) and result["status"] == "blocked" else 0


if __name__ == "__main__":
    raise SystemExit(main())