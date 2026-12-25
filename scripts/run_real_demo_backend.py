"""Serve the Issue #251 real C5 backend on loopback; one process and one encoder."""
import argparse
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from uuid import uuid4


def backend_options(config, output, plan):
    """Build explicit real settings; no ambient .env database selection."""
    from sqlalchemy import URL
    connection = json.loads((output / "postgres/connection.json").read_text(encoding="utf-8-sig"))
    password_file = output / "postgres/postgres-password.txt"
    expected = {
        "host": "127.0.0.1", "port": config["ports"]["postgres"],
        "database": "test_issue251_demo", "username": "semantic",
        "password_file": str(password_file),
    }
    if connection != expected:
        raise ValueError("Runtime connection target changed.")
    url = URL.create(
        "postgresql+psycopg", host="127.0.0.1", port=config["ports"]["postgres"],
        database="test_issue251_demo", username="semantic",
        password=password_file.read_text(encoding="ascii"),
        query={"options": "-csearch_path=public"},
    )
    return {
        "_env_file": None, "env": "test", "debug": False,
        "database_url": url.render_as_string(hide_password=False),
        "mock_api_enabled": False, "asset_list_source": "database",
        "text_search_source": "service", "image_search_source": "service",
        "feedback_source": "database", "text_search_mode": "clip",
        "text_threshold_enabled": False, "c5_search_enabled": True,
        "c5_index_manifest": Path(plan["manifest_path"]),
        "c5_index_manifest_sha256": plan["manifest_sha256"],
        "c5_qdrant_local_path": Path(plan["storage_path"]),
        "cors_origins": [f"http://127.0.0.1:{config['ports']['frontend']}"],
    }


def serve(config, *, stop_file=None, controller_token=None):
    import setup_real_demo as setup
    output, inputs = setup.load_prepared_output(config)
    from real_demo_orchestrator import validated_stop_file, watch_stop_file
    stop_file = validated_stop_file(stop_file, output)
    setup.require(controller_token is None or (
        stop_file is not None and len(controller_token) == 32
        and all(c in "0123456789abcdef" for c in controller_token)
    ), "Controller token requires an owned stop file and a valid launch token.")
    plan = json.loads((output / "runtime/runtime.json").read_text(encoding="utf-8-sig"),
                      object_pairs_hook=setup.unique_object)
    reference = output / "index-package/clip"
    setup.require(
        plan.get("schema_version") == "real-demo-runtime-v1"
        and plan.get("status") == "runtime_prepared" and plan.get("run_id") == inputs["run_id"]
        and plan.get("snapshot") == config["snapshot"] and plan.get("profile") == "clip"
        and plan.get("backend_port") == config["ports"]["backend"]
        and plan.get("frontend_port") == config["ports"]["frontend"]
        and plan.get("input_receipt_sha256") == setup.file_sha256(output / "inputs-receipt.json")
        and plan.get("postgres_receipt_sha256") == setup.file_sha256(output / "postgres/postgres-start.json")
        and Path(plan.get("manifest_path", "")).resolve() == reference / "index-manifest.json"
        and plan.get("manifest_sha256") == setup.PINNED_ARTIFACT_HASHES["clip_manifest"]
        and Path(plan.get("storage_path", "")).resolve() == output / "runtime/clip-qdrant"
        and Path(plan.get("model_cache_root", "")).resolve() == Path(config["inputs"]["model_cache_root"]).resolve(),
        "Runtime plan does not match owned inputs/config.",
    )
    db_receipt = Path(plan["database_receipt"]).resolve()
    setup.require(db_receipt.is_relative_to(output) and
                  setup.file_sha256(db_receipt) == plan["database_receipt_sha256"],
                  "Runtime database evidence changed.")
    setup.require(setup.file_sha256(reference / "index-manifest.json") == plan["manifest_sha256"],
                  "Runtime manifest changed.")
    setup.require(setup.storage_file_hashes(Path(plan["storage_path"])) == plan["cold_storage_hashes"],
                  "Runtime cold storage changed; inspect before starting.")
    setup.require(setup.postgres_port_available(config["ports"]["backend"]), "Backend loopback port is occupied.")

    cache = Path(config["inputs"]["model_cache_root"]).resolve()
    os.environ.update({
        "HF_HUB_CACHE": str(cache), "HF_HOME": str(cache.parent),
        "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1",
    })
    os.environ.pop("TRANSFORMERS_CACHE", None)
    sys.path[:0] = [str(Path(__file__).resolve().parents[1]),
                    str(Path(__file__).resolve().parents[1] / "backend")]
    from app.core.config import Settings
    from app.main import create_app
    from starlette.concurrency import run_in_threadpool
    import uvicorn

    settings = Settings(**backend_options(config, output, plan))
    app = create_app(settings)
    original = app.router.lifespan_context
    state_path = output / "runtime" / ("backend-attempt-" + uuid4().hex + ".json")
    state = {
        "status": "backend_starting", "run_id": inputs["run_id"], "pid": os.getpid(),
        "parent_pid": os.getppid(), "controller_token": controller_token,
        "controller_stop_file": str(stop_file) if stop_file is not None else None,
        "host": "127.0.0.1", "port": config["ports"]["backend"],
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "demo_ready": False, "http_search_smoke_performed": False,
    }

    def save():
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def verify_database(engine):
        from scripts.prepare_issue201_db import snapshot_rows, verify_metadata
        from sqlalchemy import text
        with engine.connect() as con:
            con.execute(text("SET TRANSACTION READ ONLY"))
            try:
                identity = con.execute(text("SELECT current_database(), current_user")).one()
                setup.require(tuple(identity) == ("test_issue251_demo", "semantic"), "Runtime DB identity mismatch.")
            finally:
                con.rollback()
        rows = json.loads((output / "package/assets.json").read_text(encoding="utf-8"))
        return verify_metadata(snapshot_rows(engine), rows)

    @asynccontextmanager
    async def guarded(application):
        try:
            async with original(application):
                shared = application.state.text_search_service
                setup.require(shared is not None and shared is application.state.image_search_service,
                              "Shared real C5 runtime unavailable; startup stopped.")
                setup.require(
                    shared.service.encoder is shared.image_service.encoder
                    and shared.service.store is shared.image_service.store
                    and asdict(shared.service.store.config) == setup.EXPECTED_CLIP_CONFIG,
                    "C5 encoder/store identity mismatch.",
                )
                setup.require(application.state.db_engine is not None, "Runtime DB engine unavailable.")
                checked = await run_in_threadpool(verify_database, application.state.db_engine)
                state.update(
                    status="backend_startup_verified", database_record_count=checked["count"],
                    manifest_db=checked, mock=False,
                    index_storage_verified=True, qdrant_opened=True,
                    shared_encoder_and_store=True,
                    model_id=shared.service.encoder.model_id,
                    model_revision=shared.service.encoder.revision,
                    index_version=shared.service.store.config.index_version,
                    dataset_snapshot=shared.service.store.config.dataset_snapshot,
                    startup_verified_at_utc=datetime.now(timezone.utc).isoformat(),
                )
                save()
                print("Backend startup verified: real C5 + PostgreSQL 1000 records.", flush=True)
                print("Runtime receipt:", state_path, flush=True)
                yield
        except Exception:
            state.update(status="backend_failed", error="Runtime bootstrap/verification failed.")
            save()
            raise RuntimeError("Real demo backend unavailable; inspect local startup evidence.") from None
        finally:
            if state["status"] == "backend_startup_verified":
                state["status"] = "backend_stopped"
            state["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
            save()

    app.router.lifespan_context = guarded
    save()
    server = uvicorn.Server(uvicorn.Config(
        app, host="127.0.0.1", port=config["ports"]["backend"],
        workers=1, reload=False, access_log=False,
    ))
    done = watch_stop_file(stop_file, lambda: setattr(server, "should_exit", True))
    try:
        server.run()
    finally:
        done.set()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--stop-file", type=Path)
    parser.add_argument("--controller-token")
    args = parser.parse_args()
    import setup_real_demo as setup
    config = json.loads(args.config.read_text(encoding="utf-8-sig"), object_pairs_hook=setup.unique_object)
    try:
        serve(config, stop_file=args.stop_file, controller_token=args.controller_token)
    except (setup.SetupConfigError, OSError, ValueError):
        print("Backend configuration/startup failed; inspect owned runtime evidence.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
