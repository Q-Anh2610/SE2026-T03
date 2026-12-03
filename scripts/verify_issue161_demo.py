"""W8 #161: use existing HTTP verifiers; default is a model-free preflight.

Explicit --run-model starts two offline CLIP adapters and a temporary HTTP server.
No Git subprocess, index rebuild, or container/volume cleanup is performed.
"""
from argparse import ArgumentParser, Namespace
from contextlib import asynccontextmanager, closing
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
import json
import logging
import math
import os
from pathlib import Path
import platform
import re
import sys
import time
import traceback
from uuid import UUID, uuid4

PROMPT = "a blue chair with wooden legs for a reading corner"
EMPTY_CATEGORY = "__issue161_no_such_category__"
BLOCKED_GIT_ATTEMPTS = []


def prevent_git(event, args):
    if event != "subprocess.Popen":
        return
    command = args[1]
    text = " ".join(map(str, command)) if isinstance(command, (list, tuple)) else str(command)
    executable = args[0] or (command[0] if isinstance(command, (list, tuple)) else text.split()[0])
    name = str(executable).replace("\\", "/").rsplit("/", 1)[-1].casefold()
    if name in {"git", "git.exe", "rtk", "rtk.exe"} or re.search(r'(?:^|[\s"\\/])(?:git|rtk)(?:\.exe)?(?=$|[\s"])', text, re.I):
        BLOCKED_GIT_ATTEMPTS.append("git_subprocess")
        raise RuntimeError("Git commands are reserved for the user.")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def write_new(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def assert_hashes(root, expected):
    for name, value in expected.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()) or digest(path) != value:
            raise ValueError("Recorded source/reference hash mismatch: " + name)


def connection_url(connection):
    from sqlalchemy import URL
    if connection["host"] != "127.0.0.1" or not connection["database"].startswith("test_"):
        raise ValueError("Only the prepared localhost test database is allowed.")
    fields = dict(line.split("=", 1) for line in Path(connection["env_file"]).read_text().splitlines() if line)
    if fields["POSTGRES_DB"] != connection["database"] or fields["POSTGRES_USER"] != connection["user"]:
        raise ValueError("Private connection metadata mismatch.")
    return URL.create("postgresql+psycopg", username=connection["user"],
        password=fields["POSTGRES_PASSWORD"], host="127.0.0.1", port=connection["port"],
        database=connection["database"])


def preflight(repo, run, connection, binding):
    from sqlalchemy import create_engine
    from qdrant_client import QdrantClient
    from app.search.index_manifest import load_index_manifest
    from app.search.image_index_manifest import load_image_index_manifest
    from scripts.verify_text_search_api import fingerprint
    package = run / "package"
    assert_hashes(repo, binding["source_modules_sha256"])
    assert_hashes(repo, binding["protected_reference_files_sha256"])
    if digest(package / "text-index-manifest.json") != binding["derived_text_manifest_sha256"]:
        raise ValueError("Derived text manifest changed.")
    if digest(package / "image-index-manifest.json") != binding["original_image_manifest_sha256"]:
        raise ValueError("Copied image manifest changed.")
    manifests = [load_index_manifest(package / "text-index-manifest.json"),
        load_image_index_manifest(package / "image-index-manifest.json")]
    states = {}
    for role, manifest in zip(("text", "image"), manifests, strict=True):
        manifest.verify_input_hashes(package / "inputs")
        with closing(QdrantClient(path=str(package / (role + "-qdrant")))) as client:
            manifest.make_store(client).validate_collection()
            states[role] = dict(count=client.count(manifest.collection, exact=True).count,
                fingerprint=fingerprint(client, manifest.collection))
        if states[role] != binding["private_storage_before"][role] or states[role]["count"] != 200:
            raise ValueError("Private index copy differs from the prepared binding.")
    ready = json.loads((package / "inputs/ready.json").read_text(encoding="utf-8"))
    for row in ready:
        path = (package / "inputs" / row["image_path"]).resolve()
        if not path.is_relative_to((package / "inputs").resolve()) or digest(path) != row["preview_sha256"]:
            raise ValueError("Copied preview mismatch.")
    if len(ready) != 200 or any(row["metadata"]["category"] == EMPTY_CATEGORY for row in ready):
        raise ValueError("Demo snapshot/empty category mismatch.")
    engine = create_engine(connection_url(connection), hide_parameters=True, connect_args={"connect_timeout": 5})
    try:
        with engine.connect() as db:
            db.exec_driver_sql("SET TRANSACTION READ ONLY")
            if db.exec_driver_sql("SELECT current_database()").scalar_one() != connection["database"]:
                raise ValueError("Unexpected test database.")
    finally:
        engine.dispose()
    return dict(status="passed", model_loaded=False, database_connection="localhost test_* READ ONLY",
        private_storage=states, previews_checked=200, source_and_reference_hashes_match=True)


class RequestLogCapture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.rows = []

    def emit(self, record):
        try:
            row = json.loads(record.getMessage())
        except (ValueError, TypeError):
            return
        if row.get("event") == "request.completed":
            self.rows.append(row)


def demo_requests(db, manifest, metadata, origin, *, args, binding, evidence):
    import httpx
    from sqlalchemy import create_engine, select
    from sqlalchemy.pool import NullPool
    from app.models import SearchEvent
    from app.search.image_search import ImageRetrievalConfig
    from app.services.search_explanation import clip_explanation
    ids = {row["asset_id"] for row in metadata}
    text_versions = manifest.execution_versions().model_dump()
    image_versions = dict(text_versions,
        config_version=ImageRetrievalConfig.for_limit(200).config_version)
    image_path = args.image_index_root / binding["query_image"]["relative_path"]
    content = image_path.read_bytes()
    image_ref = "sha256:" + sha256(content).hexdigest()
    assert image_ref == "sha256:" + binding["query_image"]["sha256"]
    cases = []
    with httpx.Client(base_url=origin, timeout=15) as client:
        for name in ("text", "image", "empty"):
            payload = dict(query=PROMPT, filters={}, page=1, limit=6)
            started = time.perf_counter()
            if name == "image":
                response = client.post("/api/v1/search/image", files={"image": ("preview.jpg", content, "image/jpeg")},
                    data={"filters": "{}", "page": "1", "limit": "6"})
            else:
                if name == "empty":
                    payload["filters"] = {"category": EMPTY_CATEGORY}
                response = client.post("/api/v1/search/text", json=payload)
            elapsed = (time.perf_counter() - started) * 1000
            try:
                body = response.json()
            except ValueError:
                body = {"non_json_response": True}
            row = dict(case=name, observed_at_utc=datetime.now(timezone.utc).isoformat(),
                status=response.status_code, request_id=response.headers.get("X-Request-ID"),
                elapsed_client_wall_ms=elapsed, timeout_seconds=15, retries=0,
                input=(dict(image_sha256=binding["query_image"]["sha256"], filters={}, page=1, limit=6,
                    scope="indexed_preview_self_match_diagnostic") if name == "image" else payload), response=body)
            write_new(evidence / (name + ".json"), row)  # Retain even an unexpected HTTP response.
            cases.append(row)
            assert response.status_code == 200 and row["request_id"]
            assert body["mock"] is False and body["query_id"] == body["search_event_id"]
            UUID(body["search_event_id"])
            assert body["versions"] == (image_versions if name == "image" else text_versions)
            assert body["query"] == (image_ref if name == "image" else PROMPT)
            results = body["results"]
            result_ids = [item["asset"]["asset_id"] for item in results]
            assert len(result_ids) == len(set(result_ids)) and set(result_ids) <= ids
            assert [item["rank"] for item in results] == list(range(1, len(results) + 1))
            source = "clip_image_to_preview" if name == "image" else "clip_text_to_preview"
            for item in results:
                assert math.isfinite(item["score"]) and -1.000001 <= item["score"] <= 1.000001
                assert item["score_type"] == "cosine" and item["retrieval_sources"] == [source]
                assert item["explanation"] == clip_explanation(source)
            if name == "empty":
                assert results == [] and body["pagination"]["total"] == 0
            else:
                assert len(results) == 6 and body["pagination"]["total"] == 200
    # New physical connection, not the app pool/session; read-only transaction.
    engine = create_engine(db.url, hide_parameters=True, poolclass=NullPool, connect_args={"connect_timeout": 5})
    audit = []
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("SET TRANSACTION READ ONLY")
            assert conn.exec_driver_sql("SHOW transaction_read_only").scalar_one() == "on"
            for case in cases:
                body = case["response"]
                event = conn.execute(select(SearchEvent.__table__).where(
                    SearchEvent.search_event_id == UUID(body["search_event_id"]))).mappings().one()
                assert event["query_type"] == ("image" if case["case"] == "image" else "text")
                assert event["filters"] == case["input"]["filters"]
                assert event["result_asset_ids"] == [item["asset"]["asset_id"] for item in body["results"]]
                assert all(event[key] == value for key, value in body["versions"].items())
                assert event["query_image_ref"] == (image_ref if case["case"] == "image" else None)
                assert event["query_text"] == (None if case["case"] == "image" else PROMPT)
                audit.append(dict(case=case["case"], search_event_id=body["search_event_id"],
                    result_asset_ids=event["result_asset_ids"], matching_versions=True,
                    committed_visible_to_new_connection=True, read_only=True))
    finally:
        engine.dispose()
    write_new(evidence / "persistence-audit.json", audit)
    return dict(status="passed", cases=cases, persistence_audit=audit,
        image_provenance=binding["query_image"], empty_scope="Filter with no metadata match; not OOD detection",
        scope="Sequential post-readiness HTTP demo; not cold-first, browser UI, E2E or quality benchmark")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--run-model", action="store_true")
    options = parser.parse_args()
    sys.addaudithook(prevent_git)
    repo, run = options.repo.resolve(), options.run.resolve()
    sys.path[:0] = [str(repo), str(repo / "backend")]
    sys.dont_write_bytecode = True
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
        PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="2", MKL_NUM_THREADS="2", TOKENIZERS_PARALLELISM="false")
    connection = json.loads((run / "connection.json").read_text())
    binding = json.loads((run / "binding.json").read_text(encoding="utf-8"))
    try:
        report = preflight(repo, run, connection, binding)
    except Exception as exc:
        print("Preflight failed: " + type(exc).__name__ + "; model not started.", flush=True)
        return 2
    print("Preflight: passed; private indexes 200/200; test DB ready; reference unchanged.", flush=True)
    if not options.run_model:
        print("Model not started. Use --run-model explicitly to execute the real HTTP smoke/demo.")
        return 0
    evidence = run / ("http-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8])
    evidence.mkdir()
    write_new(evidence / "binding.json", binding)
    started = time.perf_counter()
    capture = RequestLogCapture()
    logger = logging.getLogger("app.request")
    logger.addHandler(capture)
    result = dict(status="failed", preflight=report, source_commit_from_user=binding["source_commit_from_user"],
        working_tree_dirty_from_user=binding["working_tree_dirty_from_user"], runner_sha256=digest(Path(__file__)),
        platform=platform.platform(), python=platform.python_version(),
        packages={name: version(name) for name in ("torch", "transformers", "Pillow", "qdrant-client", "fastapi", "sqlalchemy", "psycopg")},
        offline=True, threads={"torch_intraop": 2, "torch_interop": 1},
        model_run_started_at_utc=datetime.now(timezone.utc).isoformat())
    try:
        import torch
        torch.set_num_threads(2)
        torch.set_num_interop_threads(1)
        from scripts.verify_text_search_api import verify, fingerprint
        from scripts.verify_image_search_api import check_image_http
        from app.search.image_index_manifest import load_image_index_manifest
        from qdrant_client import QdrantClient
        package = run / "package"
        args = Namespace(index_manifest=package / "text-index-manifest.json", index_root=package / "inputs",
            qdrant_local_path=package / "text-qdrant", image_index_manifest=package / "image-index-manifest.json",
            image_index_root=package / "inputs", image_qdrant_local_path=package / "image-qdrant")
        args.settings_overrides = dict(image_search_source="service", feedback_source="database",
            image_index_manifest=args.image_index_manifest, image_index_root=args.image_index_root,
            image_qdrant_local_path=args.image_qdrant_local_path)
        os.environ["TEST_DATABASE_URL"] = connection_url(connection).render_as_string(hide_password=False)

        def checks(app, db, manifest, metadata, origin):
            # Save the three presentation cases before running failure-injection regression.
            demo = demo_requests(db, manifest, metadata, origin, args=args, binding=binding, evidence=evidence)
            image = check_image_http(app, db, manifest, metadata, origin, args=args)
            write_new(evidence / "image-regression.json", image)
            return dict(demo=demo, image_regression=image)

        def configure_app(app, db):
            original_lifespan = app.router.lifespan_context

            @asynccontextmanager
            async def measured_lifespan(application):
                startup = time.perf_counter()
                async with original_lifespan(application):
                    readiness = dict(observed_at_utc=datetime.now(timezone.utc).isoformat(),
                        startup_wall_seconds=time.perf_counter() - startup,
                        text_adapter_ready=application.state.text_search_service is not None,
                        image_adapter_ready=application.state.image_search_service is not None,
                        startup_warmup_included=True, mock_api_enabled=application.state.settings.mock_api_enabled,
                        text_source=application.state.settings.text_search_source,
                        image_source=application.state.settings.image_search_source)
                    write_new(evidence / "runtime-readiness.json", readiness)
                    assert readiness["text_adapter_ready"] and readiness["image_adapter_ready"]
                    yield

            app.router.lifespan_context = measured_lifespan

        result["http_regression"] = verify(args, configure_app=configure_app, extra_checks=checks)
        image = load_image_index_manifest(args.image_index_manifest)
        with closing(QdrantClient(path=str(args.image_qdrant_local_path))) as client:
            after = dict(count=client.count(image.collection, exact=True).count,
                fingerprint=fingerprint(client, image.collection))
        assert after == binding["private_storage_before"]["image"]
        result["image_private_storage_after"] = after
        assert_hashes(repo, binding["source_modules_sha256"])
        assert_hashes(repo, binding["protected_reference_files_sha256"])
        demo = result["http_regression"]["integration"]["demo"]
        for case in demo["cases"]:
            matches = [row for row in capture.rows if row.get("request_id") == case["request_id"]]
            assert len(matches) == 1 and matches[0]["status"] == 200
            assert matches[0]["outcome"] == "completed"
            assert "retrieval_phases_ms" in matches[0] and "search_phases_ms" in matches[0]
        result.update(status="passed", reference_and_source_unchanged=True, request_log_correlation="3/3")
    except Exception as exc:
        result.update(error_code=type(exc).__name__, failure_locations=[
            dict(file=Path(frame.filename).name, line=frame.lineno, function=frame.name)
            for frame in traceback.extract_tb(exc.__traceback__)])
    finally:
        logger.removeHandler(capture)
        os.environ.pop("TEST_DATABASE_URL", None)
        result["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        result["total_run_wall_seconds"] = time.perf_counter() - started
        result["blocked_git_attempts"] = BLOCKED_GIT_ATTEMPTS
        result["limits"] = "Backend HTTP/local Qdrant + PostgreSQL smoke; no UI/E2E/benchmark or relevance claim. Test helper removes only its own temporary schema; containers/volumes untouched."
        write_new(evidence / "request-completed.json", capture.rows)
        write_new(evidence / "report.json", result)
        print("W8 HTTP/demo: " + result["status"] + "; report: " + str(evidence / "report.json"), flush=True)
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
