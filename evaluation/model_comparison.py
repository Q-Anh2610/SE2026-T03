"""Protocol/preflight/report C2; không triển khai retrieval hoặc nạp model."""

from __future__ import annotations

import csv
from hashlib import sha256
import json
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import re

PROTOCOL_PATH = "evaluation/configs/issue196-model-comparison-v1.json"
PROTOCOL_SHA256 = "e6cd0750d93492aad63c210998769c0aaaf799cacfb7872ff42c4526eb8d3c54"


def digest(path: Path) -> str:
    value = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def canonical_hash(value) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def write_json(path: Path, value) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def member(root: Path, relative: str) -> Path:
    if (not isinstance(relative, str) or not relative or ":" in relative
            or "\\" in relative or any(p in {"", ".", ".."} for p in relative.split("/"))):
        raise ValueError("invalid_relative_path")
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError("missing_or_external_file")
    return path


def rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def load_protocol(repo: Path) -> dict:
    path = member(repo, PROTOCOL_PATH)
    if digest(path) != PROTOCOL_SHA256:
        raise ValueError("protocol_hash_mismatch")
    return json.loads(path.read_bytes())


def tree_hashes(root: Path) -> dict[str, str]:
    if not root.is_dir():
        raise ValueError("missing_storage_directory")
    result = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            if not path.resolve().is_relative_to(root.resolve()):
                raise ValueError("external_storage_member")
            result[path.relative_to(root).as_posix()] = digest(path)
    if not result:
        raise ValueError("empty_storage_directory")
    return result


def source_hashes(repo: Path) -> dict[str, str]:
    paths = {p for folder in ("backend/app/embedding", "backend/app/search", "backend/app/schemas")
             for p in (repo / folder).glob("*.py")}
    paths.update(repo / name for name in (
        "evaluation/model_comparison.py", "evaluation/performance.py",
        "evaluation/run_keyword_baseline.py", "backend/app/search/keyword.py",
        "scripts/run_issue196_model_comparison.py", PROTOCOL_PATH))
    return {p.relative_to(repo).as_posix(): digest(p) for p in sorted(paths)}


def validate_queries(query_rows: list[dict], kind: str, protocol: dict) -> None:
    ids = [q["query_id"] for q in query_rows]
    if not all(ids) or len(ids) != len(set(ids)):
        raise ValueError("duplicate_or_empty_query_id")
    allowed = "text" if kind == "text" else "similarity"
    if any(q["query_type"] != allowed or q["split"] not in protocol["splits"] for q in query_rows):
        raise ValueError("query_type_or_split_mismatch")
    for split, counts in protocol["splits"].items():
        if sum(q["split"] == split for q in query_rows) != counts[kind]:
            raise ValueError("query_count_mismatch")
    groups = {}
    for q in query_rows:
        group = q["query_group_id"]
        if not group or (group in groups and groups[group] != q["split"]):
            raise ValueError("query_group_split_leakage")
        groups[group] = q["split"]
        if kind == "text" and (q["language"] != "en" or not 1 <= len(q["query_text"].strip()) <= 500):
            raise ValueError("text_language_or_length_mismatch")
        if kind == "image" and q["source_asset_id"]:
            raise ValueError("unexpected_same_id_query")


def positive_qrels(qrel_rows: list[dict], query_ids: set[str], candidates: set[str]) -> dict[str, list[str]]:
    pairs, positives = set(), {qid: [] for qid in query_ids}
    for row in qrel_rows:
        qid, aid = row["query_id"], row["asset_id"]
        if qid not in query_ids or aid not in candidates or (qid, aid) in pairs:
            raise ValueError("qrels_pair_mismatch")
        if row["relevance"] not in {"0", "1", "2"}:
            raise ValueError("invalid_relevance_grade")
        pairs.add((qid, aid))
        if int(row["relevance"]) >= 1:
            positives[qid].append(aid)
    if len(pairs) != len(query_ids) * len(candidates):
        raise ValueError("qrels_coverage_mismatch")
    return {qid: sorted(aids) for qid, aids in positives.items()}


def cache_snapshot(cache: Path, model: dict) -> Path:
    config = model["index_config"]
    return cache / ("models--" + config["model_id"].replace("/", "--")) / "snapshots" / config["model_revision"]


def preflight(repo: Path, protocol: dict, caches: dict[str, Path]) -> dict:
    bindings = {**protocol["files"], "frozen_config": protocol["frozen_config"]}
    verified = {}
    for name, binding in bindings.items():
        path = member(repo, binding["path"])
        actual = digest(path)
        if actual != binding["sha256"]:
            raise ValueError("pinned_file_hash_mismatch:" + name)
        verified[binding["path"]] = actual
    input_root = repo / protocol["input_root"]
    for name, expected in (("source.json", protocol["files"]["candidate_metadata"]["sha256"]),
                           ("ready.json", protocol["ready_sha256"])):
        path = member(input_root, name)
        if digest(path) != expected:
            raise ValueError("local_input_manifest_mismatch")
        verified[path.relative_to(repo).as_posix()] = expected
    metadata_rows = json.loads(member(repo, protocol["files"]["candidate_metadata"]["path"]).read_bytes())
    metadata = {row["asset_id"]: row for row in metadata_rows}
    if len(metadata) != len(metadata_rows) or len(metadata) != protocol["candidate_count"]:
        raise ValueError("candidate_count_or_id_mismatch")
    ready = json.loads((input_root / "ready.json").read_bytes())
    seen, previews = set(), set()
    for row in ready:
        aid = row["metadata"]["asset_id"]
        if aid in seen or metadata.get(aid) != row["metadata"]:
            raise ValueError("ready_metadata_mismatch")
        path = member(input_root, row["image_path"])
        if path in previews or digest(path) != row["preview_sha256"]:
            raise ValueError("candidate_preview_mismatch")
        verified[path.relative_to(repo).as_posix()] = row["preview_sha256"]
        seen.add(aid)
        previews.add(path)
    if seen != set(metadata):
        raise ValueError("ready_candidate_set_mismatch")
    inventory = {row["local_image_path"]: row["sha256"] for row in
                 rows(member(repo, protocol["files"]["image_sources"]["path"]))}
    queries, qrels, missing_images = {}, {}, []
    for kind, query_name, qrel_name in (("text", "queries", "qrels"),
                                        ("image", "image_queries", "image_qrels")):
        queries[kind] = rows(member(repo, protocol["files"][query_name]["path"]))
        validate_queries(queries[kind], kind, protocol)
        qrels[kind] = positive_qrels(rows(member(repo, protocol["files"][qrel_name]["path"])),
                                    {q["query_id"] for q in queries[kind]}, set(metadata))
        if kind == "image":
            for q in queries[kind]:
                path = (repo / q["query_image_path"]).resolve()
                if not path.is_relative_to(repo.resolve()):
                    raise ValueError("query_image_path_outside_repo")
                if not path.is_file():
                    missing_images.append(q["query_image_path"])
                    continue
                path = member(repo, q["query_image_path"])
                actual = digest(path)
                if inventory.get(q["query_image_path"]) != actual:
                    raise ValueError("query_image_checksum_mismatch")
                verified[q["query_image_path"]] = actual
    missing = {}
    for name, model in protocol["models"].items():
        manifest = json.loads(member(repo, protocol["files"][model["manifest"]]["path"]).read_bytes())
        if (manifest["index_config"] != model["index_config"]
                or manifest["source_manifest_sha256"] != protocol["files"]["candidate_metadata"]["sha256"]
                or manifest["ready_manifest_sha256"] != protocol["ready_sha256"]
                or manifest["asset_count"] != protocol["candidate_count"]):
            raise ValueError("index_manifest_binding_mismatch")
        local_manifest = member(repo / model["index_root"], "index-manifest.json")
        if digest(local_manifest) != protocol["files"][model["manifest"]]["sha256"]:
            raise ValueError("local_index_manifest_hash_mismatch")
        verified[local_manifest.relative_to(repo).as_posix()] = digest(local_manifest)
        if not (repo / model["index_root"] / "qdrant").is_dir():
            raise ValueError("missing_reference_storage")
        snapshot = cache_snapshot(caches[name], model)
        missing[name] = [filename for filename in model["cache_files"]
                         if not (snapshot / filename).is_file() or (snapshot / filename).stat().st_size == 0]
    installed = {}
    for package in protocol["packages"]:
        try:
            installed[package] = version(package)
        except PackageNotFoundError:
            installed[package] = None
    mismatches = {package: dict(expected=expected, actual=installed[package])
                  for package, expected in protocol["packages"].items() if installed[package] != expected}
    return dict(status="ready" if not any(missing.values()) and not mismatches and not missing_images else "blocked",
                models_loaded=False, protocol_sha256=PROTOCOL_SHA256,
                candidate_count=len(metadata), split_counts=protocol["splits"],
                package_mismatches=mismatches,
                missing_query_images=missing_images,
                missing_cache_files=missing, input_hashes=verified,
                queries=queries, qrels=qrels, metadata=metadata)


def quality_report(samples: list[dict], query_rows: list[dict], *, repetitions=1,
                   warmup_calls=0, first_calls=0) -> dict:
    from evaluation.run_keyword_baseline import compute_metrics

    measured = [s for s in samples if s["phase"] == "warm"]
    first = [s for s in measured if s["repetition"] == 0]
    expected = {q["query_id"] for q in query_rows}
    pairs = {(s["query_id"], s["repetition"]) for s in measured}
    expected_pairs = {(qid, repetition) for qid in expected for repetition in range(repetitions)}
    complete = (bool(expected) and len(measured) == len(expected_pairs) and pairs == expected_pairs
                and sum(s["phase"] == "warmup" for s in samples) == warmup_calls
                and sum(s["phase"] == "first_call" for s in samples) == first_calls
                and len(samples) == len(measured) + warmup_calls + first_calls
                and len(first) == len(expected) and {s["query_id"] for s in first} == expected
                and all(s["status"] == "ok" for s in samples))
    if not complete:
        return dict(status="partial", query_count=len(expected), metrics=None)
    metrics = compute_metrics(first, [5, 10])
    return dict(status="complete", query_count=len(expected),
                metrics={k: v for k, v in metrics.items() if k in {"recall@5", "recall@10", "ndcg@10"}})


def validate_selection_report(report: dict) -> None:
    if (report.get("schema_version") != "issue196-comparison-report-v1"
            or report.get("split") != "validation" or report.get("status") != "complete"
            or report.get("protocol_sha256") != PROTOCOL_SHA256
            or report.get("protected_files_unchanged") is not True):
        raise ValueError("validation_report_not_complete_or_compatible")


def select_model(report: dict) -> dict:
    validate_selection_report(report)
    scores = {}
    for name in ("clip", "siglip2"):
        quality = report["models"][name]["quality"]
        if any(quality[kind]["status"] != "complete" for kind in ("text", "image")):
            raise ValueError("partial_validation_quality")
        scores[name] = {metric: sum(quality[kind]["metrics"][metric]["macro_average"]
                                    for kind in ("text", "image")) / 2
                        for metric in ("ndcg@10", "recall@10")}
        if any(not isinstance(v, (int, float)) or not 0 <= v <= 1 for v in scores[name].values()):
            raise ValueError("invalid_validation_score")
    selected = max(("clip", "siglip2"), key=lambda name:
                   (scores[name]["ndcg@10"], scores[name]["recall@10"], name == "clip"))
    return dict(schema_version="issue196-validation-decision-v1", protocol_sha256=PROTOCOL_SHA256,
                selected_model=selected, scores=scores, source_hashes=report["source_hashes"],
                selection_basis="validation_only; mean text/image nDCG@10, then Recall@10, then CLIP cost")


def validation_bundle(repo: Path, reference: Path) -> dict:
    if not reference.resolve().is_relative_to(repo.resolve()):
        raise ValueError("validation_report_outside_repo")
    report = json.loads(reference.read_bytes())
    validate_selection_report(report)
    protocol = load_protocol(repo)
    candidate_binding = protocol["files"]["candidate_metadata"]
    candidate_path = member(repo, candidate_binding["path"])
    if digest(candidate_path) != candidate_binding["sha256"]:
        raise ValueError("validation_candidate_hash_mismatch")
    candidate_ids = {row["asset_id"] for row in json.loads(candidate_path.read_bytes())}
    expected_queries, expected_qrels = {}, {}
    for kind, key, qrel_key in (("text", "queries", "qrels"), ("image", "image_queries", "image_qrels")):
        binding = protocol["files"][key]
        path = member(repo, binding["path"])
        if digest(path) != binding["sha256"]:
            raise ValueError("validation_query_hash_mismatch")
        all_queries = rows(path)
        expected_queries[kind] = [q for q in all_queries if q["split"] == "validation"]
        qrel_binding = protocol["files"][qrel_key]
        qrel_path = member(repo, qrel_binding["path"])
        if digest(qrel_path) != qrel_binding["sha256"]:
            raise ValueError("validation_qrels_hash_mismatch")
        expected_qrels[kind] = positive_qrels(rows(qrel_path), {q["query_id"] for q in all_queries}, candidate_ids)
    for model in ("clip", "siglip2"):
        binding = report["models"][model]
        path = member(reference.parent, binding["worker_file"])
        if digest(path) != binding["worker_sha256"]:
            raise ValueError("validation_worker_hash_mismatch")
        worker = json.loads(path.read_bytes())
        if (worker.get("model") != model or worker.get("split") != "validation"
                or worker.get("protocol_sha256") != PROTOCOL_SHA256
                or worker.get("status") != "complete" or binding.get("exit_code") != 0):
            raise ValueError("validation_worker_identity_or_status_mismatch")
        for kind in ("text", "image"):
            for sample in worker["measurements"][kind]["samples"]:
                if sample["phase"] == "warm" and sample.get("relevant_asset_ids") != expected_qrels[kind].get(sample["query_id"]):
                    raise ValueError("validation_raw_qrels_mismatch")
            recomputed = quality_report(worker["measurements"][kind]["samples"], expected_queries[kind],
                repetitions=protocol["repetitions_per_query"],
                warmup_calls=protocol["warmup_calls_per_kind"], first_calls=1)
            if recomputed != worker["quality"][kind] or recomputed != binding["quality"][kind]:
                raise ValueError("validation_metrics_differ_from_raw")
    return report


def validate_test_decision(repo: Path, decision_path: Path, sources: dict) -> dict:
    decision = json.loads(decision_path.read_bytes())
    reference = member(repo, decision["validation_report"])
    if digest(reference) != decision["validation_report_sha256"]:
        raise ValueError("validation_report_hash_mismatch")
    expected = select_model(validation_bundle(repo, reference))
    if any(decision.get(key) != value for key, value in expected.items()):
        raise ValueError("validation_decision_mismatch")
    if decision["source_hashes"] != sources:
        raise ValueError("executable_source_changed_since_validation")
    return {**decision, "decision_sha256": digest(decision_path)}


def require_run_gate(args, repo: Path, sources: dict) -> dict | None:
    if not args.acknowledge_model_run:
        raise ValueError("explicit_model_run_acknowledgement_required")
    if args.protocol_sha != PROTOCOL_SHA256:
        raise ValueError("expected_protocol_hash_required")
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_sha or ""):
        raise ValueError("full_source_sha_required")
    if args.split == "test":
        if args.validation_decision is None:
            raise ValueError("validation_decision_required_before_test")
        return validate_test_decision(repo, args.validation_decision, sources)
    if args.validation_decision is not None:
        raise ValueError("decision_not_used_to_tune_validation")
    return None
