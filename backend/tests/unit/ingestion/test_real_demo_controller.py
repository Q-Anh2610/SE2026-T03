"""Ownership, lifecycle and dispatch tests for the #251 one-command controller."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from threading import Event
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[4]
spec = importlib.util.spec_from_file_location("issue251_controller", REPO / "scripts/real_demo_orchestrator.py")
controller = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controller)


def test_source_fingerprint_detects_code_changes_but_excludes_work(tmp_path):
    source = tmp_path / "backend/app/example.py"
    source.parent.mkdir(parents=True)
    source.write_text("source=1")
    work = tmp_path / "work"
    work.mkdir()
    before = controller.source_fingerprint(tmp_path)
    (work / "private.txt").write_text("private fixture")
    assert controller.source_fingerprint(tmp_path) == before
    source.write_text("source=2")
    assert controller.source_fingerprint(tmp_path) != before


def test_controller_lock_blocks_second_handle_then_releases(tmp_path):
    (tmp_path / "controller").mkdir()
    first = controller.acquire_controller_lock(tmp_path)
    try:
        with pytest.raises(controller.ControllerBlocked):
            controller.acquire_controller_lock(tmp_path)
    finally:
        first.close()
    again = controller.acquire_controller_lock(tmp_path)
    again.close()


def test_stop_file_is_restricted_to_owned_attempt(tmp_path):
    attempt = tmp_path / "controller" / ("attempt-" + "a" * 32)
    attempt.mkdir(parents=True)
    stop = attempt / "stop.flag"
    assert controller.validated_stop_file(stop, tmp_path) == stop
    with pytest.raises(controller.ControllerError):
        controller.validated_stop_file(tmp_path / "outside.flag", tmp_path)
    stop.write_text("stop")
    with pytest.raises(controller.ControllerError):
        controller.validated_stop_file(stop, tmp_path)


def test_stop_watcher_calls_only_supplied_callback(tmp_path):
    stop = tmp_path / "stop.flag"
    called = Event()
    done = controller.watch_stop_file(stop, called.set)
    try:
        stop.write_text("stop")
        assert called.wait(3)
    finally:
        done.set()


@pytest.fixture
def owned_pg(tmp_path):
    compose = tmp_path / "compose.json"
    compose.write_text('{"services":{"postgres":{}}}')
    owner = {"run_id": "a" * 32, "compose_sha256": controller.digest(compose)}
    pg = {
        "project": "issue251-" + owner["run_id"], "compose_path": str(compose),
        "container_id": "b" * 64, "image_id": "sha256:" + "c" * 64,
        "port": 18861, "volume": "fixture-volume",
    }
    return owner, pg


def fake_docker(owner, pg, *, wrong_label=False):
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        assert kwargs["shell"] is False
        if command[1] == "context":
            return SimpleNamespace(returncode=0, stdout="npipe:////./pipe/dockerDesktopLinuxEngine")
        if command[1] == "inspect":
            value = [{
                "Image": pg["image_id"],
                "Config": {"Labels": {
                    "com.docker.compose.project": pg["project"],
                    "org.se2026.issue": "251", "org.se2026.run_id": "foreign" if wrong_label else owner["run_id"],
                }},
                "HostConfig": {"PortBindings": {
                    "5432/tcp": [{"HostIp": "127.0.0.1", "HostPort": str(pg["port"])}]
                }},
                "Mounts": [{"Type": "volume", "Name": pg["volume"], "Destination": "/var/lib/postgresql/data"}],
            }]
            return SimpleNamespace(returncode=0, stdout=json.dumps(value))
        return SimpleNamespace(returncode=0, stdout="")
    return run, calls


def test_stop_owned_postgres_preserves_volume_and_never_uses_down(owned_pg):
    owner, pg = owned_pg
    runner, calls = fake_docker(owner, pg)
    result = controller.stop_owned_postgres(owner, pg, runner=runner)
    assert result["volume_preserved"] is True
    assert any("stop" in c for c in calls)
    assert not any("down" in c or "rm" in c for c in calls)


def test_foreign_container_is_never_stopped(owned_pg):
    owner, pg = owned_pg
    runner, calls = fake_docker(owner, pg, wrong_label=True)
    with pytest.raises(controller.ControllerError):
        controller.stop_owned_postgres(owner, pg, runner=runner)
    assert not any("stop" in c for c in calls)


def test_changed_compose_is_rejected_before_docker_operation(owned_pg):
    owner, pg = owned_pg
    Path(pg["compose_path"]).write_text("changed")
    runner, calls = fake_docker(owner, pg)
    with pytest.raises(controller.ControllerError):
        controller.stop_owned_postgres(owner, pg, runner=runner)
    assert calls == []


def test_cleanup_only_operates_on_supplied_live_handles(tmp_path):
    stop = tmp_path / "stop.flag"
    class Child:
        def __init__(self, pid):
            self.pid = pid
            self.terminated = False
        def wait(self, timeout):
            assert stop.exists()
            return 0
        def terminate(self):
            self.terminated = True
    first, second = Child(1), Child(2)
    result = controller.cleanup_children([("backend", first), ("frontend", second)], stop)
    assert [x["launcher_pid"] for x in result] == [2, 1]
    assert not first.terminated and not second.terminated


def test_cleanup_does_not_claim_service_stopped_by_terminating_launcher(tmp_path):
    class Child:
        pid = 3
        terminated = False
        def wait(self, timeout):
            if not self.terminated:
                raise subprocess.TimeoutExpired("fixture", timeout)
            return 0
        def terminate(self):
            self.terminated = True
    child = Child()
    result = controller.cleanup_children([("backend", child)], tmp_path / "stop.flag")
    assert not child.terminated
    assert result[0]["status"] == "stop_unconfirmed"


def test_resume_rejects_changed_config(tmp_path):
    output = tmp_path / "output"
    output.mkdir()
    inputs = output / "inputs-receipt.json"
    inputs.write_text(json.dumps({"run_id": "fixture"}))
    config = tmp_path / "config.json"
    config.write_text("{}")
    owner = {
        "schema_version": "issue251-controller-v1", "run_id": "fixture",
        "output_root": str(output), "config_sha256": controller.digest(config),
        "input_receipt_sha256": controller.digest(inputs), "source_fingerprint": "source-fixture",
    }
    controller.validate_owner(owner, config, output, "source-fixture")
    config.write_text('{"changed":true}')
    with pytest.raises(controller.ControllerError):
        controller.validate_owner(owner, config, output, "source-fixture")


@pytest.mark.parametrize("resume", [False, True])
def test_default_cli_dispatches_full_setup(tmp_path, monkeypatch, capsys, resume):
    spec = importlib.util.spec_from_file_location("issue251_setup_controller_cli", REPO / "scripts/setup_real_demo.py")
    setup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(setup)
    config = tmp_path / "config.json"
    config.write_text("{}")
    calls = []
    def fake(value, path, *, resume=False):
        calls.append((value, path, resume))
        return {"status": "demo_stopped", "exit_code": 0}
    monkeypatch.setitem(sys.modules, "real_demo_orchestrator", SimpleNamespace(run_setup=fake))
    args = ["--config", str(config)] + (["--resume"] if resume else [])
    assert setup.main(args) == 0
    assert calls == [({}, config, resume)]
    assert json.loads(capsys.readouterr().out)["status"] == "demo_stopped"


def test_resume_cannot_be_combined_with_component_mode(tmp_path):
    spec = importlib.util.spec_from_file_location("issue251_setup_controller_mode", REPO / "scripts/setup_real_demo.py")
    setup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(setup)
    with pytest.raises(SystemExit) as error:
        setup.main(["--config", str(tmp_path / "unused.json"), "--preflight", "--resume"])
    assert error.value.code == 2



@pytest.fixture
def pipeline_case(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    root.mkdir()
    output = root / "data/processed/run"
    source = root / "input.zip"
    source.write_bytes(b"fixture")
    index = root / "source-index"
    index.mkdir()
    config = {
        "output_root": str(output), "snapshot": "home-interior-1000-v1",
        "inputs": {"snapshot_zip": str(source), "index_package_root": str(index)},
        "ports": {"postgres": 18861, "backend": 18862, "frontend": 18863},
    }
    config_path = root / "config.json"
    config_path.write_text(json.dumps(config))
    run_id = "a" * 32
    controls = SimpleNamespace(ui_pass=True, launched=[], stopped=[], restarts=0)

    def prepare(_):
        output.mkdir(parents=True)
        controller.save(output / "inputs-receipt.json", {"run_id": run_id})
        return {"status": "inputs_prepared"}

    def pg_start(_):
        stage = output / "postgres"
        stage.mkdir()
        compose = stage / "compose.json"
        compose.write_text("{}")
        pg = {"status": "postgres_started", "project": "issue251-" + run_id,
              "compose_path": str(compose), "port": 18861}
        controller.save(stage / "postgres-start.json", pg)
        return pg

    def load(_, *, verify_only=False):
        if verify_only:
            return {"status": "database_verified_read_only"}
        stage = output / "database"
        stage.mkdir()
        value = {"status": "database_loaded", "rerun_identical_except_updated_at": True}
        controller.save(stage / "database-load.json", value)
        return value

    def runtime(_):
        (output / "runtime").mkdir()
        controller.save(output / "runtime/runtime.json", {"status": "runtime_prepared"})
        return {"status": "runtime_prepared"}

    def frontend(_):
        (output / "frontend").mkdir()
        controller.save(output / "frontend/frontend-build.json", {"status": "frontend_built"})
        return {"status": "frontend_built"}

    audit = SimpleNamespace(
        preflight=lambda _: {"status": "preflight_passed"},
        prepare_inputs=prepare,
        load_prepared_output=lambda _: (output, {"run_id": run_id}),
        start_postgres=pg_start, load_database=load, prepare_runtime=runtime,
        verify_package_files=lambda *a, **k: {"status": "package_checksums_passed"},
        file_sha256=controller.digest,
        PINNED_ARTIFACT_HASHES={"snapshot_zip": controller.digest(source)},
        INDEX_CHECKSUMS_SHA256="fixture",
        check_host_environment=lambda *a, **k: {"status": "host_checks_passed"},
        check_model_cache=lambda *a, **k: {"status": "offline_model_probe_passed"},
    )
    monkeypatch.setitem(sys.modules, "setup_real_demo", audit)
    monkeypatch.setitem(sys.modules, "run_real_demo_frontend", SimpleNamespace(build_frontend=frontend))
    monkeypatch.setitem(sys.modules, "smoke_real_demo_backend",
                        SimpleNamespace(run=lambda *a: {"status": "backend_smoke_passed"}))
    monkeypatch.setattr(controller, "ROOT", root)

    class Child:
        def __init__(self, role):
            self.pid = len(controls.launched) + 100
            self.role = role
            controls.launched.append(role)
        def poll(self):
            return None
        def wait(self, timeout):
            controls.stopped.append(self.role)
            return 0
        def terminate(self):
            pytest.fail("Graceful fixture stop should not force termination.")

    monkeypatch.setattr(controller, "launch", lambda role, *args: Child(role))

    def ready(process, *args):
        path = root / (process.role + "-fixture.json")
        controller.save(path, {"pid": process.pid, "run_id": run_id, "status": "fixture_ready"})
        return path
    monkeypatch.setattr(controller, "wait_ready", ready)

    def command(args, log, **kwargs):
        if any(str(x).endswith("prepare_real_demo_ui_e2e.py") for x in args):
            ui = root / "work" / ("ui-fixture-" + str(len(controls.launched)))
            ui.mkdir(exist_ok=True)
            return SimpleNamespace(returncode=0, stdout=json.dumps({
                "status": "ui_input_prepared", "input": str(ui / "suite-input.json"), "evidence": str(ui)
            }))
        ui = Path(kwargs["env"]["E2E_REAL_DEMO_INPUT"]).parent
        controller.save(ui / "playwright-results.json", {
            "stats": {"expected": 6 if controls.ui_pass else 0, "unexpected": 0 if controls.ui_pass else 1,
                      "skipped": 0, "flaky": 0}, "errors": [],
        })
        return SimpleNamespace(returncode=0 if controls.ui_pass else 1, stdout="")
    monkeypatch.setattr(controller, "run_command", command)
    monkeypatch.setattr(controller, "stop_owned_postgres",
                        lambda *args: {"status": "stopped", "volume_preserved": True})

    def restart(*args):
        controls.restarts += 1
    monkeypatch.setattr(controller, "restart_owned_postgres", restart)
    def stop_after_ready(_):
        raise KeyboardInterrupt
    monkeypatch.setattr(controller, "hold_services", stop_after_ready)
    return config, config_path, output, controls


def test_full_pipeline_writes_ready_only_after_both_smokes_and_preserves_volume(pipeline_case):
    config, path, output, controls = pipeline_case
    result = controller.run_setup(config, path)
    assert result["status"] == "demo_stopped"
    assert result["exit_code"] == 0
    ready = controller.read_json(result["ready_report"])
    assert ready["demo_ready"] is True
    assert ready["ui_e2e_passed"] == 6
    assert ready["evaluation_gate_open"] is False
    assert controls.launched == ["backend", "frontend"]
    assert controls.stopped == ["frontend", "backend"]
    assert result["postgres_cleanup"]["volume_preserved"] is True
    assert (output / "inputs-receipt.json").exists()


def test_ui_failure_prevents_ready_and_stops_only_owned_services(pipeline_case):
    config, path, output, controls = pipeline_case
    controls.ui_pass = False
    result = controller.run_setup(config, path)
    assert result["status"] == "setup_failed"
    assert result["exit_code"] == 1
    assert result["demo_ready"] is False
    assert not (Path(result["evidence"]) / "ready-summary.json").exists()
    assert controls.stopped == ["frontend", "backend"]
    assert (output / "inputs-receipt.json").exists()


def test_stopped_complete_pipeline_resumes_without_reloading_database(pipeline_case):
    config, path, output, controls = pipeline_case
    first = controller.run_setup(config, path)
    load_before = (output / "database/database-load.json").read_bytes()
    resumed = controller.run_setup(config, path, resume=True)
    assert first["status"] == resumed["status"] == "demo_stopped"
    assert resumed["exit_code"] == 0
    assert controls.restarts == 1
    assert (output / "database/database-load.json").read_bytes() == load_before
    assert controller.read_json(resumed["ready_report"])["ui_e2e_passed"] == 6



def launch_receipt_fixture(tmp_path):
    token = "a" * 32
    process = SimpleNamespace(
        pid=111, controller_token=token,
        controller_stop_file=str(tmp_path / "controller-stop.flag"),
    )
    config = {"ports": {"backend": 18862, "frontend": 18863}}
    receipt = {
        "pid": 222, "run_id": "run-fixture", "status": "backend_startup_verified",
        "controller_token": token, "controller_stop_file": process.controller_stop_file,
        "host": "127.0.0.1", "port": 18862,
    }
    return process, config, receipt


def test_receipt_accepts_different_venv_service_pid_with_matching_launch_token(tmp_path):
    process, config, receipt = launch_receipt_fixture(tmp_path)
    assert process.pid != receipt["pid"]
    assert controller.receipt_matches_launch(receipt, process, config, "backend", "run-fixture")


@pytest.mark.parametrize("damage", ["token", "stop_file", "port", "run_id"])
def test_receipt_rejects_stale_or_foreign_launch_even_if_launcher_pid_matches(tmp_path, damage):
    process, config, receipt = launch_receipt_fixture(tmp_path)
    receipt["pid"] = process.pid
    key, value = {
        "token": ("controller_token", "b" * 32),
        "stop_file": ("controller_stop_file", str(tmp_path / "foreign.flag")),
        "port": ("port", 18899),
        "run_id": ("run_id", "foreign-run"),
    }[damage]
    receipt[key] = value
    assert not controller.receipt_matches_launch(receipt, process, config, "backend", "run-fixture")


def test_wait_ready_uses_token_receipt_instead_of_launcher_pid(tmp_path, monkeypatch):
    process, config, receipt = launch_receipt_fixture(tmp_path)
    process.poll = lambda: None
    (tmp_path / "runtime").mkdir()
    controller.save(tmp_path / "inputs-receipt.json", {"run_id": "run-fixture"})
    path = tmp_path / "runtime/backend-attempt-fixture.json"
    controller.save(path, receipt)

    class Client:
        def __init__(self, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def get(self, url):
            assert url == "http://127.0.0.1:18862/healthz"
            return SimpleNamespace(status_code=200, json=lambda: {"status": "ok"})
    import httpx
    monkeypatch.setattr(httpx, "Client", Client)
    assert controller.wait_ready(process, config, tmp_path, "backend", timeout=1) == path
    assert process.service_receipt == path


def test_real_python_subprocess_identity_is_accepted_with_its_launch_token(tmp_path):
    token = "a" * 32
    code = "import json,os,sys;print(json.dumps({'pid':os.getpid(),'token':sys.argv[1]}))"
    child = subprocess.Popen(
        [sys.executable, "-c", code, token],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        creationflags=controller.hidden_flags(),
    )
    stdout, stderr = child.communicate(timeout=20)
    assert child.returncode == 0, stderr
    actual = json.loads(stdout)
    process, config, receipt = launch_receipt_fixture(tmp_path)
    process.pid = child.pid
    receipt.update(pid=actual["pid"], controller_token=actual["token"])
    assert controller.receipt_matches_launch(receipt, process, config, "backend", "run-fixture")


def test_unconfirmed_service_shutdown_does_not_stop_its_postgres(pipeline_case, monkeypatch):
    config, path, output, controls = pipeline_case
    monkeypatch.setattr(controller, "cleanup_children",
                        lambda *args: [{"role": "backend", "status": "stop_unconfirmed"}])
    def forbidden(*args):
        pytest.fail("Do not stop PostgreSQL while service shutdown is unconfirmed.")
    monkeypatch.setattr(controller, "stop_owned_postgres", forbidden)
    result = controller.run_setup(config, path)
    assert result["status"] == "stop_incomplete"
    assert result["exit_code"] == 1
    assert result["postgres_cleanup"]["status"] == "not_stopped"
    assert result["postgres_cleanup"]["volume_preserved"] is True
