"""C4 guarded orchestration around existing services; imports no model at module load."""

from contextlib import ExitStack, closing, contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import re
import sys
import time

from evaluation.model_comparison import member, write_json
from evaluation.ood_review import FROZEN_SHA256
from evaluation.ood_threshold import check_lock, classify, file_hash, observation_from_result


def now():
    return datetime.now(timezone.utc).isoformat()


def budget_for(protocol, count):
    expected = {"clip_service_calls": count, "c3_service_calls": count,
                "max_clip_query_encodes": 2 * count, "max_e5_query_encodes": count,
                "retries": 0, "extra_warmup_queries": 0, "rebuilds": 0,
                "model_or_dataset_downloads": 0, "device": "cpu", "torch_threads": 4,
                "torch_interop_threads": 4, "seed": 0}
    actual = protocol["run_authorization"].get("budget")
    # Typed JSON comparison rejects booleans/floats masquerading as integer counts.
    if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("approved_run_budget_missing_or_mismatch")
    if protocol.get("frozen_artifact_sha256") != FROZEN_SHA256:
        raise ValueError("frozen_artifact_pin_mismatch")
    if (protocol.get("tie_break") != ["ood_false_acceptance_asc", "id_false_rejection_asc", "ndcg10_desc", "threshold_asc"]
            or type(protocol.get("max_execution_errors_for_use")) is not int
            or protocol["max_execution_errors_for_use"] != 0):
        raise ValueError("unsupported_selection_or_error_policy")
    return expected


def output_path(repo, output):
    output = Path(output).resolve()
    allowed = (Path(repo).resolve() / "data/processed/issue209").resolve()
    if output == allowed or not output.is_relative_to(allowed) or output.exists():
        raise ValueError("output_must_be_new_under_data_processed_issue209")
    return output


def cache_inventory(cache_root, bindings):
    result = {}
    for name, binding in zip(("clip", "e5"), bindings, strict=True):
        snapshot = Path(cache_root) / ("models--" + binding.model_id.replace("/", "--")) / "snapshots" / binding.model_revision
        required = ["config.json", "tokenizer_config.json", "special_tokens_map.json"]
        if name == "clip":
            required += ["preprocessor_config.json", "vocab.json", "merges.txt"]
        else:
            required += ["tokenizer.json"]
        weights = ["model.safetensors"] if name == "e5" else ["model.safetensors", "pytorch_model.bin"]
        found_weights = [f for f in weights if (snapshot / f).is_file() and (snapshot / f).stat().st_size]
        missing = [f for f in required if not (snapshot / f).is_file() or not (snapshot / f).stat().st_size]
        if not found_weights:
            missing.append("weights:" + "|".join(weights))
        files = required + found_weights
        # Metadata only at preflight; full cache hashes are recorded in the authorized run.
        result[name] = {"model_id": binding.model_id, "revision": binding.model_revision,
                        "missing": missing, "files": {f: (snapshot / f).stat().st_size for f in files
                                                     if (snapshot / f).is_file()}, "snapshot": str(snapshot)}
    return result


def preflight(repo, protocol_path, queries_path, expected_hash, cache_root):
    """Read bytes/cache metadata only; refuses drafts before importing backend/runtime."""
    repo = Path(repo).resolve()
    candidate_path = repo / "data/manifests/objaverse_200.json"
    protocol, queries, candidates = check_lock(protocol_path, queries_path, candidate_path,
                                             expected_protocol_sha256=expected_hash)
    budget = budget_for(protocol, len(queries))
    from app.search.frozen_retrieval_config import load_frozen_config
    from app.search.rebuild_audit import storage_hashes

    frozen = load_frozen_config(repo / "evaluation/configs/issue114-w6-retrieval.frozen.json",
                               expected_sha256=FROZEN_SHA256, repo_root=repo, verify_local_inputs=True)
    if set(frozen.candidate_asset_ids) != candidates:
        raise ValueError("candidate_universe_mismatch")
    # Compare all binding fields before any model is loaded, not just config names.
    for name, pins in (("clip", frozen.source_bindings[:1]), ("rrf", frozen.source_bindings)):
        identity = protocol["profiles"][name]["identity"]
        if (identity["candidate_snapshot"] != frozen.source_bindings[0].dataset_snapshot
                or identity["source_manifest_sha256"] != frozen.source_bindings[0].source_manifest_sha256
                or len(identity["sources"]) != len(pins)):
            raise ValueError("profile_frozen_binding_mismatch")
        for actual, pin in zip(identity["sources"], pins, strict=True):
            if any(actual.get(key) != value for key, value in asdict(pin).items()):
                raise ValueError("profile_frozen_binding_mismatch")
    storage = {name: storage_hashes(root / "qdrant") for name, root in
               (("clip", frozen.clip_index_root), ("e5", frozen.e5_index_root))}
    locks_present = all((root / "qdrant/.lock").is_file() for root in
                        (frozen.clip_index_root, frozen.e5_index_root))
    cache = cache_inventory(cache_root, frozen.source_bindings)
    artifact = json.loads((repo / "evaluation/configs/issue114-w6-retrieval.frozen.json").read_bytes())
    packages = artifact["validation_evidence"]["recorded_runtime"]["package_versions"]
    installed = {package: version(package) for package in packages}
    mismatches = {p: {"expected": packages[p], "actual": installed[p]}
                  for p in packages if packages[p] != installed[p]}
    data = {"status": "ready_for_explicit_run" if locks_present and not mismatches
            and not any(item["missing"] for item in cache.values()) else "blocked",
            "models_loaded": False, "reference_qdrant_opened": False, "benchmark_executed": False,
            "protocol_sha256": expected_hash, "queries_sha256": file_hash(queries_path),
            "budget": budget, "cache": cache, "packages": installed,
            "package_mismatches": mismatches, "reference_storage_hashes": storage,
            "reference_lock_files_present": locks_present,
            "writer_lock_check": "deferred_until_explicit_run; presence alone does not prove quiescence"}
    return data, protocol, queries, candidates, frozen


@contextmanager
def reference_locks(roots):
    """Hold Qdrant-compatible OS locks using existing .lock files, with no byte writes."""
    import portalocker

    with ExitStack() as stack:
        for root in sorted({Path(p).resolve() for p in roots}):
            path = root / "qdrant/.lock"
            if not path.is_file() or path.is_symlink():
                raise ValueError("missing_or_external_reference_lock")
            stream = stack.enter_context(path.open("rb"))
            try:
                portalocker.lock(stream, portalocker.LockFlags.EXCLUSIVE | portalocker.LockFlags.NON_BLOCKING)
            except portalocker.exceptions.LockException:
                raise ValueError("reference_storage_in_use") from None
            stack.callback(portalocker.unlock, stream)
        yield


class CountedEncoder:
    """Enforce the approved encode budget, including attempts that raise."""

    def __init__(self, encoder, limit):
        self.encoder, self.limit, self.calls = encoder, limit, 0

    def __getattr__(self, name):
        return getattr(self.encoder, name)

    def encode_text(self, query):
        if self.calls >= self.limit:
            raise ValueError("query_encode_budget_exhausted")
        self.calls += 1
        return self.encoder.encode_text(query)


def build_services(frozen, copies, budget, stack):
    """The only model/client construction path; called after locked-input/run gates."""
    import torch
    from qdrant_client import QdrantClient
    from app.embedding.clip_encoder import CLIPEncoder
    from app.embedding.e5_encoder import E5Encoder
    from app.search.experimental_text_search import CLIPTextSource
    from app.search.frozen_text_search import create_frozen_text_search_service

    torch.set_num_threads(budget["torch_threads"])
    torch.set_num_interop_threads(budget["torch_interop_threads"])
    torch.manual_seed(budget["seed"])
    clip = CountedEncoder(CLIPEncoder(device="cpu", local_files_only=True), budget["max_clip_query_encodes"])
    e5 = CountedEncoder(E5Encoder(device="cpu", local_files_only=True), budget["max_e5_query_encodes"])
    for encoder in (clip, e5):
        if encoder.model.config._commit_hash != encoder.revision:
            raise ValueError("resolved_model_revision_mismatch")
        if any(p.is_floating_point() and p.dtype != torch.float32 for p in encoder.model.parameters()):
            raise ValueError("model_dtype_mismatch")
    clients = {name: stack.enter_context(closing(QdrantClient(path=str(root / "qdrant"),
                 force_disable_check_same_thread=True))) for name, root in copies.items()}
    solo = CLIPTextSource(clip, clients["clip_only"], copies["clip_only"], input_root=frozen.clip_input_root)
    if (tuple(solo.asset_ids) != frozen.candidate_asset_ids
            or any(getattr(solo.provenance(200), key) != value
                   for key, value in asdict(frozen.source_bindings[0]).items())):
        raise ValueError("clip_candidate_universe_mismatch")
    fusion = create_frozen_text_search_service(frozen=frozen, clip_encoder=clip,
        clip_client=clients["fusion_clip"], e5_encoder=e5, e5_client=clients["fusion_e5"],
        clip_index_root=copies["fusion_clip"], clip_input_root=frozen.clip_input_root,
        e5_index_root=copies["fusion_e5"])
    return {"clip": solo, "rrf": fusion}, {"clip": clip, "e5": e5}


def collect(queries, profiles, services, candidates, on_observation, on_attempt=None):
    """Exactly one service attempt per query/profile, zero retries or warm-up calls."""
    from pydantic import ValidationError
    from app.search.vector_search import SearchUnavailableError

    rows, calls = {name: [] for name in profiles}, {name: 0 for name in profiles}
    for name in ("clip", "rrf"):
        for query in queries:
            calls[name] += 1
            if on_attempt is not None:
                on_attempt(name, query["query_id"])
            started = time.perf_counter()
            try:
                result = services[name].search_text(query["query"], {})
            except SearchUnavailableError as error:
                reason = error.reason
                row = {"query_id": query["query_id"], "status": "dependency_error",
                       "reason_code": reason if isinstance(reason, str) and re.fullmatch(r"[a-z0-9_]+", reason)
                       else "dependency_unavailable"}
            except ValidationError:
                row = {"query_id": query["query_id"], "status": "invalid_input", "reason_code": "request_validation_failed"}
            else:
                row = observation_from_result(query["query_id"], result, profiles[name])
                classify(row, profiles[name], None)
                if any(hit["asset_id"] not in candidates for hit in row["hits"]):
                    raise ValueError("hit_outside_candidate_snapshot")
            row["elapsed_ms"] = (time.perf_counter() - started) * 1000
            rows[name].append(row)
            on_observation(name, row)
    return rows, calls


def source_hashes(repo):
    paths = {p for directory in ("backend/app/search", "backend/app/embedding", "backend/app/schemas")
             for p in (repo / directory).glob("*.py")}
    paths.update(repo / p for p in ("evaluation/ood_run.py", "evaluation/ood_threshold.py",
                  "evaluation/ood_review.py", "scripts/run_issue209_thresholds.py"))
    return {p.relative_to(repo).as_posix(): file_hash(p) for p in sorted(paths)}


def require_fresh_process():
    if "transformers" in sys.modules or "huggingface_hub.constants" in sys.modules:
        raise ValueError("run_requires_fresh_python_process")


def run(repo, output, protocol_path, queries_path, expected_hash, cache_root, source_sha):
    """Explicit run only: immutable new output, private copies and finally audits."""
    if not re.fullmatch(r"[0-9a-f]{40}", source_sha):
        raise ValueError("full_user_supplied_source_sha_required")
    repo = Path(repo).resolve()
    output = output_path(repo, output)
    data, protocol, queries, candidates, frozen = preflight(repo, protocol_path, queries_path, expected_hash, cache_root)
    if data["status"] != "ready_for_explicit_run":
        raise ValueError("preflight_not_ready")
    # Pin both HF loaders to the same local cache before importing transformers.
    require_fresh_process()
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false",
                      HF_HUB_CACHE=str(Path(cache_root).resolve()), HUGGINGFACE_HUB_CACHE=str(Path(cache_root).resolve()))
    from app.search.rebuild_audit import copy_reference, storage_hashes

    roots = {"clip": frozen.clip_index_root, "e5": frozen.e5_index_root}
    summary = {"schema_version": "issue209-run-summary-v1", "status": "blocked", "started_at_utc": now(),
               "protocol_sha256": expected_hash, "queries_sha256": file_hash(queries_path),
               "source_sha": source_sha, "source_sha_provenance": "user supplied; runner never invokes Git",
               "source_hashes": source_hashes(repo), "environment": {"python": sys.version,
               "platform": platform.platform(), "processor": platform.processor(), "packages": data["packages"]},
               "budget": data["budget"], "service_calls": {}, "query_encode_calls": {},
               "reference_before": data["reference_storage_hashes"]}
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "preflight.json", data)
    # Preserve exact locked input bytes, rather than reserializing a new alleged hash.
    (output / "protocol.json").write_bytes(Path(protocol_path).read_bytes())
    (output / "queries.jsonl").write_bytes(Path(queries_path).read_bytes())
    encoders, final_raw = {}, None
    try:
        with reference_locks(roots.values()):
            try:
                copies = {name: output / "private-copies" / name for name in ("clip_only", "fusion_clip", "fusion_e5")}
                for name, destination in copies.items():
                    source = "e5" if name == "fusion_e5" else "clip"
                    copy_reference(roots[source], destination, data["reference_storage_hashes"][source])
                summary["cache_file_hashes"] = {name: {f: file_hash(Path(item["snapshot"]) / f)
                        for f in item["files"]} for name, item in data["cache"].items()}
                with ExitStack() as stack, (output / "observations.jsonl").open("x", encoding="utf-8", newline="\n") as journal:
                    if file_hash(protocol_path) != expected_hash or file_hash(queries_path) != data["queries_sha256"]:
                        raise ValueError("locked_inputs_changed_before_run")
                    services, encoders = build_services(frozen, copies, data["budget"], stack)
                    def save(name, row):
                        journal.write(json.dumps({"profile": name, **row}, ensure_ascii=False, allow_nan=False) + "\n")
                        journal.flush()
                    def attempt(name, query_id):
                        summary["service_calls"][name] = summary["service_calls"].get(name, 0) + 1
                        journal.write(json.dumps({"profile": name, "query_id": query_id, "status": "attempt_started"}) + "\n")
                        journal.flush()
                    rows, calls = collect(queries, protocol["profiles"], services, candidates, save, attempt)
                final_raw = {"protocol_sha256": expected_hash,
                             "queries_sha256": data["queries_sha256"], "profiles": rows}
                summary.update(status="complete_with_errors" if any(r["status"] != "success" for group in rows.values()
                                                                       for r in group) else "complete", service_calls=calls)
            finally:
                summary["query_encode_calls"] = {name: encoder.calls for name, encoder in encoders.items()}
                summary["reference_after"] = {name: storage_hashes(root / "qdrant") for name, root in roots.items()}
                summary["reference_preserved"] = summary["reference_before"] == summary["reference_after"]
                summary["sources_preserved"] = summary["source_hashes"] == source_hashes(repo)
                summary["locked_inputs_preserved"] = (file_hash(protocol_path) == expected_hash
                                                       and file_hash(queries_path) == data["queries_sha256"])
                if not all(summary[k] for k in ("reference_preserved", "sources_preserved", "locked_inputs_preserved")):
                    raise ValueError("reference_or_source_changed_during_run")
        if final_raw is not None:
            write_json(output / "raw-results.json", final_raw)
    except Exception as error:
        summary.update(status="blocked", error_type=type(error).__name__)
        if isinstance(error, ValueError) and re.fullmatch(r"[a-z0-9_]+", str(error)):
            summary["error_code"] = str(error)
    finally:
        summary["finished_at_utc"] = now()
        write_json(output / "run-summary.json", summary)
    return summary
