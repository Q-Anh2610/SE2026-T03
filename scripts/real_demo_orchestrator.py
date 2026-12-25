"""Own the #251 setup lifecycle; no Git commands, fallback mocks or volume deletion."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from threading import Event, Thread
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


class ControllerError(ValueError):
    pass


class ControllerBlocked(ControllerError):
    pass


def require(condition, message):
    if not condition:
        raise ControllerError(message)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def source_fingerprint(root):
    paths = set()
    for relative in ("backend/app", "backend/alembic", "frontend/src", "frontend/public"):
        directory = root / relative
        if directory.exists():
            paths.update(p for p in directory.rglob("*") if p.is_file()
                         and "__pycache__" not in p.parts and p.suffix != ".pyc")
    for pattern in (
        "scripts/*real_demo*.py", "scripts/prepare_issue201_db.py", "backend/requirements*.txt",
        "frontend/package*.json", "frontend/tsconfig.json", "frontend/vite.config.ts",
        "frontend/index.html", "frontend/playwright.real-demo.config.ts", "frontend/tests/real-demo/*.ts",
    ):
        paths.update(p for p in root.glob(pattern) if p.is_file())
    values = {p.relative_to(root).as_posix(): digest(p) for p in sorted(paths)}
    return sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def acquire_controller_lock(output):
    path = Path(output) / "controller" / "controller.lock"
    stream = path.open("a+b")
    try:
        stream.seek(0, 2)
        if stream.tell() == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return stream
    except OSError:
        stream.close()
        raise ControllerBlocked("Another controller owns this output; do not resume it concurrently.") from None


def validated_stop_file(path, output):
    if path is None:
        return None
    path, controller = Path(path).resolve(), (Path(output) / "controller").resolve()
    require(path.name == "stop.flag" and path.parent.parent == controller
            and re.fullmatch(r"attempt-[0-9a-f]{32}", path.parent.name),
            "Stop file must belong to this output's controller attempt.")
    require(not path.exists(), "Controller attempt has already requested stop.")
    return path


def watch_stop_file(path, callback):
    done = Event()
    if path is None:
        return done
    def watch():
        while not done.wait(0.5):
            if path.exists():
                callback()
                return
    Thread(target=watch, daemon=True).start()
    return done


def hidden_flags():
    return subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def run_command(command, log, *, env=None, timeout=900):
    completed = subprocess.run(
        command, cwd=ROOT, env=env, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout, shell=False,
        creationflags=hidden_flags(),
    )
    Path(log).write_text((completed.stdout or "") + "\n" + (completed.stderr or ""), encoding="utf-8")
    return completed


def inspect_owned_postgres(owner, pg, *, runner=None):
    if runner is None:
        runner = subprocess.run
    require(pg["project"] == "issue251-" + owner["run_id"], "PostgreSQL project ownership mismatch.")
    require(digest(pg["compose_path"]) == owner["compose_sha256"], "Owned Compose file changed.")
    context = runner(["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
                     capture_output=True, text=True, timeout=30, shell=False)
    require(context.returncode == 0 and context.stdout.strip().startswith(("npipe://", "unix://")),
            "Local Docker context unavailable; no resource operation performed.")
    response = runner(["docker", "inspect", pg["container_id"]],
                      capture_output=True, text=True, timeout=30, shell=False)
    require(response.returncode == 0, "Owned PostgreSQL container is unavailable.")
    values = json.loads(response.stdout)
    require(isinstance(values, list) and len(values) == 1, "Unexpected container inspection.")
    item = values[0]
    labels = item.get("Config", {}).get("Labels", {})
    require(
        item.get("Image") == pg["image_id"]
        and labels.get("com.docker.compose.project") == pg["project"]
        and labels.get("org.se2026.issue") == "251"
        and labels.get("org.se2026.run_id") == owner["run_id"]
        and item.get("HostConfig", {}).get("PortBindings", {}).get("5432/tcp")
            == [{"HostIp": "127.0.0.1", "HostPort": str(pg["port"])}]
        and any(m.get("Type") == "volume" and m.get("Name") == pg["volume"]
                and m.get("Destination") == "/var/lib/postgresql/data" for m in item.get("Mounts", [])),
        "Container/image/port/volume ownership mismatch; no resource operation performed.",
    )
    return item


def restart_owned_postgres(owner, pg, evidence):
    item = inspect_owned_postgres(owner, pg)
    require(item.get("State", {}).get("Status") in {"exited", "created"},
            "Owned PostgreSQL must be stopped before resume.")
    command = ["docker", "compose", "-p", pg["project"], "-f", pg["compose_path"],
               "up", "--wait", "--wait-timeout", "90", "--pull", "never",
               "--no-build", "--no-recreate", "postgres"]
    result = run_command(command, evidence / "postgres-resume.log", timeout=150)
    require(result.returncode == 0, "Owned PostgreSQL restart failed; inspect resume log.")
    item = inspect_owned_postgres(owner, pg)
    require(item.get("State", {}).get("Status") == "running"
            and item.get("State", {}).get("Health", {}).get("Status") == "healthy",
            "Resumed PostgreSQL is not healthy.")


def stop_owned_postgres(owner, pg, *, runner=None):
    if runner is None:
        runner = subprocess.run
    inspect_owned_postgres(owner, pg, runner=runner)
    response = runner(
        ["docker", "compose", "-p", pg["project"], "-f", pg["compose_path"],
         "stop", "--timeout", "10", "postgres"],
        capture_output=True, text=True, timeout=45, shell=False,
    )
    require(response.returncode == 0, "Owned PostgreSQL stop failed.")
    return {"status": "stopped", "volume_preserved": True, "project": pg["project"]}


def launch(role, script, config_path, stop_file, evidence):
    token = uuid4().hex
    args = [sys.executable, str(ROOT / "scripts" / script), "--config", str(config_path),
            "--stop-file", str(stop_file), "--controller-token", token]
    if role == "frontend":
        args.append("--serve")
    env = os.environ.copy()
    env.update({"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
    with (evidence / (role + ".log")).open("xb") as stream:
        process = subprocess.Popen(
            args, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
            stdout=stream, stderr=subprocess.STDOUT, shell=False,
            creationflags=hidden_flags(), start_new_session=os.name != "nt",
        )
    process.controller_token = token
    process.controller_stop_file = str(stop_file.resolve())
    return process


def receipt_matches_launch(value, process, config, role, run_id):
    token = getattr(process, "controller_token", None)
    wanted = "backend_startup_verified" if role == "backend" else "frontend_serving"
    endpoint_matches = (
        value.get("host") == "127.0.0.1" and value.get("port") == config["ports"]["backend"]
        if role == "backend"
        else value.get("origin") == f"http://127.0.0.1:{config['ports']['frontend']}"
    )
    return (
        isinstance(token, str) and re.fullmatch(r"[0-9a-f]{32}", token) is not None
        and value.get("controller_token") == token
        and value.get("controller_stop_file") == getattr(process, "controller_stop_file", None)
        and value.get("run_id") == run_id and value.get("status") == wanted
        and type(value.get("pid")) is int and value["pid"] > 0
        and endpoint_matches
    )


def wait_ready(process, config, output, role, *, timeout=180):
    import httpx
    port = config["ports"][role]
    route = "/healthz" if role == "backend" else "/ui-healthz"
    directory = output / ("runtime" if role == "backend" else "frontend")
    run_id = read_json(output / "inputs-receipt.json")["run_id"]
    deadline = time.monotonic() + timeout
    reason = "matching startup receipt not observed"
    with httpx.Client(trust_env=False, follow_redirects=False, timeout=3) as client:
        while time.monotonic() < deadline:
            require(process.poll() is None, role + " exited before readiness; inspect its log.")
            for path in directory.glob(role + "-attempt-*.json"):
                try:
                    value = read_json(path)
                    if not receipt_matches_launch(value, process, config, role, run_id):
                        continue
                    reason = "matching receipt observed; waiting for loopback health"
                    response = client.get(f"http://127.0.0.1:{port}" + route)
                    if response.status_code == 200 and response.json() == {"status": "ok"}:
                        process.service_receipt = path
                        return path
                except (OSError, ValueError, httpx.HTTPError):
                    continue
            time.sleep(0.5)
    raise ControllerError(role + " readiness timeout: " + reason + "; inspect its log.")


def cleanup_children(processes, stop_file):
    result = []
    if stop_file is not None:
        stop_file.write_text("stop\n", encoding="ascii")
    for role, process in reversed(processes):
        try:
            process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            # A Windows venv launcher PID may differ from the actual service PID.
            # Do not terminate a launcher and claim that its service has stopped.
            result.append({"role": role, "status": "stop_unconfirmed", "launcher_pid": process.pid})
            continue
        receipt = getattr(process, "service_receipt", None)
        if receipt is not None:
            try:
                final = read_json(receipt)
                confirmed = (
                    final.get("controller_token") == process.controller_token
                    and final.get("status") in {role + "_stopped", role + "_failed"}
                    and final.get("completed_at_utc") is not None
                )
            except (OSError, ValueError):
                confirmed = False
            if not confirmed:
                result.append({"role": role, "status": "stop_unconfirmed", "launcher_pid": process.pid})
                continue
        result.append({"role": role, "status": "stopped", "forced": False, "launcher_pid": process.pid})
    return result


def validate_owner(owner, config_path, output, fingerprint):
    inputs = read_json(output / "inputs-receipt.json")
    require(owner.get("schema_version") == "issue251-controller-v1"
            and owner.get("run_id") == inputs["run_id"]
            and owner.get("output_root") == str(output)
            and owner.get("config_sha256") == digest(config_path)
            and owner.get("input_receipt_sha256") == digest(output / "inputs-receipt.json")
            and owner.get("source_fingerprint") == fingerprint,
            "Resume owner/config/input/source pins do not match; start a new reviewed output.")


def hold_services(processes):
    while True:
        require(all(process.poll() is None for _, process in processes), "An owned service exited after readiness.")
        time.sleep(1)


def run_setup(config, config_path, *, resume=False):
    import setup_real_demo as audit
    config_path = Path(config_path).resolve()
    sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "backend")]
    evidence = ROOT / "work" / ("issue251-setup-run-" + uuid4().hex)
    evidence.mkdir(parents=True, exist_ok=False)
    state = {
        "status": "setup_running", "resume": resume,
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "demo_ready": False, "evaluation_gate_open": False,
        "quality_latency_benchmark_performed": False, "evidence": str(evidence),
    }
    processes, stop_file, owner, pg = [], None, None, None
    control_attempt = None
    reached_ready = False
    controller_lock = None
    pg_managed = False

    def phase(name, action, statuses):
        print("[setup] " + name, flush=True)
        state["stage"] = name
        save(evidence / "summary.json", state)
        value = action()
        save(evidence / (name + ".json"), value)
        if value.get("status") == "blocked":
            raise ControllerBlocked(name + " blocked; inspect its JSON evidence.")
        require(value.get("status") in statuses, name + " failed; inspect its JSON/log evidence.")
        return value

    try:
        fingerprint = source_fingerprint(ROOT)
        if not resume:
            phase("preflight", lambda: audit.preflight(config), {"preflight_passed"})
            phase("prepare-inputs", lambda: audit.prepare_inputs(config), {"inputs_prepared"})
            output, inputs = audit.load_prepared_output(config)
            controller = output / "controller"
            controller.mkdir(exist_ok=False)
            controller_lock = acquire_controller_lock(output)
            owner = {
                "schema_version": "issue251-controller-v1", "run_id": inputs["run_id"],
                "output_root": str(output), "config_sha256": digest(config_path),
                "input_receipt_sha256": digest(output / "inputs-receipt.json"),
                "source_fingerprint": fingerprint,
                "created_at_utc": datetime.now(timezone.utc).isoformat(),
            }
            save(controller / "owner.json", owner)
            pg = phase("start-postgres", lambda: audit.start_postgres(config), {"postgres_started"})
            owner.update(compose_sha256=digest(pg["compose_path"]),
                         postgres_receipt_sha256=digest(output / "postgres/postgres-start.json"))
            save(controller / "owner.json", owner)
            pg_managed = True
            loaded = phase("load-database", lambda: audit.load_database(config), {"database_loaded"})
            require(loaded.get("rerun_identical_except_updated_at") is True,
                    "Fresh load did not establish ingestion rerun consistency.")
            phase("prepare-runtime", lambda: audit.prepare_runtime(config), {"runtime_prepared"})
            from run_real_demo_frontend import build_frontend
            phase("build-frontend", lambda: build_frontend(config), {"frontend_built"})
        else:
            output, inputs = audit.load_prepared_output(config)
            controller = output / "controller"
            controller_lock = acquire_controller_lock(output)
            owner = read_json(controller / "owner.json")
            validate_owner(owner, config_path, output, fingerprint)
            require(digest(output / "postgres/postgres-start.json") == owner["postgres_receipt_sha256"],
                    "Resume PostgreSQL receipt changed.")
            pg = read_json(output / "postgres/postgres-start.json")
            require(audit.file_sha256(Path(config["inputs"]["snapshot_zip"])) ==
                    audit.PINNED_ARTIFACT_HASHES["snapshot_zip"], "Resume snapshot ZIP changed.")
            audit.verify_package_files(config["inputs"]["index_package_root"],
                                       expected_checksum_sha256=audit.INDEX_CHECKSUMS_SHA256, expected_count=2045)
            phase("resume-host", lambda: audit.check_host_environment(config, existing_output=True), {"host_checks_passed"})
            phase("resume-model", lambda: audit.check_model_cache(config, existing_output=True), {"offline_model_probe_passed"})
            original = read_json(output / "database/database-load.json")
            require(original.get("status") == "database_loaded" and original.get("rerun_identical_except_updated_at") is True,
                    "Resume requires a previously verified full database load; partial writes need inspection.")
            restart_owned_postgres(owner, pg, evidence)
            pg_managed = True
            phase("verify-database", lambda: audit.load_database(config, verify_only=True), {"database_verified_read_only"})
            require(read_json(output / "runtime/runtime.json").get("status") == "runtime_prepared",
                    "Incomplete runtime stage cannot be resumed automatically.")
            require(read_json(output / "frontend/frontend-build.json").get("status") == "frontend_built",
                    "Incomplete frontend build cannot be resumed automatically.")

        control_attempt = output / "controller" / ("attempt-" + uuid4().hex)
        control_attempt.mkdir(exist_ok=False)
        stop_file = validated_stop_file(control_attempt / "stop.flag", output)
        print("[setup] start-backend", flush=True)
        state["stage"] = "start-backend"
        save(evidence / "summary.json", state)
        backend = launch("backend", "run_real_demo_backend.py", config_path, stop_file, evidence)
        processes.append(("backend", backend))
        backend_receipt = wait_ready(backend, config, output, "backend")
        save(evidence / "backend-startup.json", read_json(backend_receipt))
        print("[setup] start-frontend", flush=True)
        state["stage"] = "start-frontend"
        save(evidence / "summary.json", state)
        frontend = launch("frontend", "run_real_demo_frontend.py", config_path, stop_file, evidence)
        processes.append(("frontend", frontend))
        frontend_receipt = wait_ready(frontend, config, output, "frontend")
        save(evidence / "frontend-startup.json", read_json(frontend_receipt))

        from smoke_real_demo_backend import run as smoke
        smoke_dir = evidence / "backend-smoke"
        smoke_dir.mkdir()
        phase("backend-smoke", lambda: smoke(config, smoke_dir), {"backend_smoke_passed"})
        state["stage"] = "ui-input"
        save(evidence / "summary.json", state)
        prepared = run_command(
            [sys.executable, str(ROOT / "scripts/prepare_real_demo_ui_e2e.py"),
             "--config", str(config_path)], evidence / "ui-input.log", timeout=180,
        )
        require(prepared.returncode == 0, "UI input preparation failed; inspect ui-input.log.")
        ui_input = json.loads(prepared.stdout)
        require(ui_input.get("status") == "ui_input_prepared", "UI input preparation status mismatch.")
        ui_evidence = Path(ui_input["evidence"]).resolve()
        require(ui_evidence.is_relative_to((ROOT / "work").resolve()), "Unexpected UI evidence directory.")
        env = os.environ.copy()
        env.update({"E2E_REAL_DEMO_INPUT": ui_input["input"], "PLAYWRIGHT_BROWSER_CHANNEL": "chrome"})
        state["stage"] = "ui-e2e"
        save(evidence / "summary.json", state)
        print("[setup] real UI tests: desktop + mobile", flush=True)
        result = run_command(
            [shutil.which("node"), str(ROOT / "frontend/node_modules/@playwright/test/cli.js"), "test",
             "--config", str(ROOT / "frontend/playwright.real-demo.config.ts")],
            evidence / "playwright.log", env=env, timeout=900,
        )
        report = read_json(ui_evidence / "playwright-results.json")
        stats = report.get("stats", {})
        require(result.returncode == 0 and stats.get("expected") == 6
                and all(stats.get(key) == 0 for key in ("unexpected", "skipped", "flaky"))
                and report.get("errors") == [], "UI E2E did not pass all six cases; inspect Playwright evidence.")
        audit.verify_package_files(output / "index-package",
                                   expected_checksum_sha256=audit.INDEX_CHECKSUMS_SHA256, expected_count=2045)
        audit.verify_package_files(config["inputs"]["index_package_root"],
                                   expected_checksum_sha256=audit.INDEX_CHECKSUMS_SHA256, expected_count=2045)
        state.update(
            status="demo_ready", demo_ready=True, snapshot=config["snapshot"], asset_count=1000,
            frontend_origin=f"http://127.0.0.1:{config['ports']['frontend']}",
            backend_origin=f"http://127.0.0.1:{config['ports']['backend']}",
            run_id=owner["run_id"], source_fingerprint=fingerprint,
            ingestion_rerun_verified_on_initial_load=True,
            ui_e2e_passed=6, ui_evidence=str(ui_evidence),
            original_index_package_reverified=True,
            scope="Local real C5 setup and smokes; not a quality/latency benchmark.",
            ready_at_utc=datetime.now(timezone.utc).isoformat(),
        )
        ready_path = evidence / "ready-summary.json"
        state["ready_report"] = str(ready_path)
        save(ready_path, state)
        save(evidence / "summary.json", state)
        save(control_attempt / "ready-link.json", {"ready_report": str(ready_path), "evidence": str(evidence)})
        reached_ready = True
        print("[setup] READY: " + state["frontend_origin"], flush=True)
        print("[setup] Report: " + str(ready_path), flush=True)
        print("[setup] Keep this terminal open. Ctrl+C stops this run's services and preserves its database volume.", flush=True)
        hold_services(processes)
    except KeyboardInterrupt:
        state.update(status="demo_stopped" if reached_ready else "setup_cancelled", demo_ready=False,
                     exit_code=0 if reached_ready else 130)
    except Exception as error:
        safe_classes = {"ControllerError", "ControllerBlocked", "SetupConfigError", "FrontendError", "SmokeError"}
        state.update(
            status="blocked" if isinstance(error, ControllerBlocked) else "setup_failed",
            reason=str(error) if type(error).__name__ in safe_classes else "Setup stage failed; inspect local stage logs/evidence.",
            error_type=type(error).__name__, demo_ready=False,
            exit_code=2 if isinstance(error, ControllerBlocked) else 1,
        )
    finally:
        state["child_cleanup"] = cleanup_children(processes, stop_file)
        children_confirmed_stopped = all(item["status"] == "stopped" for item in state["child_cleanup"])
        if not children_confirmed_stopped:
            state["cleanup_incomplete"] = True
            if state["status"] == "demo_stopped":
                state.update(status="stop_incomplete", exit_code=1)
        if pg_managed and children_confirmed_stopped and owner is not None and pg is not None and "compose_sha256" in owner:
            try:
                state["postgres_cleanup"] = stop_owned_postgres(owner, pg)
            except Exception:
                state["postgres_cleanup"] = {"status": "not_stopped", "reason": "Ownership/availability check did not permit stopping.", "volume_preserved": True}
        elif pg_managed and not children_confirmed_stopped:
            state["postgres_cleanup"] = {
                "status": "not_stopped", "volume_preserved": True,
                "reason": "Service stop is unconfirmed; inspect the owned run before stopping its database.",
            }
        if controller_lock is not None:
            controller_lock.close()
        state["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
        save(evidence / "summary.json", state)
        print("[setup] Final summary: " + str(evidence / "summary.json"), flush=True)
    return state
