"""Operator-only #244 validation. No Git, HTTP/DB, downloads or asset encoding.

Coordinator stays light. Model worker uses #240 product retrieval on one fresh
private index copy. Draft/missing labels stop before imports/model startup.
"""

import argparse
import ctypes
from ctypes import wintypes
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version, PackageNotFoundError
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.issue244_inputs import (
    REPO, TEMPLATE, file_hash, operating_points, read_inputs, read_protocol,
    require, strict_json, validate_rows, read_rows, write_json,
)
from scripts.issue244_supervisor import process_memory, supervise_worker
from app.embedding import vi_translator as mt
from app.search.vi_ood_policy import expected_identity, POLICY_VERSION, SIGNAL_VERSION

ADDITIONAL_RUN_AUTHORIZATION = "docs/configs/issue244-additional-run-01.json"
ADDITIONAL_RUN_AUTHORIZATION_SHA256 = "dfa1c8a13985f5f0c6d2658252e988713854119c51d18f3a6a3291b350f56c93"


SOURCE_FILES = ["scripts/validate_issue244.py", "scripts/issue244_inputs.py",
    "scripts/issue244_supervisor.py",
    ADDITIONAL_RUN_AUTHORIZATION,
    "backend/app/search/vi_ood.py", "backend/app/search/vi_ood_policy.py",
    "backend/app/search/vi_ood_policy.json", "backend/app/search/vi_query.py",
    "backend/app/embedding/vi_translator.py", "backend/app/embedding/clip_encoder.py",
    "backend/app/search/text_search.py", "backend/app/search/vector_search.py",
    "backend/app/search/retrieval_config.py", "backend/app/search/qdrant_store.py",
    "backend/app/search/snapshot_index.py", "backend/requirements.txt", "backend/requirements-vi.txt",
    "docs/configs/issue244-ood-validation-v1.json", "docs/configs/issue244-ood-validation-v2.json",
    "evaluation/metrics/recall.py", "evaluation/metrics/ranking.py"]


def plan_run_claim(args, protocol):
    """Check the original slot or the one explicitly authorized extra slot; no writes."""
    output = Path(args.output).resolve()
    claim_path = REPO / "data/processed/issue244/run-claims" / (args.protocol_sha + ".json")
    claim = {"protocol_sha256": args.protocol_sha, "output": output.relative_to(REPO).as_posix(),
             "maximum_model_runs": 1}
    authorization_raw = None
    if getattr(args, "additional_run_01", False):
        authorization_path = REPO / ADDITIONAL_RUN_AUTHORIZATION
        require(file_hash(authorization_path) == ADDITIONAL_RUN_AUTHORIZATION_SHA256,
                "additional_run_authorization_hash_mismatch")
        authorization_raw = authorization_path.read_bytes()
        authorization = strict_json(authorization_raw)
        require(args.protocol_sha == authorization["protocol_sha256"]
                and protocol["budget"] == authorization["per_run_budget"]
                and authorization["additional_model_runs"] == 1,
                "additional_run_scope_or_budget_mismatch")
        require(output == (REPO / authorization["new_output"]).resolve(),
                "additional_run_requires_fixed_new_output")
        prior_path = REPO / authorization["prior_claim_path"]
        require(file_hash(prior_path) == authorization["prior_claim_sha256"],
                "prior_run_claim_changed")
        prior = strict_json(prior_path.read_bytes())
        require(prior["protocol_sha256"] == args.protocol_sha
                and prior["output"] == authorization["prior_output"] and prior["maximum_model_runs"] == 1,
                "prior_run_claim_scope_mismatch")
        require(all(file_hash(REPO / p) == pin for p, pin in authorization["prior_evidence_sha256"].items()),
                "prior_run_evidence_changed")
        require(all(file_hash(REPO / p) == pin for p, pin in authorization["unchanged_source_files_sha256"].items()),
                "additional_run_requires_unchanged_pipeline_and_supervisor")
        claim_path = REPO / authorization["new_claim_path"]
        claim.update(additional_model_runs=1, authorization_reference=authorization["authorization_reference"],
                     authorization_sha256=ADDITIONAL_RUN_AUTHORIZATION_SHA256,
                     prior_claim_sha256=authorization["prior_claim_sha256"])
    require(not claim_path.exists(), "model_run_budget_already_claimed")
    require(not output.exists(), "new_output_already_exists")
    return claim_path, claim, authorization_raw


def available_memory():
    class Status(ctypes.Structure):
        _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [
            (name, ctypes.c_ulonglong) for name in
            ("total", "available", "total_page", "available_page", "total_virtual", "available_virtual", "reserved")]
    require(sys.platform == "win32", "windows_memory_accounting_required")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(Status)]
    kernel.GlobalMemoryStatusEx.restype = wintypes.BOOL
    status = Status()
    status.length = ctypes.sizeof(status)
    require(kernel.GlobalMemoryStatusEx(ctypes.byref(status)), "available_memory_unavailable")
    return status.available


def index_metadata(root, protocol):
    root = Path(root).resolve()
    identity = protocol["identity"]
    require(file_hash(root / "index-manifest.json") == identity["index_manifest_sha256"], "index_manifest_hash_mismatch")
    manifest = strict_json((root / "index-manifest.json").read_bytes())
    require(manifest["profile"] == "clip" and manifest["snapshot"] == "home-interior-1000-v1"
            and manifest["asset_count"] == manifest["point_count"] == 1000, "index_profile_mismatch")
    path = (root / "inputs/candidate-ids.txt").resolve()
    require(path.is_relative_to(root) and file_hash(path) == identity["candidate_ids_sha256"], "candidate_hash_mismatch")
    ids = path.read_text(encoding="utf-8").splitlines()
    require(len(ids) == len(set(ids)) == 1000 and sorted(ids) == manifest["asset_ids"], "candidate_ids_mismatch")
    return ids


def tree_hashes(root):
    return {p.relative_to(root).as_posix(): file_hash(p)
            for p in sorted(Path(root).rglob("*")) if p.is_file()}


def lock_inputs(args):
    protocol, _ = read_protocol()
    ids = index_metadata(args.index_root, protocol)
    queries, receipt = Path(args.queries).resolve(), Path(args.receipt).resolve()
    require(queries.is_relative_to((REPO / "data/processed/issue244").resolve()) and queries.suffix == ".jsonl"
            and receipt.is_relative_to((REPO / "data/processed/issue244").resolve()) and receipt.suffix == ".json",
            "dedicated_issue244_input_paths_required")
    require(file_hash(REPO / protocol["seed_path"]) == protocol["seed_sha256"], "seed_hash_mismatch")
    validate_rows(protocol, read_rows(queries), strict_json(receipt.read_bytes()),
                  read_rows(REPO / protocol["seed_path"]), ids, file_hash(queries))
    protocol.update(status="locked_before_model_run", queries_path=queries.relative_to(REPO).as_posix(),
                    receipt_path=receipt.relative_to(REPO).as_posix(),
                    queries_sha256=file_hash(queries), receipt_sha256=file_hash(receipt))
    output = Path(args.output).resolve()
    require(output.is_relative_to((REPO / "data/processed/issue244").resolve()), "lock_output_must_be_under_issue244")
    output.parent.mkdir(parents=True, exist_ok=True)
    write_json(output, protocol)
    print(json.dumps({"status": "inputs_locked_no_model_run", "protocol_sha256": file_hash(output),
                      "protocol": str(output)}, ensure_ascii=False))


def preflight(args):
    protocol, pin = read_protocol(args.protocol, args.protocol_sha)
    result = {"protocol_sha256": pin, "ready": False, "model_loaded": False,
              "memory_gate_stage": "coordinator_before_worker_start", "blockers": [], "dependencies": {}}
    if getattr(args, "additional_run_01", False):
        _, claim, _ = plan_run_claim(args, protocol)
        result["run_authorization"] = claim
    try:
        ids = index_metadata(args.index_root, protocol)
        rows = read_inputs(protocol, ids)
        result["query_count"] = len(rows)
    except (ValueError, OSError, KeyError):
        result["blockers"].append("reviewed_inputs_missing_unlocked_or_mismatched")
    if result["blockers"]:
        result["missing_counts"] = protocol["missing_counts"]
        return result  # No cache/dependency/native/model imports with missing labels.
    for name, expected in mt.DEPENDENCIES.items():
        try:
            actual = version(name).split("+")[0]
        except PackageNotFoundError:
            actual = None
        result["dependencies"][name] = actual
        if actual != expected:
            result["blockers"].append("dependency:" + name)
    try:
        mt.verify_snapshot(mt.cached_snapshot())
        from huggingface_hub import snapshot_download
        clip = Path(snapshot_download(protocol["identity"]["model_id"],
            revision=protocol["identity"]["model_revision"], local_files_only=True, token=False))
        require(all((clip / name).is_file() for name in
                    ("config.json", "preprocessor_config.json", "tokenizer_config.json", "vocab.json", "merges.txt"))
                and any((clip / name).is_file() for name in ("pytorch_model.bin", "model.safetensors")),
                "clip_cache_incomplete")
    except Exception:
        result["blockers"].append("pinned_model_cache_missing_or_mismatched")
    result["available_ram_bytes"] = available_memory()
    result["free_disk_bytes"] = shutil.disk_usage(REPO).free
    for field, minimum in (("available_ram_bytes", "minimum_available_ram_bytes"),
                           ("free_disk_bytes", "minimum_free_disk_bytes")):
        if result[field] < protocol["budget"][minimum]:
            result["blockers"].append(field + "_below_budget")
    result["ready"] = not result["blockers"]
    return result


def worker(args):
    protocol, pin = read_protocol(args.protocol, args.protocol_sha)
    output, reference = Path(args.output).resolve(), Path(args.index_root).resolve()
    admission = strict_json((output / "preflight.json").read_bytes())
    require(admission["ready"] is True and admission["protocol_sha256"] == pin
            and admission["memory_gate_stage"] == "coordinator_before_worker_start"
            and admission["available_ram_bytes"] >= protocol["budget"]["minimum_available_ram_bytes"], "invalid_admission_receipt")
    rows = read_inputs(protocol, index_metadata(reference, protocol))
    source_hashes = {p: file_hash(REPO / p) for p in SOURCE_FILES}
    require(source_hashes == admission["source_files_sha256"], "source_changed_after_admission")
    write_json(output / "worker-pid.json", {"pid": os.getpid()})
    from app.search import snapshot_index as index
    from app.search.qdrant_store import QdrantStore
    from app.search.text_search import TextSearchService
    from app.search.vi_query import QueryProcessingConfig, QueryProcessor, VITextSearchService
    from app.search.vi_ood import OODConfig, VIOODTextSearchService, verify_c5_binding
    from app.search.vi_ood_policy import load_policy
    from app.embedding.clip_encoder import CLIPEncoder
    from qdrant_client import QdrantClient
    import torch
    torch.set_num_threads(2)
    torch.set_num_interop_threads(2)
    torch.manual_seed(0)
    manifest, prepared = index.load_index(reference, expected_manifest_sha256=protocol["identity"]["index_manifest_sha256"])
    require(load_policy().status == "disabled_pending_validation", "calibration_requires_disabled_packaged_policy")
    private = output / "private-qdrant"
    shutil.copytree(reference / "qdrant", private, ignore=shutil.ignore_patterns(".lock"))
    report = {"schema": "issue244-validation-worker-v1", "protocol_sha256": pin,
              "source_sha": args.source_sha, "source_sha_authority": "operator_provided" if args.source_sha else "local_uncommitted",
              "source_base_sha": protocol["source_base_sha"], "source_files_sha256": source_hashes,
              "started_at_utc": datetime.now(timezone.utc).isoformat(), "http_measured": False,
              "independent_test_run": False, "samples": []}
    client = QdrantClient(path=str(private))
    samples_path = output / "samples.jsonl"
    samples_path.touch(exist_ok=False)
    try:
        report["index_audit_before"] = index.audit_index(prepared, "clip", client)
        require(report["index_audit_before"] == manifest["audit"], "cold_private_audit_mismatch")
        encoder = CLIPEncoder(device="cpu", local_files_only=True)
        translator = mt.MarianVITranslator()
        baseline = TextSearchService(encoder, QdrantStore(client, collection_name=manifest["collection"],
                                                        config=index.index_config(prepared, "clip")))
        service = VITextSearchService(baseline, QueryProcessor(QueryProcessingConfig(enabled=True), translator))
        binding = verify_c5_binding(service, reference)
        wrapper = VIOODTextSearchService(service, binding=binding, config=OODConfig(enabled=True))
        for row in rows:
            started = time.perf_counter()
            try:
                result = wrapper.search_text(row["query"], {}, query_language="vi", candidate_limit=200)
                sample = {"query_id": row["query_id"], "status": "ok",
                    "elapsed_ms": (time.perf_counter() - started) * 1000,
                    "query_processing": asdict(result.raw.query), "versions": result.raw.candidates.versions.model_dump(),
                    "ranking": [h.model_dump() for h in result.raw.candidates.hits],
                    "decision": asdict(result.decision), "identity": expected_identity()}
            except Exception as error:
                sample = {"query_id": row["query_id"], "status": "error", "error_type": type(error).__name__,
                          "reason": getattr(error, "reason", "query_unavailable")}
            report["samples"].append(sample)
            with samples_path.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(sample, ensure_ascii=False, allow_nan=False) + "\n")
            print(f"{row['query_id']} {sample['status']}", flush=True)
            if sample["status"] != "ok":
                raise ValueError("query_failed_no_retry_see_preserved_samples")
        report["selection"] = operating_points(rows, report["samples"], protocol)
        report["index_audit_after"] = index.audit_index(prepared, "clip", client)
        report["accounting"] = {"retrieval_calls": len(rows), "clip_query_encodes": len(rows),
            "translator_generations": sum(not s["query_processing"]["cache_hit"] for s in report["samples"]),
            "asset_encodes": 0, "index_rebuilds": 0, "failed_queries": 0}
        require(report["accounting"]["translator_generations"] == 40, "translation_accounting_mismatch")
        report["worker_memory"] = process_memory(os.getpid())
        require(report["worker_memory"]["peak_rss_bytes"] <= protocol["budget"]["maximum_worker_peak_rss_bytes"], "worker_rss_cap_exceeded")
        write_json(output / "worker-report.json", report)
    finally:
        client.close()
        if not (output / "worker-report.json").exists():
            write_json(output / "partial-report.json", report)


def run(args):
    require(args.acknowledge_model_run and args.protocol_sha, "explicit_pinned_model_run_required")
    protocol, _ = read_protocol(args.protocol, args.protocol_sha)
    if args.source_sha is not None:
        require(len(args.source_sha) == 40 and all(c in "0123456789abcdef" for c in args.source_sha), "invalid_source_sha")
    output, reference = Path(args.output).resolve(), Path(args.index_root).resolve()
    require(output.is_relative_to((REPO / "data/processed/issue244").resolve())
            and not output.is_relative_to(reference) and not reference.is_relative_to(output), "separate_new_issue244_output_required")
    require(reference.is_dir() and (reference / "qdrant").is_dir(), "reference_missing")
    claim_path, claim, authorization_raw = plan_run_claim(args, protocol)
    checks = preflight(args)
    require(checks["ready"], "preflight_blocked_no_model_run")
    checks["source_files_sha256"] = {p: file_hash(REPO / p) for p in SOURCE_FILES}
    before = tree_hashes(reference)
    claim_path.parent.mkdir(parents=True, exist_ok=True)
    claim["claimed_at_utc"] = datetime.now(timezone.utc).isoformat()
    # Exclusive creation consumes this slot once, even if the worker later fails.
    write_json(claim_path, claim)
    output.mkdir(parents=True, exist_ok=False)
    checks["run_authorization"] = claim
    (output / "run-claim.json").write_bytes(claim_path.read_bytes())
    if authorization_raw is not None:
        (output / "additional-run-authorization.json").write_bytes(authorization_raw)
    write_json(output / "preflight.json", checks)
    # Preserve exact protocol bytes; the source pin refers to these bytes.
    (output / "protocol.json").write_bytes(Path(args.protocol).read_bytes())
    child_env = os.environ.copy()
    child_env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_IMPLICIT_TOKEN="1")
    command = [sys.executable, "-B", str(Path(__file__).resolve()), "run", "--_worker",
               "--protocol", str(Path(args.protocol).resolve()), "--protocol-sha", args.protocol_sha,
               "--index-root", str(reference), "--output", str(output), "--acknowledge-model-run"]
    if args.source_sha:
        command.extend(["--source-sha", args.source_sha])
    process = subprocess.Popen(command, cwd=REPO, env=child_env)
    monitored = supervise_worker(process, output, protocol["budget"])
    worker_report = strict_json((output / "worker-report.json").read_bytes()) if (output / "worker-report.json").exists() else None
    pid_receipt = strict_json((output / "worker-pid.json").read_bytes()) if (output / "worker-pid.json").exists() else {}
    rss_verified = bool(worker_report and monitored["worker_parent_chain_verified"]
        and pid_receipt.get("pid") == monitored["worker_pid"]
        and worker_report["worker_memory"]["pid"] == monitored["worker_pid"]
        and monitored["rss_measurements"] > 0
        and monitored["observed_peak_worker_rss_bytes"] >= worker_report["worker_memory"]["peak_rss_bytes"] * 0.95)
    receipt = {**monitored, "rss_crosscheck_passed": rss_verified,
        "reference_unchanged": before == tree_hashes(reference),
        "source_unchanged": checks["source_files_sha256"] == {p: file_hash(REPO / p) for p in SOURCE_FILES}}
    receipt["complete"] = (monitored["launcher_exit_code"] == 0 and monitored["worker_exit_code"] == 0
        and monitored["supervisor_failure"] is None and rss_verified
        and receipt["reference_unchanged"] and receipt["source_unchanged"])
    write_json(output / "supervisor.json", receipt)
    if not receipt["complete"]:
        write_json(output / "decision.json", {"decision": "keep_disabled", "reason": "incomplete_or_unverified_run",
                                               "calibration_metrics_usable": False})
        raise ValueError("validation_incomplete_keep_disabled_see_preserved_receipts")
    report = {**worker_report, "supervisor": receipt, "samples_sha256": file_hash(output / "samples.jsonl"),
              "queries_sha256": protocol["queries_sha256"], "receipt_sha256": protocol["receipt_sha256"],
              "limitations": ["validation_only_40_intents", "known_positive_recall_for_partially_judged_id",
                              "not_http_ui_or_independent_test", "not_generic_no_relevant_asset_detector"]}
    report["run_authorization"] = checks["run_authorization"]
    write_json(output / "report.json", report)
    threshold = report["selection"]["selected_threshold"]
    candidate = {"schema": "issue244-vi-c5-ood-policy-v1", "policy_version": POLICY_VERSION,
                 "signal_version": SIGNAL_VERSION, "status": "validated_candidate" if threshold is not None else "disabled_pending_validation",
                 "threshold": threshold, "identity": expected_identity(),
                 "validation_report_sha256": file_hash(output / "report.json") if threshold is not None else None}
    write_json(output / "policy-candidate.json", candidate)
    print(json.dumps({"status": "validation_complete", "decision": report["selection"]["decision"],
                      "report_sha256": file_hash(output / "report.json"),
                      "candidate_policy_sha256": file_hash(output / "policy-candidate.json"), "default_changed": False}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["lock", "preflight", "run"])
    parser.add_argument("--protocol", type=Path, default=TEMPLATE)
    parser.add_argument("--protocol-sha")
    parser.add_argument("--index-root", type=Path, default=REPO / "data/processed/issue218/recovery-01/clip")
    parser.add_argument("--queries", type=Path)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--source-sha")
    parser.add_argument("--acknowledge-model-run", action="store_true")
    parser.add_argument("--additional-run-01", action="store_true",
                        help="Use exactly one extra slot authorized at issue244 comment8074276358; requires --output")
    parser.add_argument("--_worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.action == "lock":
        require(args.queries is not None and args.receipt is not None and args.output is not None,
                "lock_requires_queries_receipt_new_output")
        lock_inputs(args)
    elif args.action == "preflight":
        require(not args.additional_run_01 or args.output is not None, "additional_run_requires_output")
        print(json.dumps(preflight(args), ensure_ascii=False, indent=2))
    else:
        require(args.output is not None and args.protocol_sha, "run_requires_new_output_and_protocol_sha")
        worker(args) if args._worker else run(args)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(json.dumps({"status": "failed", "error_type": type(error).__name__,
                          "reason": str(error) if type(error) is ValueError else "operation_unavailable"}), file=sys.stderr)
        raise SystemExit(1)
