"""C5 runner fixtures: fake caches/encoders, isolated local storage, no weights."""

import json
from pathlib import Path
from types import SimpleNamespace
import zipfile

import pytest

from app.search import snapshot_run as runner
from backend.tests.unit.test_issue218_inputs import package
from backend.tests.unit.test_snapshot_index import inputs, FixtureEncoder, prep


class QueryEncoder(FixtureEncoder):
    def encode_text(self, query):
        self.calls.append(("query", query))
        return [1.0] + [0.0] * (self.dimension - 1)


@pytest.fixture
def plan_files(inputs, tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    for name in inputs.config["module_sha256"]:
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((prep.ROOT / name).read_bytes())
    cache = tmp_path / "cache"
    for profile, (model, revision, *_rest) in runner.index.PROFILES.items():
        snapshot = cache / ("models--" + model.replace("/", "--")) / "snapshots" / revision
        snapshot.mkdir(parents=True)
        names = ["config.json", "tokenizer_config.json", "special_tokens_map.json"]
        names += (["preprocessor_config.json", "vocab.json", "merges.txt", "pytorch_model.bin"]
                  if profile == "clip" else ["tokenizer.json", "model.safetensors"])
        for name in names:
            (snapshot / name).write_bytes(b"fixture cache bytes; not real model weights")
    monkeypatch.setattr(runner, "source_hashes", lambda path: {"fixture.py": "b" * 64})
    monkeypatch.setattr(runner, "package_inventory", lambda path: {"fixture": "1"})
    monkeypatch.setattr(runner, "resource_state", lambda: {
        "physical_total_bytes": 16 * 1024**3, "physical_available_bytes": 8 * 1024**3,
        "process_peak_rss_bytes": 1024**2})
    monkeypatch.setattr(runner.shutil, "disk_usage", lambda path: SimpleNamespace(free=4 * 1024**3))
    output = repo / "data/processed/issue218/build-01"
    plan = runner.create_plan(repo, inputs.root, inputs.config_sha256, cache, output, "a" * 40)
    path = tmp_path / "plan.json"
    runner.index.write_json(path, plan)
    plan_hash = runner.file_hash(path)
    auth = {"schema_version": "issue218-run-authorization-v1", "plan_sha256": plan_hash,
            "approved_by": "LLC536", "single_run": True, "assignment_reference": "fixture only; no real assignment",
            "scope": "one C5 CLIP/E5 build and seven smoke searches"}
    auth_path = tmp_path / "fixture-authorization.json"
    runner.index.write_json(auth_path, auth)
    return path, plan_hash, auth_path, runner.file_hash(auth_path), plan


def test_plan_and_preflight_never_construct_encoder_or_qdrant_client(plan_files, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("No model/client construction in plan or preflight")

    monkeypatch.setattr(runner, "load_encoder", forbidden)
    monkeypatch.setattr(runner.index, "QdrantClient", forbidden)
    path, pin, _, _, plan = plan_files
    report, actual = runner.preflight(path, pin)
    assert report["status"] == "ready_for_explicit_assignment" and report["model_calls"] == 0
    assert actual == plan and plan["run_authorization"] is None
    assert not Path(plan["run_output"]).exists()
    assert plan["execution"] == {"models_loaded": False, "clients_opened": False, "benchmark_executed": False}


@pytest.mark.parametrize("change", ["cache", "source", "package", "reference"])
def test_preflight_detects_inventory_drift_without_execution(plan_files, monkeypatch, change):
    path, pin, _, _, plan = plan_files
    if change == "cache":
        snapshot = Path(plan["cache"]["e5"]["snapshot"])
        (snapshot / "model.safetensors").write_bytes(b"changed fixture cache")
    elif change == "source":
        monkeypatch.setattr(runner, "source_hashes", lambda repo: {"fixture.py": "c" * 64})
    elif change == "package":
        monkeypatch.setattr(runner, "package_inventory", lambda repo: {"fixture": "2"})
    else:
        monkeypatch.setattr(runner, "protected_hashes", lambda repo: {"frozen.json": "c" * 64})
    with pytest.raises(ValueError, match="plan_inventory_changed"):
        runner.preflight(path, pin)
    assert not Path(plan["run_output"]).exists()


def test_missing_cache_and_wrong_external_hash_fail_closed(plan_files):
    path, pin, _, _, plan = plan_files
    with pytest.raises(ValueError, match="plan_hash_mismatch"):
        runner.preflight(path, "0" * 64)
    (Path(plan["cache"]["clip"]["snapshot"]) / "pytorch_model.bin").unlink()
    with pytest.raises(ValueError, match="cache_missing"):
        runner.preflight(path, pin)


def test_authorization_and_explicit_flag_are_separate_from_plan(plan_files):
    path, pin, auth, auth_pin, plan = plan_files
    with pytest.raises(ValueError, match="explicit_run_flag_required"):
        runner.run(path, pin, auth, auth_pin)
    with pytest.raises(ValueError, match="authorization_hash_mismatch"):
        runner.run(path, pin, auth, "0" * 64, execute=True)
    value = json.loads(auth.read_bytes())
    value["approved_by"] = None
    auth.write_bytes(runner.index.json_bytes(value))
    with pytest.raises(ValueError, match="explicit_assignment_required"):
        runner.run(path, pin, auth, runner.file_hash(auth), execute=True)
    assert not Path(plan["run_output"]).exists()


def fixture_run(plan_files, monkeypatch, *, fail=False):
    path, pin, auth, auth_pin, plan = plan_files
    encoders = []

    def construct(profile):
        encoder = QueryEncoder(profile, error=fail)
        encoders.append((profile, encoder))
        return encoder

    monkeypatch.setattr(runner, "require_fresh_process", lambda: None)
    monkeypatch.setattr(runner, "initialize_torch", lambda: None)
    monkeypatch.setattr(runner, "load_encoder", construct)
    # Env overrides are process-local in production and automatically restored by this fixture.
    for name in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "TOKENIZERS_PARALLELISM", "HF_HUB_CACHE",
                 "HUGGINGFACE_HUB_CACHE", "TRANSFORMERS_CACHE"):
        monkeypatch.setenv(name, "fixture-before-run")
    report = runner.run(path, pin, auth, auth_pin, execute=True)
    return report, encoders, Path(plan["run_output"])


def test_complete_fixture_run_has_exact_encodes_seven_searches_and_checked_handoff(plan_files, monkeypatch):
    report, encoders, output = fixture_run(plan_files, monkeypatch)
    assert report["status"] == "complete"
    assert [profile for profile, _ in encoders] == ["clip", "e5"]
    assert report["used"] == {"clip_asset_images": 2, "e5_asset_passages": 2,
                             "clip_text_smoke_encodes": 3, "e5_text_smoke_encodes": 3,
                             "clip_image_smoke_encodes": 1, "smoke_search_attempts": 7}
    assert len(report["smoke"]) == 7
    assert all(row["status"] in {"success", "valid_empty"} for row in report["smoke"])
    assert all(not row["hits"] for row in report["smoke"] if row["case_id"] == "empty-filter")
    assert all(report[name] for name in ("references_preserved", "sources_preserved", "cache_preserved", "inputs_preserved", "agreement_preserved"))
    assert report["handoff_zip_sha256"] == runner.file_hash(output / "handoff.zip")
    with zipfile.ZipFile(output / "handoff.zip") as package:
        names = package.namelist()
        assert not any("private-copies" in name or "/idempotency/" in name or name.endswith(".lock") for name in names)
        assert "clip/index-manifest.json" in names and "e5/index-manifest.json" in names
        for line in package.read("CHECKSUMS.sha256").decode().splitlines():
            expected, name = line.split("  ", 1)
            assert runner.index.digest(package.read(name)) == expected
        assert package.read("run-summary.json") == (output / "run-summary.json").read_bytes()
    # Same plan/output cannot consume the assignment a second time.
    path, pin, auth, auth_pin, _ = plan_files
    with pytest.raises(ValueError, match="output_must_be_new"):
        runner.run(path, pin, auth, auth_pin, execute=True)
    assert len(encoders) == 2


def test_failed_encoder_keeps_partial_receipts_without_retry_or_second_profile(plan_files, monkeypatch):
    report, encoders, output = fixture_run(plan_files, monkeypatch, fail=True)
    assert report["status"] == "partial" and report["error_type"] == "RuntimeError"
    assert [profile for profile, _ in encoders] == ["clip"]
    assert len(encoders[0][1].calls) == 1
    assert report["used"]["clip_asset_images"] == 2 and report["used"]["e5_asset_passages"] == 0
    assert (output / "clip/failure.json").is_file() and (output / "authorization-used.json").is_file()
    assert not (output / "handoff.zip").exists() and not (output / "clip/index-manifest.json").exists()


def test_packaging_failure_is_partial_not_complete(plan_files, monkeypatch):
    def fail(*args):
        raise OSError("fixture packaging failure")

    monkeypatch.setattr(runner, "package_handoff", fail)
    report, _, output = fixture_run(plan_files, monkeypatch)
    assert report["status"] == "partial" and report["error_code"] == "handoff_packaging_failed"
    assert json.loads((output / "run-summary.json").read_bytes())["status"] == "partial"


def test_smoke_failure_keeps_success_and_error_observations(plan_files, monkeypatch):
    original = QueryEncoder.encode_text

    def fail_on_lamp(self, query):
        if query == "table lamp":
            raise RuntimeError("fixture smoke error")
        return original(self, query)

    monkeypatch.setattr(QueryEncoder, "encode_text", fail_on_lamp)
    report, encoders, output = fixture_run(plan_files, monkeypatch)
    assert report["status"] == "partial"
    assert report["profiles"]["clip"]["status"] == "built_smoke_pending"
    assert [row["status"] for row in report["smoke"]] == ["success", "error"]
    assert report["used"]["clip_text_smoke_encodes"] == 2
    assert report["used"]["smoke_search_attempts"] == 2
    assert len(encoders) == 1 and (output / "clip/index-manifest.json").exists()
    assert not (output / "handoff.zip").exists()


def test_encode_budget_and_wall_guard_block_before_attempt(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "resource_state", lambda: {"process_peak_rss_bytes": 0})
    limits = {**dict.fromkeys(runner.ENCODE_KEYS, 1), "max_wall_seconds": 60, "max_process_rss_bytes": 100}
    budget = runner.Budget(limits, tmp_path / "journal.jsonl")
    encoder = runner.CountedEncoder(QueryEncoder("e5"), "e5", budget)
    encoder.encode_text("first")
    with pytest.raises(ValueError, match="encode_or_search_budget_exceeded"):
        encoder.encode_text("second")
    assert len(encoder.encoder.calls) == 1 and budget.used["e5_text_smoke_encodes"] == 1
    monkeypatch.setattr(runner.time, "monotonic", lambda: budget.started + 61)
    with pytest.raises(ValueError, match="wall_budget_exceeded"):
        budget.consume("smoke_search_attempts", 1)
    assert budget.used["smoke_search_attempts"] == 0


def test_rss_guard_blocks_before_attempt(tmp_path, monkeypatch):
    limits = {**dict.fromkeys(runner.ENCODE_KEYS, 1), "max_wall_seconds": 60, "max_process_rss_bytes": 100}
    budget = runner.Budget(limits, tmp_path / "journal.jsonl")
    monkeypatch.setattr(runner, "resource_state", lambda: {"process_peak_rss_bytes": 101})
    with pytest.raises(ValueError, match="rss_budget_exceeded"):
        budget.consume("clip_asset_images", 1)
    assert not (tmp_path / "journal.jsonl").exists()


def test_resource_inventory_reads_system_counters():
    state = runner.resource_state()
    assert state["physical_total_bytes"] > 0
    assert state["physical_available_bytes"] >= 0
    assert state["process_peak_rss_bytes"] > 0


def test_cli_missing_run_flag_fails_before_preflight(plan_files, monkeypatch, capsys):
    import importlib.util
    spec = importlib.util.spec_from_file_location("issue218_cli", prep.ROOT / "scripts/run_issue218_indexes.py")
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    path, pin, auth, auth_pin, plan = plan_files

    def forbidden(*args, **kwargs):
        raise AssertionError("Run gate must reject before preflight or models")

    monkeypatch.setattr(runner, "preflight", forbidden)
    assert cli.main(["run", "--plan", str(path), "--expected-plan-sha256", pin,
                     "--authorization", str(auth), "--expected-authorization-sha256", auth_pin]) == 2
    assert "explicit_run_flag_required" in capsys.readouterr().err
    assert not Path(plan["run_output"]).exists()


@pytest.fixture
def partial_clip_run(plan_files, monkeypatch):
    """Simulate the observed v1 audit error after vectors persisted; fake encoder only."""
    original_replay = runner.index.replay_idempotency

    def old_audit_error(*args, **kwargs):
        raise ValueError("idempotency_changed")

    monkeypatch.setattr(runner.index, "replay_idempotency", old_audit_error)
    try:
        report, encoders, root = fixture_run(plan_files, monkeypatch)
    finally:
        monkeypatch.setattr(runner.index, "replay_idempotency", original_replay)
    assert report["status"] == "partial" and report["used"]["clip_asset_images"] == 2
    assert len(encoders) == 1 and not (root / "clip/index-manifest.json").exists()
    return root


@pytest.fixture
def recovery_files(plan_files, partial_clip_run, inputs, tmp_path):
    initial = plan_files[4]
    root = partial_clip_run
    output = Path(initial["repo"]) / "data/processed/issue218/recovery-01"
    plan = runner.create_plan(initial["repo"], inputs.root, inputs.config_sha256, initial["cache_root"],
        output, "c" * 40, reuse_clip_run=root,
        expected_origin_summary_sha256=runner.file_hash(root / "run-summary.json"))
    path = tmp_path / "recovery-plan.json"
    runner.index.write_json(path, plan)
    pin = runner.file_hash(path)
    authorization = {"schema_version": "issue218-run-authorization-v1", "plan_sha256": pin,
                     "approved_by": "LLC536", "single_run": True,
                     "assignment_reference": "fixture recovery only; not a real model assignment",
                     "scope": runner.RECOVERY_SCOPE}
    auth = tmp_path / "fixture-recovery-authorization.json"
    runner.index.write_json(auth, authorization)
    return path, pin, auth, runner.file_hash(auth), plan


def test_recovery_plan_debits_existing_encodes_and_elapsed_wall(recovery_files, inputs, monkeypatch):
    path, pin, _, _, plan = recovery_files
    assert plan["budget"]["clip_asset_images"] == 0
    assert plan["budget"]["e5_asset_passages"] == 2
    assert plan["budget"]["max_wall_seconds"] < inputs.config["proposed_budget"]["max_wall_seconds"]
    assert plan["source_sha"] == "c" * 40 and plan["origin"]["source_sha"] == "a" * 40
    assert plan["budget"]["max_wall_seconds"] + plan["origin"]["elapsed_wall_seconds"] <= 3600

    def forbidden(*args, **kwargs):
        raise AssertionError("Recovery plan/preflight must not load models or open Qdrant")

    monkeypatch.setattr(runner, "load_encoder", forbidden)
    monkeypatch.setattr(runner.index, "QdrantClient", forbidden)
    report, _ = runner.preflight(path, pin)
    assert report["status"] == "ready_for_explicit_assignment" and report["model_calls"] == 0


def test_recovery_uses_existing_clip_and_only_encodes_remaining_e5_and_queries(recovery_files, monkeypatch):
    plan = recovery_files[4]
    before = plan["origin"]["files_sha256"]
    report, encoders, output = fixture_run(recovery_files, monkeypatch)
    assert report["status"] == "complete" and report["origin_preserved"] is True
    assert report["used"]["clip_asset_images"] == 0 and report["used"]["e5_asset_passages"] == 2
    assert report["aggregate_used"] == {"clip_asset_images": 2, "e5_asset_passages": 2,
        "clip_text_smoke_encodes": 3, "e5_text_smoke_encodes": 3,
        "clip_image_smoke_encodes": 1, "smoke_search_attempts": 7}
    clip_encoder = dict(encoders)["clip"]
    assert [row for row in clip_encoder.calls if row[0] != "query"] == [(1, 1)]
    receipt = json.loads((output / "clip/build-receipt.json").read_bytes())
    assert receipt["asset_encode_attempts"] == receipt["encoded"] == receipt["upserted_this_run"] == 0
    assert receipt["reused_vectors"] == receipt["origin_asset_encode_attempts"] == 2
    manifest = json.loads((output / "clip/index-manifest.json").read_bytes())
    assert manifest["provenance"]["source_sha"] == "c" * 40
    assert manifest["provenance"]["vector_origin"]["source_sha"] == "a" * 40
    assert report["model_load_attempts"] == {"clip": 1, "e5": 1}
    assert runner.origin_inventory(plan["repo"], runner.index.load_prepared(plan["prepared_root"],
        expected_config_sha256=plan["prepared_config_sha256"]), plan["origin"]["root"],
        plan["origin"]["summary_sha256"])["files_sha256"] == before
    with zipfile.ZipFile(output / "handoff.zip") as package:
        assert runner.index.digest(package.read("origin-evidence/run-summary.json")) == plan["origin"]["summary_sha256"]
        assert "origin-evidence/clip/failure.json" in package.namelist()


@pytest.mark.parametrize("name", ["clip/failure.json", "clip/qdrant/meta.json", "run-summary.json"])
def test_recovery_rejects_changed_original_bytes(recovery_files, name):
    path, pin, _, _, plan = recovery_files
    with (Path(plan["origin"]["root"]) / name).open("ab") as stream:
        stream.write(b" ")
    with pytest.raises(ValueError, match="origin_summary_hash_mismatch|plan_inventory_changed_origin"):
        runner.preflight(path, pin)
    assert not Path(plan["run_output"]).exists()


def test_initial_scope_cannot_authorize_a_recovery(recovery_files):
    path, pin, auth, _, plan = recovery_files
    value = json.loads(auth.read_bytes())
    value["scope"] = runner.INITIAL_SCOPE
    auth.write_bytes(runner.index.json_bytes(value))
    with pytest.raises(ValueError, match="explicit_assignment_required"):
        runner.run(path, pin, auth, runner.file_hash(auth), execute=True)
    assert not Path(plan["run_output"]).exists()


def test_recovery_rejects_bad_origin_summary_pin(plan_files, partial_clip_run, inputs):
    initial = plan_files[4]
    with pytest.raises(ValueError, match="origin_summary_hash_mismatch"):
        runner.create_plan(initial["repo"], inputs.root, inputs.config_sha256, initial["cache_root"],
            Path(initial["repo"]) / "data/processed/issue218/recovery-bad", "c" * 40,
            reuse_clip_run=partial_clip_run, expected_origin_summary_sha256="0" * 64)


def test_recovery_validates_copied_payload_before_model_loading(plan_files, partial_clip_run, inputs, tmp_path, monkeypatch):
    from contextlib import closing
    from uuid import NAMESPACE_URL, uuid5
    initial = plan_files[4]
    root = partial_clip_run
    profile = inputs.config["profiles"]["clip"]
    with closing(runner.index.QdrantClient(path=str(root / "clip/qdrant"))) as client:
        pid = str(uuid5(NAMESPACE_URL, f"ai04/asset/{inputs.records[0]['asset_id']}"))
        client.set_payload(profile["collection"], {"license": "incorrect"}, points=[pid], wait=True)
    plan = runner.create_plan(initial["repo"], inputs.root, inputs.config_sha256, initial["cache_root"],
        Path(initial["repo"]) / "data/processed/issue218/recovery-invalid-payload", "c" * 40,
        reuse_clip_run=root, expected_origin_summary_sha256=runner.file_hash(root / "run-summary.json"))
    path = tmp_path / "invalid-origin-plan.json"
    runner.index.write_json(path, plan)
    pin = runner.file_hash(path)
    auth = tmp_path / "invalid-origin-fixture-auth.json"
    runner.index.write_json(auth, {"schema_version": "issue218-run-authorization-v1", "plan_sha256": pin,
        "approved_by": "LLC536", "single_run": True, "assignment_reference": "fixture only",
        "scope": runner.RECOVERY_SCOPE})

    def forbidden(*args):
        raise AssertionError("Payload validation must fail before model construction")

    monkeypatch.setattr(runner, "load_encoder", forbidden)
    report = runner.run(path, pin, auth, runner.file_hash(auth), execute=True)
    assert report["status"] == "partial" and report["error_code"] == "index_payload_mismatch"
    assert report["used"] == dict.fromkeys(runner.ENCODE_KEYS, 0)
    assert report["model_load_attempts"] == {"clip": 0, "e5": 0}
