"""C5 plan/preflight/run; model construction chỉ ở đường run đã được giao."""

from contextlib import closing, nullcontext
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib.metadata import version
import ctypes
import gc
import json
from math import ceil
import os
from pathlib import Path
import platform
import re
import shutil
import sys
import time
import zipfile

from app.search import snapshot_index as index


PACKAGES = ("torch", "transformers", "tokenizers", "safetensors", "qdrant-client",
            "pydantic", "numpy", "pillow", "huggingface-hub", "portalocker")
SMOKE_CASES = (
    {"id": "chair", "query": "wooden chair", "filters": {}},
    {"id": "lamp-filter", "query": "table lamp", "filters": {"category": "furniture-home"}},
    {"id": "empty-filter", "query": "wooden chair", "filters": {"category": "__c5_no_match__"}},
)
ENCODE_KEYS = ("clip_asset_images", "e5_asset_passages", "clip_text_smoke_encodes",
               "e5_text_smoke_encodes", "clip_image_smoke_encodes", "smoke_search_attempts")
INITIAL_SCOPE = "one C5 CLIP/E5 build and seven smoke searches"
RECOVERY_SCOPE = "one C5 recovery using existing CLIP vectors, E5 build and seven smoke searches"


def now():
    return datetime.now(timezone.utc).isoformat()


def file_hash(path):
    from hashlib import sha256
    value = sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def resource_state():
    """Đọc RAM/RSS không import torch hoặc thêm dependency."""
    if os.name == "nt":
        from ctypes import wintypes

        class Memory(ctypes.Structure):
            _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [
                (name, ctypes.c_ulonglong) for name in ("total", "available", "page_total", "page_free",
                                                       "virtual_total", "virtual_free", "extended")]

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in ("peak_working_set", "working_set", "peak_paged", "paged",
                                                    "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")]

        memory, counters = Memory(), Counters()
        memory.length, counters.cb = ctypes.sizeof(memory), ctypes.sizeof(counters)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        psapi.GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD)
        index.require(kernel.GlobalMemoryStatusEx(ctypes.byref(memory)), "ram_inventory_failed")
        index.require(psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb),
                      "rss_inventory_failed")
        return {"physical_total_bytes": memory.total, "physical_available_bytes": memory.available,
                "process_peak_rss_bytes": counters.peak_working_set}
    import resource
    total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    available = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_AVPHYS_PAGES")
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {"physical_total_bytes": total, "physical_available_bytes": available,
            "process_peak_rss_bytes": peak if sys.platform == "darwin" else peak * 1024}


def output_path(repo, output):
    output, allowed = Path(output).resolve(), (Path(repo) / "data/processed/issue218").resolve()
    index.require(output.is_relative_to(allowed) and output != allowed and not output.exists(),
                  "output_must_be_new_under_issue218")
    return output


def source_hashes(repo):
    paths = set()
    for folder in ("backend/app/search", "backend/app/embedding", "backend/app/schemas", "evaluation"):
        paths.update((repo / folder).rglob("*.py"))
    paths.update(repo / name for name in ("scripts/run_issue218_indexes.py", "scripts/prepare_issue218_inputs.py",
                 "scripts/build_metadata_corpus.py", "backend/app/ingestion/source_adapter.py", "backend/requirements.txt"))
    return {path.relative_to(repo).as_posix(): file_hash(path) for path in sorted(paths)}


def protected_paths(repo):
    roots = [repo / name for name in ("data/manifests", "data/benchmark", "evaluation/configs",
             "evaluation/results", "docs/evidence", "docs/evaluation", "docs/configs")]
    roots += [path for path in (repo / "data/processed").glob("issue*")
              if path.name != "issue218" and path.is_dir()]
    files, storages = set(), set()
    for root in roots:
        for path in root.rglob("*"):
            index.require(not path.is_symlink() and path.resolve().is_relative_to(repo), "external_protected_member")
            if not path.is_file() or path.name == ".lock":
                continue
            if path.name == ".env" or path.name.startswith(".env."):
                continue
            index.require(not path.name.endswith(("-wal", "-shm", "-journal")), "protected_storage_has_writer_sidecar")
            files.add(path)
            if path.name == "meta.json" and path.parent.name == "qdrant":
                storages.add(path.parent.parent)
    return sorted(files), sorted(storages)


def protected_hashes(repo):
    files, _ = protected_paths(repo)
    return {path.relative_to(repo).as_posix(): file_hash(path) for path in files}


def cache_hashes(cache_root):
    cache_root = Path(cache_root).resolve()
    result = {}
    for profile, (model, revision, *_rest) in index.PROFILES.items():
        snapshot = cache_root / ("models--" + model.replace("/", "--")) / "snapshots" / revision
        required = ["config.json", "tokenizer_config.json", "special_tokens_map.json"]
        if profile == "clip":
            required += ["preprocessor_config.json", "vocab.json", "merges.txt", "pytorch_model.bin"]
            optional = ["tokenizer.json"]
            # Pin the existing CLIP .bin used in the accepted local cache; do not silently switch weights.
            index.require(not (snapshot / "model.safetensors").exists(), "unexpected_clip_safetensors_override")
        else:
            required += ["tokenizer.json", "model.safetensors"]
            optional = ["sentencepiece.bpe.model"]
        names = required + [name for name in optional if (snapshot / name).is_file()]
        for name in names:
            path = snapshot / name
            index.require(path.is_file() and path.stat().st_size > 0
                          and path.resolve().is_relative_to(cache_root), "cache_missing_empty_or_external")
        result[profile] = {"model_id": model, "revision": revision, "snapshot": str(snapshot),
                           "files": {name: {"bytes": (snapshot / name).stat().st_size,
                                            "sha256": file_hash(snapshot / name)} for name in names}}
    return result


def package_inventory(repo):
    pins = dict(re.findall(r"^([A-Za-z0-9_-]+)==([^\s;]+)",
                          (repo / "backend/requirements.txt").read_text(encoding="utf-8"), flags=re.M))
    installed = {name: version(name) for name in PACKAGES}
    index.require(all(installed[name] == pins.get(name) for name in PACKAGES), "package_lock_mismatch")
    return installed


def origin_tree(root):
    """Hash cold partial outputs; không mở Qdrant client hoặc đọc secret files."""
    root = Path(root).resolve()
    files, storages = [], set()
    for path in root.rglob("*"):
        index.require(not path.is_symlink() and path.resolve().is_relative_to(root), "external_origin_member")
        if not path.is_file() or path.name == ".lock":
            continue
        index.require(path.name != ".env" and not path.name.startswith(".env."), "unexpected_secret_in_origin")
        index.require(not path.name.endswith(("-wal", "-shm", "-journal")), "origin_has_writer_sidecar")
        files.append(path)
        if path.name == "meta.json" and path.parent.name == "qdrant":
            storages.add(path.parent.parent)
    return files, sorted(storages)


def origin_inventory(repo, prepared, origin_root, expected_summary_sha256, *, acquire_locks=True):
    from evaluation.ood_run import reference_locks
    from app.search.rebuild_audit import storage_hashes
    root = Path(origin_root).resolve()
    allowed = (Path(repo).resolve() / "data/processed/issue218").resolve()
    index.require(root.is_relative_to(allowed) and root != allowed and root.is_dir(), "unsafe_origin_path")
    index.require(file_hash(root / "run-summary.json") == expected_summary_sha256, "origin_summary_hash_mismatch")
    summary = json.loads(index.read_member(root, "run-summary.json"))
    original_plan = json.loads(index.read_member(root, "plan.json"))
    original_authorization = json.loads(index.read_member(root, "authorization-used.json"))
    failure = json.loads(index.read_member(root, "clip/failure.json"))
    used = {**dict.fromkeys(ENCODE_KEYS, 0), "clip_asset_images": index.ASSET_COUNT}
    index.require(summary.get("schema_version") == "issue218-run-summary-v1"
                  and summary.get("status") == "partial" and summary.get("error_code") == "idempotency_changed"
                  and index.json_bytes(summary.get("used")) == index.json_bytes(used)
                  and not summary.get("profiles") and not summary.get("smoke"), "origin_is_not_expected_partial_clip")
    index.require(all(summary.get(key) is True for key in ("references_preserved", "sources_preserved",
                  "cache_preserved", "inputs_preserved", "agreement_preserved")), "origin_preservation_not_proven")
    index.require(original_plan.get("prepared_config_sha256") == prepared.config_sha256
                  and original_plan.get("source_sha") == summary.get("source_sha")
                  and index.json_bytes(original_plan.get("budget")) == index.json_bytes(prepared.config["proposed_budget"])
                  and file_hash(root / "plan.json") == summary.get("plan_sha256")
                  and file_hash(root / "authorization-used.json") == summary.get("authorization_sha256"),
                  "origin_agreement_or_inputs_mismatch")
    index.require(original_authorization.get("approved_by") == "LLC536"
                  and original_authorization.get("single_run") is True
                  and original_authorization.get("scope") == INITIAL_SCOPE
                  and original_authorization.get("plan_sha256") == summary["plan_sha256"]
                  and re.fullmatch(r"[0-9a-f]{40}", summary.get("source_sha", "")), "origin_authorization_mismatch")
    index.require(failure.get("profile") == "clip" and failure.get("status") == "failed"
                  and failure.get("encoded") == index.ASSET_COUNT
                  and failure.get("asset_encode_attempts") == index.ASSET_COUNT
                  and failure.get("failed_batch_asset_ids") == [] and failure.get("retries") == 0
                  and not (root / "clip/index-manifest.json").exists(), "origin_clip_receipt_mismatch")
    journal_used = dict.fromkeys(ENCODE_KEYS, 0)
    for line in index.read_member(root, "budget-attempts.jsonl").splitlines():
        row = json.loads(line)
        key, count = row.get("kind"), row.get("attempted_objects")
        index.require(key in journal_used and type(count) is int and count > 0, "invalid_origin_budget_journal")
        journal_used[key] += count
        index.require(row.get("total") == journal_used[key], "origin_budget_journal_total_mismatch")
    index.require(journal_used == used, "origin_budget_journal_mismatch")
    attempted_ids = []
    for line in index.read_member(root, "clip/attempts.jsonl").splitlines():
        row = json.loads(line)
        index.require(row.get("profile") == "clip" and row.get("attempt") == "started", "invalid_origin_clip_journal")
        attempted_ids.extend(row["asset_ids"])
    index.require(attempted_ids == [row["asset_id"] for row in prepared.records], "origin_clip_attempt_ids_mismatch")
    start = datetime.fromisoformat(summary["started_at_utc"])
    finish = datetime.fromisoformat(summary["finished_at_utc"])
    index.require(start.tzinfo is not None and finish.tzinfo is not None, "origin_timestamps_require_timezone")
    elapsed = (finish - start).total_seconds()
    remaining_wall = original_plan["budget"]["max_wall_seconds"] - ceil(elapsed)
    index.require(elapsed > 0 and remaining_wall > 0, "origin_wall_budget_exhausted")
    index.load_prepared(root / "clip/inputs", expected_config_sha256=prepared.config_sha256)
    files, storages = origin_tree(root)
    index.require(root / "clip" in storages, "origin_clip_storage_missing")
    with reference_locks(storages) if acquire_locks else nullcontext():
        origin_hashes = {path.relative_to(root).as_posix(): file_hash(path) for path in sorted(files)}
        storage = storage_hashes(root / "clip/qdrant")
    return {"root": str(root), "summary_sha256": expected_summary_sha256,
            "source_sha": summary["source_sha"], "plan_sha256": summary["plan_sha256"],
            "authorization_sha256": summary["authorization_sha256"], "used": used,
            "elapsed_wall_seconds": elapsed, "remaining_wall_seconds": remaining_wall,
            "files_sha256": origin_hashes, "clip_storage_sha256": storage,
            "storage_roots": [str(path) for path in storages]}


def create_plan(repo, prepared_root, config_hash, cache_root, run_output, source_sha, *,
                reuse_clip_run=None, expected_origin_summary_sha256=None):
    """Inventory bytes/packages/resources only; no model/client construction."""
    from evaluation.ood_run import reference_locks
    repo = Path(repo).resolve()
    index.require(bool(re.fullmatch(r"[0-9a-f]{40}", source_sha)), "full_operator_source_sha_required")
    prepared = index.load_prepared(prepared_root, expected_config_sha256=config_hash)
    target = output_path(repo, run_output)
    index.require(not target.is_relative_to(prepared.root) and not prepared.root.is_relative_to(target), "output_overlaps_inputs")
    for name, pin in prepared.config["module_sha256"].items():
        index.require(file_hash(repo / name) == pin, "prepared_source_module_changed")
    index.require(not any(row.get("category") == "__c5_no_match__" for row in prepared.records), "smoke_sentinel_not_empty")
    _, storages = protected_paths(repo)
    with reference_locks(storages):
        references = protected_hashes(repo)
    origin = None
    budget = dict(prepared.config["proposed_budget"])
    if reuse_clip_run is not None:
        index.require(isinstance(expected_origin_summary_sha256, str)
                      and re.fullmatch(r"[0-9a-f]{64}", expected_origin_summary_sha256), "origin_external_summary_pin_required")
        origin = origin_inventory(repo, prepared, reuse_clip_run, expected_origin_summary_sha256)
        root = Path(origin["root"])
        index.require(not target.is_relative_to(root) and not root.is_relative_to(target), "recovery_output_overlaps_origin")
        budget["clip_asset_images"] = 0
        budget["max_wall_seconds"] = origin["remaining_wall_seconds"]
    return {"schema_version": "issue218-run-plan-v1", "status": "draft", "run_authorization": None,
            "created_at_utc": now(), "source_sha": source_sha, "source_sha_provenance": "operator_supplied",
            "repo": str(repo), "prepared_root": str(prepared.root), "prepared_config_sha256": config_hash,
            "run_output": str(target), "cache_root": str(Path(cache_root).resolve()),
            "budget": budget, "origin": origin, "smoke_cases": list(SMOKE_CASES),
            "source_sha256": source_hashes(repo), "packages": package_inventory(repo),
            "cache": cache_hashes(cache_root), "protected_sha256": references,
            "reference_storage_roots": [str(path) for path in storages],
            "environment": {"python": sys.version, "os": platform.system(), "release": platform.release(),
                            "machine": platform.machine(), "cpu_count": os.cpu_count()},
            "resources_observed": {**resource_state(), "disk_free_bytes": shutil.disk_usage(repo).free},
            "resource_policy": "check-before-after-load-encode-search-and-phase; no preemption of an in-flight call",
            "execution": {"models_loaded": False, "clients_opened": False, "benchmark_executed": False}}


def load_plan(path, expected_hash):
    raw = Path(path).read_bytes()
    index.require(index.digest(raw) == expected_hash, "plan_hash_mismatch")
    plan = json.loads(raw)
    index.require(plan.get("schema_version") == "issue218-run-plan-v1" and plan.get("status") == "draft"
                  and plan.get("run_authorization") is None and plan.get("source_sha_provenance") == "operator_supplied",
                  "unsupported_plan")
    return plan


def preflight(plan_path, expected_hash):
    plan = load_plan(plan_path, expected_hash)
    actual = create_plan(plan["repo"], plan["prepared_root"], plan["prepared_config_sha256"],
                         plan["cache_root"], plan["run_output"], plan["source_sha"],
                         reuse_clip_run=plan.get("origin", {}).get("root") if plan.get("origin") else None,
                         expected_origin_summary_sha256=plan["origin"]["summary_sha256"] if plan.get("origin") else None)
    for key in ("source_sha256", "packages", "cache", "protected_sha256", "reference_storage_roots",
                "budget", "smoke_cases", "environment", "origin"):
        index.require(index.json_bytes(actual[key]) == index.json_bytes(plan[key]), "plan_inventory_changed_" + key)
    resources = actual["resources_observed"]
    index.require(resources["disk_free_bytes"] >= plan["budget"]["required_free_disk_bytes"], "insufficient_disk")
    index.require(resources["physical_available_bytes"] >= 2 * 1024**3, "insufficient_available_ram")
    index.require(resources["process_peak_rss_bytes"] <= plan["budget"]["max_process_rss_bytes"], "rss_budget_exceeded")
    return {"status": "ready_for_explicit_assignment", "plan_sha256": expected_hash,
            "resources_observed": resources, "packages": actual["packages"],
            "protected_files": len(actual["protected_sha256"]), "model_calls": 0}, plan


class Budget:
    def __init__(self, limits, journal):
        self.limits, self.journal, self.started = limits, Path(journal), time.monotonic()
        self.used = dict.fromkeys(ENCODE_KEYS, 0)

    def guard(self):
        index.require(time.monotonic() - self.started <= self.limits["max_wall_seconds"], "wall_budget_exceeded")
        index.require(resource_state()["process_peak_rss_bytes"] <= self.limits["max_process_rss_bytes"], "rss_budget_exceeded")

    def consume(self, key, count):
        self.guard()
        index.require(key in self.used and type(count) is int and count > 0
                      and self.used[key] + count <= self.limits[key], "encode_or_search_budget_exceeded")
        self.used[key] += count
        with self.journal.open("ab") as stream:
            stream.write(index.json_bytes({"at_utc": now(), "kind": key, "attempted_objects": count,
                                           "total": self.used[key]}))


class CountedEncoder:
    def __init__(self, encoder, profile, budget):
        self.encoder, self.profile, self.budget, self.phase = encoder, profile, budget, "assets"

    def __getattr__(self, name):
        return getattr(self.encoder, name)

    def encode_images(self, images, *, batch_size):
        key = "clip_asset_images" if self.phase == "assets" else "clip_image_smoke_encodes"
        self.budget.consume(key, len(images))
        result = self.encoder.encode_images(images, batch_size=batch_size)
        self.budget.guard()
        return result

    def encode_passages(self, passages, *, batch_size):
        self.budget.consume("e5_asset_passages", len(passages))
        result = self.encoder.encode_passages(passages, batch_size=batch_size)
        self.budget.guard()
        return result

    def encode_text(self, text):
        self.budget.consume(self.profile + "_text_smoke_encodes", 1)
        result = self.encoder.encode_text(text)
        self.budget.guard()
        return result


@dataclass(frozen=True)
class E5SmokeRetrieval:
    candidate_limit: int = 10
    exact: bool = True
    score_threshold: None = None
    score_roundoff_tolerance: float = 1e-6
    config_version: str = "issue218-e5-exact-all-filtered-v1-k10"


def predict_transition(prepared, profile, client):
    """Cùng cosine float64 transition của Qdrant local sau reopen, đủ 1.000 points."""
    import numpy as np
    config = index.index_config(prepared, profile)
    store = index.QdrantStore(client, collection_name=prepared.config["profiles"][profile]["collection"], config=config)
    records, offset = [], None
    while True:
        page, offset = client.scroll(store.collection_name, limit=256, offset=offset, with_vectors=True, with_payload=True)
        records.extend({"point_id": str(p.id), "payload": p.payload, "vector": p.vector} for p in page)
        index.require(len(records) <= index.ASSET_COUNT, "smoke_scroll_overflow")
        if offset is None:
            break
        index.require(page, "smoke_invalid_scroll")
    index.require(len(records) == index.ASSET_COUNT, "smoke_point_count_mismatch")
    vectors = np.array([r["vector"][store.vector_name] for r in records], dtype=np.float64)
    vectors /= np.linalg.norm(vectors, axis=-1)[:, np.newaxis]
    predicted = [{**r, "vector": {store.vector_name: v.tolist()}} for r, v in zip(records, vectors, strict=True)]
    predicted.sort(key=lambda item: item["point_id"])
    return {"asset_count": index.ASSET_COUNT, "point_count": index.ASSET_COUNT,
            "point_payload_vector_sha256": index.digest(index.json_bytes(predicted))}


def smoke(prepared, profile, encoder, storage, budget, journal, *, observations=None):
    from app.schemas.text_search import TextSearchFilters
    from app.search.filters import build_qdrant_filter
    from app.search.image_search import ImageSearchService
    from app.search.text_search import TextSearchService
    from app.search.vector_search import search_by_vector
    config = index.index_config(prepared, profile)
    rows = observations if observations is not None else []
    encoder.phase = "smoke"
    with closing(index.QdrantClient(path=str(storage))) as client:
        store = index.QdrantStore(client, collection_name=prepared.config["profiles"][profile]["collection"], config=config)
        cases = list(SMOKE_CASES) + ([{"id": "image-first-candidate", "filters": {}, "image": True}] if profile == "clip" else [])
        for case in cases:
            budget.consume("smoke_search_attempts", 1)
            started = {"profile": profile, "case_id": case["id"], "status": "attempt_started"}
            with Path(journal).open("ab") as stream:
                stream.write(index.json_bytes(started))
            filters = TextSearchFilters.model_validate(case["filters"])
            before = index.audit_index(prepared, profile, client)
            predicted = predict_transition(prepared, profile, client)
            query_filter = build_qdrant_filter(filters)
            count = client.count(store.collection_name, count_filter=query_filter, exact=True).count
            matching, cursors, offset = set(), set(), None
            while True:
                budget.guard()
                page, offset = client.scroll(store.collection_name, scroll_filter=query_filter,
                                             limit=256, offset=offset, with_payload=True, with_vectors=False)
                matching.update(point.payload["asset_id"] for point in page)
                index.require(len(matching) <= index.ASSET_COUNT, "smoke_filtered_count_overflow")
                if offset is None:
                    break
                index.require(page and str(offset) not in cursors, "smoke_filtered_scroll_invalid")
                cursors.add(str(offset))
            index.require(len(matching) == count, "smoke_filtered_count_mismatch")
            try:
                if case.get("image"):
                    content = index.read_member(prepared.root, prepared.ready[0]["image_path"])
                    result = ImageSearchService(encoder, store).search_image(content, filters, candidate_limit=10)
                elif profile == "clip":
                    result = TextSearchService(encoder, store).search_text(case["query"], filters, candidate_limit=10)
                else:
                    result = search_by_vector(encoder, store, lambda: encoder.encode_text(case["query"]), filters, E5SmokeRetrieval())
                ids = [hit.asset_id for hit in result.hits]
                index.require(len(ids) == len(set(ids)) == min(10, count), "smoke_result_count_or_duplicate")
                index.require(set(ids) <= {row["asset_id"] for row in prepared.records}, "smoke_id_outside_snapshot")
                index.require(set(ids) <= matching, "smoke_filter_violation")
                index.require(case["id"] != "empty-filter" or not ids, "smoke_empty_contract_failed")
                index.require(index.audit_index(prepared, profile, client) == (predicted if ids else before),
                              "unexpected_cosine_transition")
                row = {**started, "status": "success" if ids else "valid_empty", "filters": case["filters"],
                       "hits": [hit.model_dump() for hit in result.hits], "versions": result.versions.model_dump()}
            except Exception as error:
                error_row = {**started, "status": "error", "error_type": type(error).__name__}
                with Path(journal).open("ab") as stream:
                    stream.write(index.json_bytes(error_row))
                rows.append(error_row)
                raise
            with Path(journal).open("ab") as stream:
                stream.write(index.json_bytes(row))
            rows.append(row)
            budget.guard()
    return rows


def load_encoder(profile):
    if profile == "clip":
        from app.embedding.clip_encoder import CLIPEncoder
        return CLIPEncoder(device="cpu", local_files_only=True)
    from app.embedding.e5_encoder import E5Encoder
    return E5Encoder(device="cpu", local_files_only=True)


def check_authorization(path, expected_hash, plan_hash, *, expected_scope=INITIAL_SCOPE):
    raw = Path(path).read_bytes()
    index.require(index.digest(raw) == expected_hash, "authorization_hash_mismatch")
    value = json.loads(raw)
    index.require(value.get("schema_version") == "issue218-run-authorization-v1"
                  and value.get("plan_sha256") == plan_hash and value.get("approved_by") == "LLC536"
                  and value.get("single_run") is True and isinstance(value.get("assignment_reference"), str)
                  and value["assignment_reference"].strip()
                  and value.get("scope") == expected_scope, "explicit_assignment_required")
    return raw


def package_handoff(output, summary, checkpoint=lambda: None):
    checkpoint()
    selected = [p for p in output.rglob("*") if p.is_file() and p.name != ".lock"
                and p.relative_to(output).as_posix() != "run-summary.json" and not p.name.startswith("handoff")
                and "private-copies" not in p.relative_to(output).parts
                and "idempotency" not in p.relative_to(output).parts]
    hashes = {}
    for path in selected:
        checkpoint()
        hashes[path.relative_to(output).as_posix()] = file_hash(path)
    summary_bytes = index.json_bytes(summary)
    hashes["run-summary.json"] = index.digest(summary_bytes)
    checksums = "".join(f"{checksum}  {name}\n" for name, checksum in sorted(hashes.items()))
    temporary, archive = output / "handoff.zip.partial", output / "handoff.zip"
    with zipfile.ZipFile(temporary, "x", compression=zipfile.ZIP_DEFLATED) as package:
        for path in sorted(selected):
            checkpoint()
            package.write(path, path.relative_to(output).as_posix())
        package.writestr("run-summary.json", summary_bytes)
        package.writestr("CHECKSUMS.sha256", checksums.encode("utf-8"))
    with zipfile.ZipFile(temporary) as package:
        index.require(package.testzip() is None, "handoff_zip_integrity_failed")
        from hashlib import sha256
        for name, expected in hashes.items():
            checkpoint()
            value = sha256()
            with package.open(name) as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    value.update(chunk)
            index.require(value.hexdigest() == expected, "handoff_zip_checksum_mismatch")
    checkpoint()
    temporary.rename(archive)
    with (output / "handoff.sha256").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(f"{file_hash(archive)}  handoff.zip\n")
    return file_hash(archive)


def require_fresh_process():
    index.require("transformers" not in sys.modules and "huggingface_hub.constants" not in sys.modules,
                  "run_requires_fresh_python_process")


def initialize_torch():
    import torch
    torch.set_num_threads(4)
    torch.set_num_interop_threads(4)
    torch.manual_seed(0)


def run(plan_path, plan_hash, authorization_path, authorization_hash, *, execute=False):
    from evaluation.ood_run import reference_locks
    from app.search.rebuild_audit import storage_hashes
    index.require(execute is True, "explicit_run_flag_required")
    candidate = load_plan(plan_path, plan_hash)
    authorization = check_authorization(authorization_path, authorization_hash, plan_hash,
                    expected_scope=RECOVERY_SCOPE if candidate.get("origin") else INITIAL_SCOPE)
    report, plan = preflight(plan_path, plan_hash)
    require_fresh_process()
    repo, output = Path(plan["repo"]), output_path(plan["repo"], plan["run_output"])
    prepared = index.load_prepared(plan["prepared_root"], expected_config_sha256=plan["prepared_config_sha256"])
    approved_plan = Path(plan_path).read_bytes()
    index.require(index.digest(approved_plan) == plan_hash, "plan_changed_after_preflight")
    output.mkdir(parents=True, exist_ok=False)
    (output / "plan.json").write_bytes(approved_plan)
    (output / "authorization-used.json").write_bytes(authorization)
    index.write_json(output / "preflight.json", report)
    budget = Budget(plan["budget"], output / "budget-attempts.jsonl")
    summary = {"schema_version": "issue218-run-summary-v1", "status": "partial", "started_at_utc": now(),
               "plan_sha256": plan_hash, "authorization_sha256": authorization_hash,
               "source_sha": plan["source_sha"], "source_sha_provenance": "operator_supplied",
               "profiles": {}, "smoke": [], "budget": plan["budget"], "benchmark_executed": False,
               "origin": plan.get("origin"), "model_load_attempts": {"clip": 0, "e5": 0}}
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false",
                      HF_HUB_CACHE=plan["cache_root"], HUGGINGFACE_HUB_CACHE=plan["cache_root"],
                      TRANSFORMERS_CACHE=plan["cache_root"])
    try:
        roots = plan["reference_storage_roots"] + (plan["origin"]["storage_roots"] if plan.get("origin") else [])
        with reference_locks(roots):
            try:
                index.require(protected_hashes(repo) == plan["protected_sha256"], "references_changed_before_run")
                index.require(file_hash(plan_path) == plan_hash and file_hash(authorization_path) == authorization_hash,
                              "agreement_changed_before_run")
                initialize_torch()
                provenance = {"source_sha": plan["source_sha"], "source_sha_provenance": "operator_supplied",
                              "module_sha256": plan["source_sha256"], "package_versions": plan["packages"]}
                for profile in ("clip", "e5"):
                    budget.guard()
                    destination = output / profile
                    reused_clip = profile == "clip" and plan.get("origin") is not None
                    if reused_clip:
                        origin = plan["origin"]
                        current_origin = origin_inventory(repo, prepared, origin["root"], origin["summary_sha256"],
                                                          acquire_locks=False)
                        index.require(current_origin == origin, "origin_changed_before_recovery")
                        for name in ("run-summary.json", "plan.json", "authorization-used.json",
                                     "budget-attempts.jsonl", "clip/failure.json", "clip/attempts.jsonl"):
                            content = index.read_member(origin["root"], name)
                            index.require(index.digest(content) == origin["files_sha256"][name], "origin_evidence_changed")
                            target = output / "origin-evidence" / name
                            target.parent.mkdir(parents=True, exist_ok=True)
                            with target.open("xb") as stream:
                                stream.write(content)
                        manifest = index.adopt_partial_clip(prepared, Path(origin["root"]) / "clip", destination,
                            origin=origin, provenance=provenance, checkpoint=budget.guard)
                        summary["profiles"][profile] = {"status": "recovered_smoke_pending",
                            "asset_count": manifest["asset_count"],
                            "index_manifest_sha256": file_hash(destination / "index-manifest.json")}
                        budget.guard()
                    summary["model_load_attempts"][profile] += 1
                    encoder = CountedEncoder(load_encoder(profile), profile, budget)
                    budget.guard()
                    if not reused_clip:
                        manifest = index.build_index(prepared, profile, encoder, destination, provenance=provenance,
                            before_encode=lambda kind, ids: budget.guard())
                    original = storage_hashes(destination / "qdrant")
                    summary["profiles"][profile] = {"status": "built_smoke_pending", "asset_count": manifest["asset_count"],
                         "index_manifest_sha256": file_hash(destination / "index-manifest.json"),
                         "storage_sha256": original}
                    copy = output / "private-copies" / profile
                    shutil.copytree(destination / "qdrant", copy, ignore=shutil.ignore_patterns(".lock"))
                    index.require(storage_hashes(copy) == original, "private_copy_mismatch")
                    smoke(prepared, profile, encoder, copy, budget, output / "smoke.jsonl", observations=summary["smoke"])
                    index.require(storage_hashes(destination / "qdrant") == original, "built_storage_changed_during_smoke")
                    summary["profiles"][profile]["status"] = "passed"
                    del encoder
                    gc.collect()
                    budget.guard()
                index.require(all(budget.used[key] == plan["budget"][key] for key in ENCODE_KEYS), "run_budget_incomplete")
            finally:
                summary["references_preserved"] = protected_hashes(repo) == plan["protected_sha256"]
                summary["sources_preserved"] = source_hashes(repo) == plan["source_sha256"]
                summary["cache_preserved"] = cache_hashes(plan["cache_root"]) == plan["cache"]
                summary["inputs_preserved"] = index.load_prepared(prepared.root,
                    expected_config_sha256=prepared.config_sha256).config_sha256 == prepared.config_sha256
                summary["agreement_preserved"] = (file_hash(plan_path) == plan_hash
                                                    and file_hash(authorization_path) == authorization_hash)
                if plan.get("origin"):
                    origin = plan["origin"]
                    summary["origin_preserved"] = origin_inventory(repo, prepared, origin["root"],
                        origin["summary_sha256"], acquire_locks=False) == origin
                else:
                    summary["origin_preserved"] = True
                index.require(all(summary[key] for key in ("references_preserved", "sources_preserved",
                              "cache_preserved", "inputs_preserved", "agreement_preserved", "origin_preserved")), "preservation_audit_failed")
        budget.guard()
        summary["status"] = "complete"
    except Exception as error:
        summary["status"] = "partial"
        summary["error_type"] = type(error).__name__
        if isinstance(error, ValueError) and re.fullmatch(r"[a-z0-9_]+", str(error)):
            summary["error_code"] = str(error)
    inherited = plan["origin"]["used"] if plan.get("origin") else dict.fromkeys(ENCODE_KEYS, 0)
    summary.update(finished_at_utc=now(), used=budget.used,
                   aggregate_used={key: budget.used[key] + inherited[key] for key in ENCODE_KEYS},
                   resources_observed=resource_state())
    zip_hash = None
    if summary["status"] == "complete":
        try:
            zip_hash = package_handoff(output, summary, budget.guard)
        except Exception as error:
            summary.update(status="partial", error_type=type(error).__name__, error_code="handoff_packaging_failed")
    index.write_json(output / "run-summary.json", summary)
    return {**summary, "handoff_zip_sha256": zip_hash}
