"""Run the frozen #204 query set against the product image search service."""

import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.schemas.text_search import TextSearchFilters  # noqa: E402
from app.search.image_index_manifest import load_image_index_manifest  # noqa: E402
from app.search.image_search import ImageSearchService  # noqa: E402
from app.search.rebuild_audit import (  # noqa: E402
    copy_reference, file_hash, points_by_asset, require, storage_hashes, write_json,
)
from app.search.vector_search import SearchUnavailableError  # noqa: E402
from evaluation.image_same_id import image_signature, summarize_hits, validate_queries  # noqa: E402

POLICY_PATH = ROOT / "evaluation/configs/issue204-image-same-id-v1.json"
QUERY_PATH = ROOT / "data/benchmark/issue204-image-same-id-v1.json"


def read_json(path, expected_sha256):
    require(file_hash(path) == expected_sha256, f"sha256_mismatch:{path.name}")
    return json.loads(path.read_bytes())


def read_previews(input_root, candidates, policy):
    ready = read_json(input_root / "ready.json", policy["ready_manifest_sha256"])
    signatures = {}
    for item in ready:
        asset_id = item["metadata"]["asset_id"]
        path = (input_root / item["image_path"]).resolve()
        require(path.is_relative_to(input_root) and asset_id not in signatures, "invalid_ready_preview")
        signature = image_signature(path.read_bytes())
        require(signature[0] == item["preview_sha256"], "indexed_preview_sha256_mismatch")
        signatures[asset_id] = signature
    require(set(signatures) == set(candidates), "candidate_preview_ids_mismatch")
    return signatures


def run_queries(service, queries, candidate_ids, policy):
    filters = TextSearchFilters.model_validate(policy["filters"])
    records = []
    for query, content in queries:
        result = {key: query[key] for key in ("query_id", "split", "target_asset_id", "query_sha256")}
        try:
            response = service.search_image(content, filters, candidate_limit=policy["candidate_limit"])
            hits = response.hits
            ranking = [hit.asset_id for hit in hits]
            require(response.versions.model_dump() == policy["versions"], "ranking_versions_mismatch")
            require(len(ranking) == len(candidate_ids) and set(ranking) == candidate_ids, "ranking_ids_mismatch")
            result.update({"retrieved_count": len(ranking),
                           "target_rank": ranking.index(query["target_asset_id"]) + 1,
                           "top_hits": [hit.model_dump() for hit in hits[:max(policy["metric_cutoffs"])]]})
        except SearchUnavailableError as error:
            result["error"] = error.reason
        records.append(result)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--query-dir", required=True, type=Path)
    parser.add_argument("--indexed-input", required=True, type=Path)
    parser.add_argument("--index-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    require(not args.output.exists(), "output_exists")
    require(not any(args.output.resolve().is_relative_to(root.resolve())
                    for root in (args.index_root, args.indexed_input, args.query_dir)),
            "output_inside_benchmark_input")

    def git(*argv):
        return subprocess.check_output(["rtk", "proxy", "git", *argv], cwd=ROOT, text=True).strip()

    source_commit = git("rev-parse", "HEAD")
    require(not git("status", "--porcelain", "--untracked-files=no"), "tracked_changes_before_run")
    manifest = read_json(QUERY_PATH, args.manifest_sha256)
    policy = read_json(POLICY_PATH, manifest["policy_sha256"])
    require(manifest["version"] == policy["version"], "query_policy_version_mismatch")
    rows = read_json(ROOT / "data/manifests/objaverse_200.json", policy["candidate_manifest_sha256"])
    candidates = {asset["asset_id"]: asset for asset in rows}
    require(len(rows) == len(candidates) == policy["candidate_count"], "candidate_count_mismatch")
    input_root = args.indexed_input.resolve()
    previews = read_previews(input_root, candidates, policy)
    queries = validate_queries(manifest["queries"], candidates, previews, args.query_dir, policy)
    path = args.index_root / "index-manifest.json"
    require(file_hash(path) == policy["index_manifest_sha256"], "index_manifest_sha256_mismatch")
    index_manifest = load_image_index_manifest(path)
    index_manifest.verify_input_hashes(input_root)

    os.environ.update({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
    import torch
    from qdrant_client import QdrantClient
    from app.embedding.clip_encoder import CLIPEncoder

    torch.set_num_threads(4)
    torch.set_num_interop_threads(4)
    started = datetime.now(timezone.utc).isoformat()
    before = policy["storage_sha256"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="issue204-index-", dir=args.output.parent.resolve()) as directory:
        copy = Path(directory) / "reference-copy"
        copy_reference(args.index_root, copy, before)
        client = QdrantClient(path=str(copy / "qdrant"))
        try:
            store = index_manifest.make_store(client)
            store.validate_collection()
            require(set(points_by_asset(store)) == set(candidates), "reference_index_candidate_ids_mismatch")
            encoder = CLIPEncoder(device="cpu", local_files_only=True)
            index_manifest.check_encoder(encoder)
            records = run_queries(ImageSearchService(encoder, store), queries, set(candidates), policy)
        finally:
            client.close()
        require(storage_hashes(copy / "qdrant") == before, "reference_copy_changed")
    require(storage_hashes(args.index_root / "qdrant") == before, "reference_storage_changed")
    require(git("rev-parse", "HEAD") == source_commit
            and not git("status", "--porcelain", "--untracked-files=no"), "source_changed_during_run")
    summary = summarize_hits(records, policy["metric_cutoffs"])
    complete = all(not values["failed"] for values in summary.values())
    output = {"version": policy["version"], "status": "complete" if complete else "partial",
              "started_at_utc": started, "finished_at_utc": datetime.now(timezone.utc).isoformat(),
              "source_commit": source_commit, "query_manifest_sha256": args.manifest_sha256,
              "policy_sha256": manifest["policy_sha256"], "seed": policy["seed"],
              "metric_cutoffs": policy["metric_cutoffs"], "primary_split": policy["primary_split"],
              "candidate_count": policy["candidate_count"], "candidate_limit": policy["candidate_limit"],
              "filters": policy["filters"], "versions": policy["versions"],
              "index_manifest_sha256": policy["index_manifest_sha256"], "reference_storage_sha256": before,
              "runtime": {"platform": platform.platform(), "processor": platform.processor(),
                          "python": platform.python_version(), "device": "cpu", "torch_threads": 4,
                          "torch_interop_threads": 4, "offline_model_cache": True,
                          "packages": {name: version(name) for name in
                                       ("torch", "transformers", "Pillow", "qdrant-client", "numpy")}},
              "summary": summary, "records": records}
    write_json(args.output, output)
    print(json.dumps({"status": output["status"], "summary": summary}))
    return 0 if complete else 2


if __name__ == "__main__":
    raise SystemExit(main())
