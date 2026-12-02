"""W7 #150: đo cấu hình freeze bằng service thật, CPU/offline và index copies."""

from __future__ import annotations

import argparse
from contextlib import ExitStack, closing
import csv
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import random
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
sys.dont_write_bytecode = True
PROTOCOL = "docs/configs/issue150-performance-protocol-v1.json"
PROTOCOL_SHA256 = "6425907e03d67b5481df3f6477eef57b82ea15f48a5d7080e74395e3998e2e36"
CONFIG = "evaluation/configs/issue114-w6-retrieval.frozen.json"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def write_json(path: Path, value) -> None:
    with path.open("xb") as stream:
        stream.write((json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode())


def load_protocol() -> dict:
    raw = (ROOT / PROTOCOL).read_bytes()
    if digest(raw) != PROTOCOL_SHA256:
        raise ValueError("performance_protocol_hash_mismatch")
    return json.loads(raw)


def frozen_inputs(protocol: dict):
    from app.search.frozen_retrieval_config import load_frozen_config
    frozen = load_frozen_config(ROOT / CONFIG, expected_sha256=protocol["config_sha256"],
                                repo_root=ROOT, verify_local_inputs=True)
    return frozen, json.loads((ROOT / CONFIG).read_bytes())


def test_queries(document: dict, kind: str) -> list[dict]:
    binding = document["files"]["queries" if kind == "text" else "image_queries"]
    with (ROOT / binding["path"]).open(encoding="utf-8-sig", newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["split"] == "test"
                and (kind == "image" or row["query_type"] == "text")]
    expected = document["benchmark"]["excluded_test_queries" if kind == "text"
                                      else "image_excluded_test_queries"]
    if len(rows) != expected or len({row["query_id"] for row in rows}) != expected:
        raise ValueError("test_query_count_or_id_mismatch")
    return rows


def input_hashes(document: dict) -> dict:
    paths = {CONFIG, PROTOCOL}
    paths.update(binding["path"] for binding in document["files"].values())
    paths.update(binding["path"] for binding in document["local_files"]["bindings"])
    for row in test_queries(document, "image"):
        path = (ROOT / row["query_image_path"]).resolve()
        if not path.is_relative_to(ROOT):
            raise ValueError("image_path_outside_repository")
        paths.add(path.relative_to(ROOT).as_posix())
    return {name: digest((ROOT / name).read_bytes()) for name in sorted(paths)}


def source_hashes() -> dict:
    paths = {path for folder in ("backend/app/embedding", "backend/app/search", "backend/app/schemas")
             for path in (ROOT / folder).glob("*.py")}
    paths.update((Path(__file__), ROOT / "evaluation/performance.py", ROOT / PROTOCOL))
    return {path.relative_to(ROOT).as_posix(): digest(path.read_bytes()) for path in sorted(paths)}


def validate_response(response, *, kind: str, document: dict, candidate_ids: set[str]) -> dict:
    hits = [hit.asset_id for hit in response.hits]
    if len(hits) != 200 or len(set(hits)) != 200 or set(hits) != candidate_ids:
        raise ValueError("result_candidate_universe_or_dedup_mismatch")
    if kind == "text":
        pins = document["sources"]
        sources = [asdict(source) for source in response.sources]
        if [source["source"] for source in sources] != document["text"]["sources"]:
            raise ValueError("response_sources_mismatch")
        for source in sources:
            for name in ("model_id", "model_revision", "index_version", "config_version", "dataset_snapshot"):
                if source[name] != pins[source["source"]][name]:
                    raise ValueError("response_source_version_mismatch")
        params = response.parameters
        if any(params[key] != value for key, value in document["text"]["rrf"].items()
               if key != "schema_version"):
            raise ValueError("response_rrf_parameters_mismatch")
        versions = dict(config_version=response.config_version, sources=sources,
                        parameters=params, corpus_sha256=response.corpus_sha256)
    else:
        versions = response.versions.model_dump(mode="json")
        pin = document["sources"]["clip_text_to_preview"]
        if versions["model_version"] != f"{pin['model_id']}@{pin['model_revision']}":
            raise ValueError("image_response_model_version_mismatch")
        for name in ("index_version", "dataset_snapshot"):
            if versions[name] != pin[name]:
                raise ValueError("image_response_version_mismatch")
        if versions["config_version"] != document["image"]["config_version"]:
            raise ValueError("image_response_config_mismatch")
    return {"versions": versions, "ranking_count": len(hits),
            "ranking_sha256": digest(canonical(hits))}


def worker(kind: str, phase: str, work: Path, output: Path) -> int:
    # Fresh interpreter; no inference is performed before the first measured call.
    started = time.perf_counter_ns()
    protocol = load_protocol()
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
    import torch
    from qdrant_client import QdrantClient
    from app.embedding.clip_encoder import CLIPEncoder
    from app.search.experimental_text_search import CLIPTextSource, E5MetadataSearchService, ExperimentalFusionService
    from app.schemas.text_search import TextSearchFilters
    from app.search.image_search import ImageSearchService
    from evaluation.performance import measure_call, summarize

    torch.set_num_threads(protocol["torch_threads"])
    torch.set_num_interop_threads(protocol["torch_interop_threads"])
    torch.manual_seed(protocol["seed"])
    random.seed(protocol["seed"])
    frozen, document = frozen_inputs(protocol)
    queries = test_queries(document, kind)
    with ExitStack() as stack:
        clip_client = stack.enter_context(closing(QdrantClient(path=str(work / "clip/qdrant"))))
        model_started = time.perf_counter_ns()
        clip_encoder = CLIPEncoder(device="cpu", local_files_only=True)
        encoders = [clip_encoder]
        if kind == "text":
            from app.embedding.e5_encoder import E5Encoder
            encoders.append(E5Encoder(device="cpu", local_files_only=True))
        model_load_ms = (time.perf_counter_ns() - model_started) / 1_000_000
        for encoder in encoders:
            if encoder.model.config._commit_hash != encoder.revision:
                raise ValueError("resolved_model_revision_mismatch")
        clip = CLIPTextSource(clip_encoder, clip_client, work / "clip", input_root=frozen.clip_input_root,
                              manifest_ref=document["local_files"]["clip_index_root"] + "/index-manifest.json")
        fingerprints = {"clip": clip.baseline["point_payload_vector_sha256"]}
        if kind == "text":
            e5_client = stack.enter_context(closing(QdrantClient(path=str(work / "e5/qdrant"))))
            e5 = E5MetadataSearchService(encoders[1], e5_client, work / "e5",
                                        manifest_ref=document["local_files"]["e5_index_root"] + "/index-manifest.json")
            fingerprints["e5"] = e5.baseline["point_payload_vector_sha256"]
            service = ExperimentalFusionService(clip, e5)
        else:
            service = ImageSearchService(clip_encoder, clip.store)
        if any(value != protocol["reference_fingerprints"][name] for name, value in fingerprints.items()):
            raise ValueError("reference_fingerprint_mismatch")
        setup_ms = (time.perf_counter_ns() - started) / 1_000_000
        samples, observed_versions = [], {}

        def invoke(row, sample_phase, repetition):
            def call():
                if kind == "text":
                    return service.search_text(row["query_text"], frozen.filters, config=frozen.rrf_config)
                path = (ROOT / row["query_image_path"]).resolve()
                if not path.is_relative_to(ROOT):
                    raise ValueError("image_path_outside_repository")
                return service.search_image(path.read_bytes(), TextSearchFilters(**frozen.filters),
                                            candidate_limit=frozen.image_candidate_limit)

            def validate(response):
                checked = validate_response(response, kind=kind, document=document,
                                            candidate_ids=set(clip.asset_ids))
                versions = checked.pop("versions")
                fingerprint = digest(canonical(versions))
                observed_versions[fingerprint] = versions
                if len(observed_versions) != 1:
                    raise ValueError("response_versions_changed_during_worker")
                return {**checked, "versions_sha256": fingerprint}

            sample = measure_call(call, validate, query_id=row["query_id"], phase=sample_phase,
                                  repetition=repetition)
            samples.append(sample)
            # Append raw progress before next request, preserving partial runs on timeout/crash.
            with output.with_suffix(".samples.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(sample, allow_nan=False) + "\n")
            return sample

        if phase == "cold":
            first = invoke(queries[0], "cold", 1)
            # Include setup, first call and post-call validation; never label this as HTTP time.
            setup_to_first_result_ms = (time.perf_counter_ns() - started) / 1_000_000
            summary = None
        else:
            first = None
            setup_to_first_result_ms = None
            for index in range(protocol["warmup_calls_per_kind"]):
                invoke(queries[index % len(queries)], "warmup", index + 1)
            window_started = time.perf_counter_ns()
            rng = random.Random(protocol["seed"])
            for repetition in range(1, protocol["warm_repetitions_per_query"] + 1):
                order = list(queries)
                rng.shuffle(order)
                for row in order:
                    invoke(row, "warm", repetition)
            wall_seconds = (time.perf_counter_ns() - window_started) / 1_000_000_000
            summary = summarize(samples, phase="warm", wall_seconds=wall_seconds)
        report = dict(kind=kind, phase=phase, pid=os.getpid(),
                      status="complete" if all(s["status"] == "ok" for s in samples) else "partial",
                      runtime_setup_ms=setup_ms, model_load_ms=model_load_ms,
                      setup_to_first_result_ms=setup_to_first_result_ms,
                      first_service_call_ms=first["latency_ms"] if first else None,
                      samples=samples, warm_summary=summary,
                      reference_fingerprints_before_queries=fingerprints,
                      response_versions=observed_versions,
                      torch_threads=torch.get_num_threads(), torch_interop_threads=torch.get_num_interop_threads(),
                      models=[dict(model_id=e.model_id, revision=e.revision,
                                   resolved_config_commit=e.model.config._commit_hash,
                                   preprocessing_version=e.preprocessing_version) for e in encoders])
    write_json(output, report)
    return 0 if report["status"] == "complete" else 1


def git_read(*args: str) -> str:
    return subprocess.check_output(["rtk", "proxy", "git", "-C", str(ROOT), *args], text=True).strip()


def provenance() -> dict:
    hardware = {"cpu_description": platform.processor(), "logical_cpus": os.cpu_count(),
                "total_physical_memory_bytes": None}
    if sys.platform == "win32":
        command = ("Get-CimInstance Win32_Processor | Select-Object -First 1 Name,NumberOfCores,NumberOfLogicalProcessors | ConvertTo-Json -Compress")
        hardware["cpu"] = json.loads(subprocess.check_output(
            ["rtk", "proxy", "powershell", "-NoProfile", "-Command", command], text=True))
        hardware["total_physical_memory_bytes"] = int(subprocess.check_output(
            ["rtk", "proxy", "powershell", "-NoProfile", "-Command",
             "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"], text=True).strip())
    return dict(code_commit=git_read("rev-parse", "HEAD"), branch=git_read("branch", "--show-current"),
                working_tree_dirty=bool(git_read("status", "--porcelain")),
                module_sha256=source_hashes(), hardware=hardware,
                platform=platform.platform(), python=platform.python_version(), device="cpu",
                packages={name: version(name) for name in
                          ("torch", "transformers", "qdrant-client", "numpy", "Pillow", "pydantic", "tokenizers")})


def run(output: Path, work_root: Path) -> int:
    from app.search.rebuild_audit import copy_reference, storage_hashes
    protocol = load_protocol()
    frozen, document = frozen_inputs(protocol)
    # All validations occur before the first query; no fallback config/index or downloads.
    for kind in ("text", "image"):
        test_queries(document, kind)
    inputs_before = input_hashes(document)
    source_before = source_hashes()
    roots = {"clip": frozen.clip_index_root, "e5": frozen.e5_index_root}
    storage_before = {name: storage_hashes(root / "qdrant") for name, root in roots.items()}
    info = provenance()
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "protocol.json", protocol)
    write_json(output / "input-hashes.json", inputs_before)
    write_json(output / "provenance.json", info)
    work_root.mkdir(parents=True, exist_ok=True)
    results = []
    started = datetime.now(timezone.utc).isoformat()
    jobs = [(kind, "cold", trial) for trial in range(1, protocol["cold_processes_per_kind"] + 1)
            for kind in ("text", "image")]
    jobs.extend((kind, "warm", 1) for kind in ("text", "image"))
    try:
        for kind, phase, trial in jobs:
            label = f"{phase}-{kind}-{trial}"
            print(f"#150 {label}: fresh process, offline, private index copies", flush=True)
            with tempfile.TemporaryDirectory(prefix="p150-", dir=work_root) as temporary:
                work = Path(temporary)
                for name in ("clip", "e5") if kind == "text" else ("clip",):
                    copy_reference(roots[name], work / name, storage_before[name])
                result_path = output / f"{label}.json"
                environment = {**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
                               "TOKENIZERS_PARALLELISM": "false", "PYTHONDONTWRITEBYTECODE": "1"}
                log_path = work_root / f"{output.name}-{label}.log"
                with log_path.open("xb") as log:
                    try:
                        completed = subprocess.run(["rtk", "proxy", sys.executable, "-B", str(Path(__file__)),
                                                    "--worker-kind", kind, "--worker-phase", phase,
                                                    "--worker-work", str(work), "--output", str(result_path)],
                                                   cwd=ROOT, env=environment, stdout=log, stderr=log,
                                                   timeout=protocol["worker_timeout_seconds"], check=False)
                        exit_code = completed.returncode
                    except subprocess.TimeoutExpired:
                        exit_code = -1
                if not result_path.is_file():
                    raise RuntimeError(f"worker_failed_before_report:{label}:exit={exit_code}")
                result = json.loads(result_path.read_bytes())
                result.update(trial=trial, exit_code=exit_code)
                results.append(result)
                if result["status"] != "complete" or exit_code != 0:
                    raise RuntimeError(f"worker_partial:{label}")
    except (OSError, ValueError, RuntimeError) as error:
        failure = str(error) if isinstance(error, RuntimeError) else type(error).__name__
    else:
        failure = None
    # Even partial runs retain before/after hashes. Never open the original indexes.
    storage_after = {name: storage_hashes(root / "qdrant") for name, root in roots.items()}
    unchanged = dict(inputs=inputs_before == input_hashes(document),
                     source_modules=source_before == source_hashes(),
                     original_storages=storage_before == storage_after)
    complete = failure is None and len(results) == 8 and all(unchanged.values())
    from evaluation.performance import nearest_rank
    cold_summary = {}
    for kind in ("text", "image"):
        attempted = [row for row in results if row["kind"] == kind and row["phase"] == "cold"]
        rows = [row for row in attempted if row["samples"][0]["status"] == "ok"]
        cold_summary[kind] = {"processes": len(attempted), "successful_processes": len(rows),
                              "first_query_ids": [r["samples"][0]["query_id"] for r in rows],
                              "runtime_setup_ms": [r["runtime_setup_ms"] for r in rows],
                              "first_service_call_ms": [r["first_service_call_ms"] for r in rows],
                              "setup_to_first_result_ms": [r["setup_to_first_result_ms"] for r in rows]}
        values = cold_summary[kind]["first_service_call_ms"]
        cold_summary[kind]["first_call_p50_ms"] = nearest_rank(values, 0.50)
        cold_summary[kind]["first_call_p95_ms"] = nearest_rank(values, 0.95)
    report = dict(schema_version="issue150-performance-report-v1", status="complete" if complete else "partial",
                  started_at_utc=started, finished_at_utc=datetime.now(timezone.utc).isoformat(),
                  failure=failure, protocol_sha256=PROTOCOL_SHA256,
                  config_version=frozen.config_version, config_sha256=frozen.artifact_sha256,
                  dataset_snapshot=document["benchmark"]["snapshot"], candidate_count=200,
                  provenance=info, preservation=unchanged, cold=cold_summary,
                  warm={r["kind"]: r["warm_summary"] for r in results if r["phase"] == "warm"},
                  limitations=["Service CPU + local Qdrant only; excludes HTTP/nginx/DB/UI and process launch.",
                               "Cold means fresh Python/model process; OS disk/page caches not flushed.",
                               "First-result duration includes import/setup/audits/validation; storage copy is excluded.",
                               "Warm percentiles exclude warmups and errors; any error makes run partial.",
                               "Sequential throughput includes validation/raw sample writes; not concurrent capacity.",
                               "Three cold samples per type: nearest-rank p95 equals maximum; no SLA threshold.",
                               "Host background load/thermal state not controlled; no quality tuning or ranking comparison."])
    write_json(output / "storage-audit.json", dict(before=storage_before, after=storage_after, preserved=unchanged))
    write_json(output / "report.json", report)
    print(json.dumps(dict(status=report["status"], output=output.relative_to(ROOT).as_posix(),
                          preservation=unchanged, failure=failure)), flush=True)
    return 0 if complete else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Output mới, không ghi đè.")
    parser.add_argument("--work-root", type=Path, default=ROOT / "data/runtime/issue150/work")
    parser.add_argument("--acknowledge-frozen-benchmark", action="store_true")
    parser.add_argument("--worker-kind", choices=("text", "image"), help=argparse.SUPPRESS)
    parser.add_argument("--worker-phase", choices=("cold", "warm"), help=argparse.SUPPRESS)
    parser.add_argument("--worker-work", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or not output.is_relative_to(ROOT):
        parser.error("Output phải là đường dẫn mới trong repo; không ghi đè.")
    if args.worker_kind:
        return worker(args.worker_kind, args.worker_phase, args.worker_work, output)
    if not args.acknowledge_frozen_benchmark:
        parser.error("Cần --acknowledge-frozen-benchmark; không dùng kết quả để tune freeze.")
    work_root = args.work_root.resolve()
    allowed = (ROOT / "data/runtime/issue150").resolve()
    if not work_root.is_relative_to(allowed) or output.is_relative_to(work_root) or work_root.is_relative_to(output):
        parser.error("Work root phải dưới data/runtime/issue150 và tách output.")
    try:
        return run(output, work_root)
    except (OSError, ValueError, RuntimeError) as error:
        print(json.dumps({"status": "blocked", "error_type": type(error).__name__, "reason": str(error)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
