"""#240 retrieval-only validation. No Git, DB, HTTP, asset encoding or .env reads.

Operator runs every command. Inference is offline; download is a separate,
explicitly acknowledged action. A Windows supervisor bounds its one model worker.
"""

import argparse
import csv
import ctypes
from ctypes import wintypes
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version, PackageNotFoundError
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import time


REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(REPO))
from app.embedding import vi_translator as mt

PROTOCOL = REPO / "docs/configs/issue240-validation-v2.json"
SOURCE_FILES = ["backend/app/embedding/vi_translator.py", "backend/app/search/vi_query.py",
                "backend/requirements-vi.txt", "scripts/validate_issue240.py",
                "docs/configs/issue240-validation-v2.json", "backend/tests/unit/test_vi_query.py",
                "backend/app/search/text_search.py", "backend/app/search/vector_search.py",
                "backend/app/search/qdrant_store.py", "backend/app/search/snapshot_index.py",
                "backend/app/embedding/clip_encoder.py", "evaluation/metrics/recall.py",
                "evaluation/metrics/ranking.py", "backend/tests/unit/test_issue240_validation.py"]


def require(condition, code):
    if not condition:
        raise ValueError(code)


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def read_protocol(expected=None):
    raw = PROTOCOL.read_bytes()
    actual = sha256(raw).hexdigest()
    require(expected is None or actual == expected, "protocol_hash_mismatch")
    protocol = json.loads(raw)
    require(protocol["schema"] == "issue240-validation-v2" and protocol["split"] == "validation",
            "invalid_protocol")
    return protocol, actual


def read_quality_inputs(protocol, qrels_path, candidate_ids):
    query_path = REPO / protocol["queries_path"]
    require(mt.file_sha256(query_path) == protocol["queries_sha256"], "query_hash_mismatch")
    require(mt.file_sha256(qrels_path) == protocol["qrels_sha256"], "qrels_hash_mismatch")
    receipt_path = REPO / protocol["receipt_path"]
    require(mt.file_sha256(receipt_path) == protocol["receipt_sha256"], "receipt_hash_mismatch")
    receipt = json.loads(receipt_path.read_bytes())
    require(receipt["source_sha256"]["qrels.csv"] == protocol["source_qrels_sha256"]
            and receipt["source_sha256"]["queries.csv"] == protocol["source_queries_sha256"]
            and receipt["source_sha256"]["candidate-ids.txt"] == protocol["candidate_ids_sha256"]
            and receipt["output_sha256"]["queries.csv"] == protocol["queries_sha256"]
            and receipt["output_sha256"]["qrels.csv"] == protocol["qrels_sha256"]
            and receipt["split"] == "validation" and receipt["snapshot"] == protocol["snapshot"],
            "receipt_provenance_mismatch")
    with query_path.open(encoding="utf-8-sig", newline="") as stream:
        queries = list(csv.DictReader(stream))
    require(all(r["split"] == "validation" and r["query_type"] == "text" for r in queries),
            "only_validation_text_queries_allowed")
    n = protocol["validation_queries_per_language"]
    require(len(queries) == 2 * n and len({r["query_id"] for r in queries}) == 2 * n,
            "validation_query_count_mismatch")
    require({r["query_group_id"] for r in queries} == set(protocol["validation_group_ids"]),
            "validation_group_mismatch")
    for language in protocol["languages"]:
        subset = [r for r in queries if r["language"] == language]
        require(len(subset) == n and len({r["query_group_id"] for r in subset}) == n,
                "validation_language_mismatch")
    selected = {q["query_id"]: {} for q in queries}
    with Path(qrels_path).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            # Published test labels never enter selection/metrics/provenance.
            if row["query_id"] not in selected:
                continue
            labels = selected[row["query_id"]]
            aid = row["asset_id"]
            require(aid in candidate_ids and aid not in labels, "qrels_id_or_duplicate_mismatch")
            require(row["relevance"] in {"0", "1", "2"}, "invalid_qrel_grade")
            labels[aid] = int(row["relevance"])
    for labels in selected.values():
        require(set(labels) == set(candidate_ids), "incomplete_validation_qrels")
        require(any(grade >= 1 for grade in labels.values()), "no_positive_validation_query")
    return sorted(queries, key=lambda q: (q["language"], q["query_id"])), selected


class MemoryStatus(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [
        (name, ctypes.c_ulonglong) for name in
        ("total", "available", "total_page", "available_page", "total_virtual", "available_virtual", "reserved")]


class ProcessMemory(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
        (name, ctypes.c_size_t) for name in
        ("peak_rss", "rss", "peak_paged", "paged", "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")]


def available_memory():
    require(sys.platform == "win32", "runner_requires_windows_memory_accounting")
    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    require(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)), "memory_status_unavailable")
    return {"total_ram_bytes": status.total, "available_ram_bytes": status.available}


def process_memory(pid):
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    get_memory = ctypes.windll.psapi.GetProcessMemoryInfo
    get_memory.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemory), wintypes.DWORD]
    handle = kernel.OpenProcess(0x0400 | 0x0010, False, pid)
    require(bool(handle), "worker_memory_handle_unavailable")
    try:
        status = ProcessMemory()
        status.size = ctypes.sizeof(status)
        require(get_memory(handle, ctypes.byref(status), status.size), "worker_memory_unavailable")
        return {"rss_bytes": status.rss, "peak_rss_bytes": status.peak_rss}
    finally:
        kernel.CloseHandle(handle)


def tree_hashes(root):
    return {p.relative_to(root).as_posix(): mt.file_sha256(p)
            for p in sorted(Path(root).rglob("*")) if p.is_file()}


def check_index_metadata(root, protocol):
    """Coordinator-only byte checks; native C5 binding/audit stays in worker.

    Importing snapshot_index here also imports NumPy/Qdrant/Pydantic and keeps
    a second copy of that runtime resident in the supervisor for the whole run.
    """
    root = Path(root).resolve()
    manifest_path = root / "index-manifest.json"
    require(mt.file_sha256(manifest_path) == protocol["index_manifest_sha256"], "index_manifest_hash_mismatch")
    manifest = json.loads(manifest_path.read_bytes())
    require(manifest.get("schema_version") == "issue218-index-manifest-v1"
            and manifest.get("profile") == "clip" and manifest.get("snapshot") == protocol["snapshot"],
            "index_manifest_profile_mismatch")
    candidates = (root / "inputs/candidate-ids.txt").resolve()
    require(candidates.is_relative_to(root), "candidate_path_outside_index")
    require(mt.file_sha256(candidates) == protocol["candidate_ids_sha256"], "candidate_ids_hash_mismatch")
    ids = candidates.read_text(encoding="utf-8").splitlines()
    require(len(ids) == protocol["candidate_count"] and len(set(ids)) == len(ids)
            and all(ids) and manifest.get("asset_ids") == sorted(ids)
            and manifest.get("asset_count") == len(ids) and manifest.get("point_count") == len(ids),
            "candidate_count_or_manifest_ids_mismatch")
    return set(ids)


def require_ready(checks):
    if not checks["ready"]:
        print(json.dumps({"status": "preflight_blocked", "preflight": checks}, indent=2),
              file=sys.stderr, flush=True)
        raise ValueError("preflight_blocked")


def worker_preflight_receipt(output, protocol, pin):
    """Check the admission receipt; worker RAM is not counted as new demand.

    Native inputs/index audit, qrels hashes and encoder/model pins are checked
    again by the worker before model calls. Supervisor enforces worker RSS/time.
    """
    checks = json.loads((Path(output) / "preflight.json").read_bytes())
    require(checks.get("ready") is True and checks.get("protocol_sha256") == pin
            and checks.get("memory_gate_stage") == "coordinator_before_worker_start"
            and checks.get("available_ram_bytes", 0) >= protocol["budget"]["minimum_available_ram_bytes"],
            "invalid_worker_admission_receipt")
    return checks


def preflight(args):
    protocol, pin = read_protocol(getattr(args, "protocol_sha", None))
    result = {"protocol_sha256": pin, "model_loaded": False, "network_used": False,
              "dependencies": {}, "blockers": [],
              "memory_gate_stage": "coordinator_before_worker_start",
              "native_index_audit": "worker_before_model_load"}
    for name, expected in mt.DEPENDENCIES.items():
        try:
            actual = version(name).split("+")[0]
        except PackageNotFoundError:
            actual = None
        result["dependencies"][name] = actual
        if actual != expected:
            result["blockers"].append(f"dependency:{name}")
    try:
        result["translator_snapshot"] = str(mt.verify_snapshot(mt.cached_snapshot()))
    except Exception:
        result["blockers"].append("pinned_translation_cache_missing_or_mismatched")
    try:
        ids = check_index_metadata(args.index_root, protocol)
        queries, _ = read_quality_inputs(protocol, args.qrels, ids)
        result["validation_queries"] = len(queries)
    except Exception as error:
        reason = str(error) if type(error) is ValueError and str(error).replace("_", "").isalnum() else type(error).__name__
        result["blockers"].append(f"validation_inputs:{reason}")
    result.update(available_memory())
    result["free_disk_bytes"] = shutil.disk_usage(REPO).free
    if result["available_ram_bytes"] < protocol["budget"]["minimum_available_ram_bytes"]:
        result["blockers"].append("available_ram_below_budget")
    if result["free_disk_bytes"] < protocol["budget"]["minimum_free_disk_bytes"]:
        result["blockers"].append("disk_below_budget")
    result["ready"] = not result["blockers"]
    return result


def download(args):
    require(args.acknowledge_download, "explicit_download_acknowledgement_required")
    from huggingface_hub import snapshot_download
    root = snapshot_download(mt.MODEL_ID, revision=mt.MODEL_REVISION, allow_patterns=list(mt.FILES), token=False)
    mt.verify_snapshot(root)
    print(json.dumps({"model": mt.MODEL_ID, "revision": mt.MODEL_REVISION,
                      "cache_verified": True, "model_loaded": False,
                      "files_sha256": mt.FILES}, indent=2))


def stable(first, second):
    return (len(first) == len(second) and all(a["asset_id"] == b["asset_id"]
            and abs(a["score"] - b["score"]) <= 1e-6 for a, b in zip(first, second, strict=True)))


def percentiles(samples):
    ordered = sorted(samples)
    return {f"p{p}_ms": ordered[max(0, math.ceil(len(ordered) * p / 100) - 1)] for p in (50, 95)}


def worker(args):
    protocol, pin = read_protocol(args.protocol_sha)
    output, reference = Path(args.output).resolve(), Path(args.index_root).resolve()
    require(not output.is_relative_to(reference) and not reference.is_relative_to(output), "separate_output_required")
    # Admission is checked once before worker launch; native guards below are unchanged.
    checks = worker_preflight_receipt(output, protocol, pin)
    write_json(output / "protocol.json", protocol)
    source_hashes = {p: mt.file_sha256(REPO / p) for p in SOURCE_FILES}
    write_json(output / "run-inputs.json", {"source_files_sha256": source_hashes,
        "protocol_sha256": pin, "queries_sha256": protocol["queries_sha256"],
        "qrels_sha256": protocol["qrels_sha256"], "receipt_sha256": protocol["receipt_sha256"],
        "translator_files_sha256": mt.FILES, "dependencies": checks["dependencies"]})
    from app.search import snapshot_index as index
    from app.search.qdrant_store import QdrantStore
    from app.search.text_search import TextSearchService
    from app.search.vi_query import QueryProcessingConfig, QueryProcessor, VITextSearchService
    from qdrant_client import QdrantClient
    from app.embedding.clip_encoder import CLIPEncoder
    import torch
    from evaluation.metrics.recall import recall_at_k
    from evaluation.metrics.ranking import ndcg_at_k
    torch.set_num_threads(protocol["budget"]["torch_threads"])
    torch.set_num_interop_threads(protocol["budget"]["torch_interop_threads"])
    torch.manual_seed(0)
    manifest, prepared = index.load_index(reference, expected_manifest_sha256=protocol["index_manifest_sha256"])
    queries, qrels = read_quality_inputs(protocol, args.qrels, {r["asset_id"] for r in prepared.records})
    before = tree_hashes(reference)
    private = output / "private-qdrant"
    shutil.copytree(reference / "qdrant", private, ignore=shutil.ignore_patterns(".lock"))
    client = QdrantClient(path=str(private))
    report = {"protocol_sha256": pin, "source_sha": args.source_sha,
              "source_sha_authority": "operator_provided" if args.source_sha else "local_uncommitted",
              "source_base_sha": protocol["source_base_sha"], "source_files_sha256": source_hashes,
              "started_at_utc": datetime.now(timezone.utc).isoformat(), "scope": "retrieval_service_validation_only",
              "http_measured": False, "independent_test_run": False, "samples": [], "metrics": {}, "load_seconds": {}}
    samples_path = output / "samples.jsonl"
    samples_path.touch(exist_ok=False)
    try:
        report["index_audit_before"] = index.audit_index(prepared, "clip", client)
        require(report["index_audit_before"] == manifest["audit"], "cold_copy_audit_mismatch")
        started = time.perf_counter()
        encoder = CLIPEncoder(device="cpu", local_files_only=True)
        index.check_encoder(prepared, "clip", encoder)
        encoder.encode_text("warmup")
        report["load_seconds"]["clip_including_fixed_probe"] = time.perf_counter() - started
        baseline = TextSearchService(encoder, QdrantStore(client, collection_name=manifest["collection"],
                                                        config=index.index_config(prepared, "clip")))
        results = {}
        for phase in ("baseline", "enabled_first", "enabled_cached"):
            if phase == "enabled_first":
                started = time.perf_counter()
                translator = mt.MarianVITranslator()
                processor = QueryProcessor(QueryProcessingConfig(enabled=True), translator)
                wrapper = VITextSearchService(baseline, processor)
                report["load_seconds"]["translator"] = time.perf_counter() - started
            for query in queries:
                started = time.perf_counter()
                if phase == "baseline":
                    candidates = baseline.search_text(query["query_text"], {}, candidate_limit=200)
                    provenance = None
                else:
                    processed = wrapper.search_text(query["query_text"], {}, query_language=query["language"], candidate_limit=200)
                    candidates, provenance = processed.candidates, asdict(processed.query)
                elapsed_ms = (time.perf_counter() - started) * 1000
                ranking = [h.model_dump() for h in candidates.hits]
                results[phase, query["query_id"]] = ranking
                sample = {"phase": phase, "query_id": query["query_id"], "language": query["language"],
                          "elapsed_ms": elapsed_ms, "ranking": ranking, "query_processing": provenance,
                          "versions": candidates.versions.model_dump()}
                report["samples"].append(sample)
                with samples_path.open("a", encoding="utf-8", newline="\n") as stream:
                    stream.write(json.dumps(sample, ensure_ascii=False, allow_nan=False) + "\n")
                print(f"{phase} {query['query_id']} {elapsed_ms:.1f} ms", flush=True)
        english_stable = all(stable(results["baseline", q["query_id"]], results["enabled_first", q["query_id"]])
                             for q in queries if q["language"] == "en")
        cache_stable = all(stable(results["enabled_first", q["query_id"]], results["enabled_cached", q["query_id"]]) for q in queries)
        for phase in ("baseline", "enabled_first"):
            for language in ("en", "vi"):
                records = [{"query_id": q["query_id"],
                            "relevant_asset_ids": [aid for aid, grade in qrels[q["query_id"]].items() if grade >= 1],
                            "retrieved_asset_ids": [h["asset_id"] for h in results[phase, q["query_id"]]]}
                           for q in queries if q["language"] == language]
                report["metrics"][f"{phase}_{language}"] = {"queries": len(records), "recall5": recall_at_k(records, 5),
                                                            "recall10": recall_at_k(records, 10), "ndcg10": ndcg_at_k(records, 10)}
        report["latency"] = {f"{phase}_{language}": percentiles([r["elapsed_ms"] for r in report["samples"]
                                 if r["phase"] == phase and r["language"] == language])
                             for phase in ("baseline", "enabled_first", "enabled_cached") for language in ("en", "vi")}
        first_vi = [r["elapsed_ms"] for r in report["samples"] if r["phase"] == "enabled_first" and r["language"] == "vi"]
        report["latency"]["first_vi_service_call_ms"] = first_vi[0]
        report["latency"]["remaining_uncached_vi_service_calls"] = percentiles(first_vi[1:])
        report["index_audit_after"] = index.audit_index(prepared, "clip", client)
        report["reference_unchanged"] = before == tree_hashes(reference)
        report["english_ranking_stable"] = english_stable
        report["cached_ranking_stable"] = cache_stable
        require(report["reference_unchanged"] and english_stable and cache_stable, "preservation_or_ranking_regression")
        b, v = report["metrics"]["baseline_vi"], report["metrics"]["enabled_first_vi"]
        improved = all(v[k]["macro_average"] > b[k]["macro_average"] for k in ("recall10", "ndcg10"))
        report["decision"] = "opt_in_candidate_for_owner_review" if improved else "keep_baseline_inconclusive_validation"
        report["accounting"] = {"retrieval_calls": 36, "clip_query_encodes": 37,
                                 "translator_generations": sum(r["query_processing"] is not None
                                    and r["query_processing"]["mode"] == "translated" and not r["query_processing"]["cache_hit"]
                                    for r in report["samples"]), "asset_encodes": 0, "index_rebuilds": 0,
                                 "failed_queries": 0}
        report["worker_memory"] = process_memory(__import__("os").getpid())
        require(report["worker_memory"]["peak_rss_bytes"] <= protocol["budget"]["maximum_worker_peak_rss_bytes"], "memory_budget_exceeded")
        write_json(output / "report.json", report)
    finally:
        client.close()
        if not (output / "report.json").exists():
            write_json(output / "partial-report.json", report)
        require(before == tree_hashes(reference), "reference_changed")


def run(args):
    require(args.acknowledge_model_run, "explicit_model_run_acknowledgement_required")
    protocol, _ = read_protocol(args.protocol_sha)
    if args.source_sha is not None:
        require(len(args.source_sha) == 40 and all(c in "0123456789abcdef" for c in args.source_sha), "invalid_source_sha")
    checks = preflight(args)
    require_ready(checks)
    output = Path(args.output).resolve()
    # A new ignored directory per attempt; never replace evidence or artifacts.
    require(output.is_relative_to((REPO / "data/processed/issue240").resolve()), "output_must_be_under_issue240")
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "preflight.json", checks)
    reference_before = tree_hashes(Path(args.index_root).resolve())
    command = [sys.executable, "-B", str(Path(__file__).resolve()), "run", "--_worker",
               "--index-root", str(Path(args.index_root).resolve()), "--qrels", str(Path(args.qrels).resolve()),
               "--output", str(output), "--protocol-sha", args.protocol_sha, "--acknowledge-model-run"]
    if args.source_sha:
        command.extend(["--source-sha", args.source_sha])
    started = time.monotonic()
    peak, reason = 0, None
    process = subprocess.Popen(command, cwd=REPO)
    try:
        while process.poll() is None:
            if time.monotonic() - started > protocol["budget"]["maximum_wall_seconds"]:
                reason = "wall_budget_exceeded"
                break
            try:
                memory = process_memory(process.pid)
            except ValueError:
                if process.poll() is not None:
                    break
                raise
            peak = max(peak, memory["peak_rss_bytes"])
            if peak > protocol["budget"]["maximum_worker_peak_rss_bytes"]:
                reason = "memory_budget_exceeded"
                break
            time.sleep(0.1)
    finally:
        if process.poll() is None:
            process.terminate()
        process.wait()
    receipt = {"worker_exit_code": process.returncode, "supervisor_failure": reason,
               "peak_worker_rss_bytes": peak, "wall_seconds": time.monotonic() - started,
               "complete": process.returncode == 0 and reason is None,
               "model_workers": 1, "supervisors": 1,
               "reference_unchanged": reference_before == tree_hashes(Path(args.index_root).resolve())}
    write_json(output / "supervisor.json", receipt)
    require(receipt["complete"] and receipt["reference_unchanged"], "validation_failed_see_preserved_receipts")
    print(json.dumps(receipt, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["download", "preflight", "run"])
    parser.add_argument("--index-root", type=Path, default=REPO / "data/processed/issue218/recovery-01/clip")
    parser.add_argument("--qrels", type=Path, default=REPO / "data/processed/issue240/inputs-k3-validation/qrels.csv")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--protocol-sha")
    parser.add_argument("--source-sha")
    parser.add_argument("--acknowledge-download", action="store_true")
    parser.add_argument("--acknowledge-model-run", action="store_true")
    parser.add_argument("--_worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.action == "download":
        download(args)
    elif args.action == "preflight":
        print(json.dumps(preflight(args), indent=2))
    else:
        require(args.qrels is not None and args.output is not None and args.protocol_sha is not None,
                "run_requires_qrels_new_output_and_protocol_sha")
        worker(args) if args._worker else run(args)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # No traceback/config/environment/third-party exception text in output.
        print(json.dumps({"status": "failed", "error_type": type(error).__name__,
                          "reason": str(error) if type(error) is ValueError else "operation_unavailable"}), file=sys.stderr)
        raise SystemExit(1)
