"""C2: preflight, validation/test trên service thật, rồi quyết định từ validation."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import random
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
sys.dont_write_bytecode = True

from evaluation.model_comparison import (  # noqa: E402
    PROTOCOL_PATH, PROTOCOL_SHA256, cache_snapshot, canonical_hash, digest,
    load_protocol, member, preflight, quality_report, require_run_gate,
    select_model, source_hashes, tree_hashes, validation_bundle, write_json,
)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def peak_process_bytes() -> int:
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in (
                    "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                    "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage",
                    "PagefileUsage", "PeakPagefileUsage")]
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        data = Counters()
        data.cb = ctypes.sizeof(data)
        if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(data), data.cb):
            raise OSError("process_memory_read_failed")
        return data.PeakWorkingSetSize
    import resource
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(value if sys.platform == "darwin" else value * 1024)


def output_path(repo: Path, value: Path) -> Path:
    path = (repo / value).resolve() if not value.is_absolute() else value.resolve()
    allowed = (repo / "data/processed/issue196").resolve()
    if path == allowed or not path.is_relative_to(allowed) or path.exists():
        raise ValueError("output_must_be_new_under_data_processed_issue196")
    return path


def cache_paths(args, repo: Path) -> dict[str, Path]:
    return {"clip": args.clip_cache.resolve(),
            "siglip2": (args.siglip_cache or repo / "data/models/huggingface").resolve()}


def worker(args, protocol: dict) -> int:
    """Một model/process; parent đã kiểm protocol/inputs và cấp output mới."""
    repo, output = args.repo.resolve(), args.output.resolve()
    name = args.model
    cache = cache_paths(args, repo)[name]
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_HUB_CACHE=str(cache), HUGGINGFACE_HUB_CACHE=str(cache),
                      TOKENIZERS_PARALLELISM="false")
    started, cpu_started = now(), time.process_time()
    result = dict(model=name, split=args.split, status="blocked", started_at_utc=started,
                  protocol_sha256=PROTOCOL_SHA256)
    client = None
    try:
        import torch
        from qdrant_client import QdrantClient
        from app.embedding.clip_encoder import CLIPEncoder
        from app.embedding.siglip2_encoder import SigLIP2Encoder
        from app.schemas.text_search import TextSearchFilters
        from app.search.image_index_manifest import load_image_index_manifest
        from app.search.image_search import ImageSearchService, ImageRetrievalConfig
        from app.search.retrieval_config import RetrievalConfig
        from app.search.smoke import audit_index
        from app.search.text_search import TextSearchService
        from evaluation.performance import measure_call, summarize

        installed = {package: version(package) for package in protocol["packages"]}
        if installed != protocol["packages"]:
            raise ValueError("package_versions_mismatch")
        torch.set_num_threads(protocol["torch_threads"])
        torch.set_num_interop_threads(protocol["torch_interop_threads"])
        torch.manual_seed(protocol["seed"])
        data = json.loads((output / "preflight.json").read_bytes())
        spec = protocol["models"][name]
        source = repo / spec["index_root"] / "qdrant"
        before = tree_hashes(source)
        copy = output / "index-copies" / name
        copy.parent.mkdir(exist_ok=True)
        shutil.copytree(source, copy)
        if tree_hashes(copy) != before or tree_hashes(source) != before:
            raise ValueError("storage_changed_during_copy")
        result["storage_source_hashes_before"] = before
        snapshot = cache_snapshot(cache, spec)
        result["cache_file_hashes"] = {filename: digest(snapshot / filename)
                                       for filename in spec["cache_files"]}
        load_started = time.perf_counter()
        encoder = (CLIPEncoder(device="cpu", local_files_only=True) if name == "clip" else
                   SigLIP2Encoder(device="cpu", local_files_only=True, cache_dir=str(cache)))
        result["model_load_ms"] = (time.perf_counter() - load_started) * 1000
        if encoder.model.config._commit_hash != encoder.revision:
            raise ValueError("resolved_model_revision_mismatch")
        result["parameter_count"] = sum(p.numel() for p in encoder.model.parameters())
        if any(p.is_floating_point() and p.dtype != torch.float32 for p in encoder.model.parameters()):
            raise ValueError("model_dtype_mismatch")
        manifest = load_image_index_manifest(repo / spec["index_root"] / "index-manifest.json")
        manifest.verify_input_hashes(repo / protocol["input_root"])
        manifest.check_encoder(encoder)
        client = QdrantClient(path=str(copy))
        store = manifest.make_store(client)
        initial_audit = audit_index(store, data["metadata"])
        result["index_audit_before"] = initial_audit
        if initial_audit["point_payload_vector_sha256"] != spec["reference_fingerprint"]:
            raise ValueError("reference_index_fingerprint_mismatch")
        services = {"text": TextSearchService(encoder, store), "image": ImageSearchService(encoder, store)}
        result.update(environment=dict(python=sys.version, platform=platform.platform(),
                      processor=platform.processor(), machine=platform.machine(), packages=installed,
                      device="cpu", dtype="float32", torch_threads=torch.get_num_threads(),
                      torch_interop_threads=torch.get_num_interop_threads()),
                      index_config=spec["index_config"], quality={}, measurements={})
        candidates = set(data["metadata"])
        for kind in ("text", "image"):
            queries = [q for q in data["queries"][kind] if q["split"] == args.split]
            queries.sort(key=lambda q: q["query_id"])
            contents = {q["query_id"]: member(repo, q["query_image_path"]).read_bytes()
                        for q in queries} if kind == "image" else {}
            samples, rankings = [], {}
            service = services[kind]
            expected_version = (RetrievalConfig.for_limit(200).config_version if kind == "text"
                                else ImageRetrievalConfig.for_limit(200).config_version)

            def validate(response, query_id, phase):
                ids = [hit.asset_id for hit in response.hits]
                scores = [hit.score for hit in response.hits[:10]]
                versions = response.versions.model_dump(mode="json")
                if len(ids) != 200 or len(set(ids)) != 200 or set(ids) != candidates:
                    raise ValueError("candidate_universe_mismatch")
                if versions != dict(model_version=f"{encoder.model_id}@{encoder.revision}",
                                    index_version=spec["index_config"]["index_version"],
                                    dataset_snapshot=spec["index_config"]["dataset_snapshot"],
                                    config_version=expected_version):
                    raise ValueError("response_versions_mismatch")
                if phase == "warm":
                    if query_id in rankings:
                        old_ids, old_scores = rankings[query_id]
                        if (ids[:10] != old_ids or any(abs(a - b) > 1e-6 for a, b in zip(scores, old_scores))):
                            raise ValueError("repeated_top10_ranking_changed")
                    else:
                        rankings[query_id] = (ids[:10], scores)
                return dict(retrieved_asset_ids=ids[:10], top10_scores=scores,
                            ranking_count=len(ids), full_ranking_sha256=canonical_hash(ids), versions=versions)

            def call(query, phase, repetition):
                qid = query["query_id"]
                action = (lambda: service.search_text(query["query_text"], TextSearchFilters(), candidate_limit=200)
                          if kind == "text" else
                          service.search_image(contents[qid], TextSearchFilters(), candidate_limit=200))
                sample = measure_call(action, lambda response: validate(response, qid, phase),
                                      query_id=qid, phase=phase, repetition=repetition)
                sample["relevant_asset_ids"] = data["qrels"][kind][qid]
                samples.append(sample)

            call(queries[0], "first_call", 0)
            for i in range(protocol["warmup_calls_per_kind"]):
                call(queries[i % len(queries)], "warmup", i)
            rng = random.Random(protocol["seed"])
            wall = time.perf_counter()
            for repetition in range(protocol["repetitions_per_query"]):
                ordered = list(queries)
                rng.shuffle(ordered)
                for query in ordered:
                    call(query, "warm", repetition)
            measurement = summarize(samples, phase="warm", wall_seconds=time.perf_counter() - wall)
            result["measurements"][kind] = dict(summary=measurement, samples=samples)
            result["quality"][kind] = quality_report(samples, queries,
                repetitions=protocol["repetitions_per_query"],
                warmup_calls=protocol["warmup_calls_per_kind"], first_calls=1)
        result["index_audit_after"] = audit_index(store, data["metadata"])
        client.close()
        client = None
        result["storage_source_unchanged"] = tree_hashes(source) == before
        result["status"] = ("complete" if result["storage_source_unchanged"] and
                            all(q["status"] == "complete" for q in result["quality"].values()) else "partial")
    except Exception as error:
        result.update(status="blocked", error_type=type(error).__name__)
        if isinstance(error, ValueError) and str(error).replace("_", "").isalnum():
            result["error_code"] = str(error)
    finally:
        if client is not None:
            client.close()
        result["finished_at_utc"] = now()
        result["cpu_process_seconds"] = time.process_time() - cpu_started
        result["peak_process_bytes"] = peak_process_bytes()
        write_json(output / f"{name}-worker.json", result)
    return 0 if result["status"] == "complete" else 1


def run(args, repo: Path, protocol: dict, data: dict) -> int:
    sources = source_hashes(repo)
    decision = require_run_gate(args, repo, sources)
    if data["status"] != "ready":
        raise ValueError("preflight_not_ready")
    output = output_path(repo, args.output)
    output.mkdir(parents=True)
    write_json(output / "preflight.json", data)
    write_json(output / "protocol.json", protocol)
    before = {name: tree_hashes(repo / spec["index_root"] / "qdrant")
              for name, spec in protocol["models"].items()}
    report = dict(schema_version="issue196-comparison-report-v1", split=args.split,
                  protocol_sha256=PROTOCOL_SHA256, source_sha=args.source_sha,
                  source_sha_provenance="user supplied; runner never invokes Git; executable hashes recorded",
                  source_hashes=sources, validation_decision=decision,
                  started_at_utc=now(), models={}, launch_commands={}, status="blocked")
    try:
        for model in ("clip", "siglip2"):
            caches = cache_paths(args, repo)
            command = [sys.executable, "-B", str(Path(__file__).resolve()), "_worker",
                       "--repo", str(repo), "--output", str(output), "--split", args.split,
                       "--model", model, "--clip-cache", str(caches["clip"]),
                       "--siglip-cache", str(caches["siglip2"])]
            report["launch_commands"][model] = command
            env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "HF_HUB_OFFLINE": "1",
                   "TRANSFORMERS_OFFLINE": "1", "TOKENIZERS_PARALLELISM": "false"}
            with (output / f"{model}-worker.log").open("x", encoding="utf-8") as log:
                try:
                    completed = subprocess.run(command, cwd=repo, env=env, stdout=log,
                                               stderr=subprocess.STDOUT,
                                               timeout=protocol["worker_timeout_seconds"])
                    exit_code = completed.returncode
                except subprocess.TimeoutExpired:
                    exit_code = "timeout"
            path = output / f"{model}-worker.json"
            result = json.loads(path.read_bytes()) if path.is_file() else {"status": "blocked"}
            report["models"][model] = dict(status=result["status"], exit_code=exit_code,
                worker_file=path.name, worker_sha256=digest(path) if path.is_file() else None,
                quality=result.get("quality"), latency={kind: value["summary"] for kind, value in
                result.get("measurements", {}).items()}, model_load_ms=result.get("model_load_ms"),
                cpu_process_seconds=result.get("cpu_process_seconds"), peak_process_bytes=result.get("peak_process_bytes"))
    finally:
        try:
            preserved = all((repo / name).is_file() and digest(repo / name) == value
                            for name, value in data["input_hashes"].items())
            preserved = preserved and source_hashes(repo) == sources
            preserved = preserved and all(tree_hashes(repo / protocol["models"][name]["index_root"] / "qdrant") == value
                                          for name, value in before.items())
        except (OSError, ValueError):
            preserved = False
            report["protected_file_audit_error"] = True
        report["protected_files_unchanged"] = preserved
        report["status"] = ("complete" if preserved and len(report["models"]) == 2 and
                            all(m["status"] == "complete" and m["exit_code"] == 0
                                for m in report["models"].values()) else "partial")
        report["finished_at_utc"] = now()
        write_json(output / "storage-source-hashes-before.json", before)
        write_json(output / "report.json", report)
    print(json.dumps({"status": report["status"], "output": str(output),
                      "protected_files_unchanged": preserved}))
    return 0 if report["status"] == "complete" else 1


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="command", required=True)
    for command in ("preflight", "run", "_worker"):
        sub = commands.add_parser(command)
        sub.add_argument("--repo", type=Path, default=ROOT)
        sub.add_argument("--output", type=Path, required=command != "preflight")
        sub.add_argument("--clip-cache", type=Path, default=Path.home() / ".cache/huggingface/hub")
        sub.add_argument("--siglip-cache", type=Path)
        if command != "preflight":
            sub.add_argument("--split", choices=("validation", "test"), required=True)
        if command == "run":
            sub.add_argument("--source-sha")
            sub.add_argument("--protocol-sha")
            sub.add_argument("--acknowledge-model-run", action="store_true")
            sub.add_argument("--validation-decision", type=Path)
        if command == "_worker":
            sub.add_argument("--model", choices=("clip", "siglip2"), required=True)
    select = commands.add_parser("select")
    select.add_argument("--repo", type=Path, default=ROOT)
    select.add_argument("--report", type=Path, required=True)
    select.add_argument("--output", type=Path, required=True)
    return p


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    repo = args.repo.resolve()
    try:
        protocol = load_protocol(repo)
        if args.command == "_worker":
            return worker(args, protocol)
        if args.command == "select":
            reference = args.report.resolve()
            if not reference.is_relative_to(repo):
                raise ValueError("validation_report_outside_repo")
            report = validation_bundle(repo, reference)
            decision = select_model(report)
            decision.update(validation_report=reference.relative_to(repo).as_posix(),
                            validation_report_sha256=digest(reference))
            output = output_path(repo, args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            write_json(output, decision)
            print(json.dumps({"selected_model": decision["selected_model"], "decision": str(output)}))
            return 0
        if args.command == "run":
            require_run_gate(args, repo, source_hashes(repo))
        data = preflight(repo, protocol, cache_paths(args, repo))
        if args.command == "preflight":
            if args.output:
                output = output_path(repo, args.output)
                output.mkdir(parents=True)
                write_json(output / "preflight.json", data)
            print(json.dumps({k: data[k] for k in ("status", "models_loaded", "candidate_count",
                                                  "split_counts", "missing_cache_files", "missing_query_images", "package_mismatches",
                                                  "protocol_sha256")}))
            return 0 if data["status"] == "ready" else 2
        return run(args, repo, protocol, data)
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(json.dumps({"status": "blocked", "error_type": type(error).__name__,
                          "error_code": str(error) if isinstance(error, ValueError) else "invalid_or_missing_input"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
