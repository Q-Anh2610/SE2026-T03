"""Audit historical W8 judgments against the verified #205 candidate set offline."""

import argparse
from collections import Counter
import csv
from hashlib import file_digest, sha256
from io import StringIO
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = "home-interior-1000-v1"
ZIP_SHA256 = "909ca80fadfb6082ec09515f26fc267ee0cbc263fc72d940e77ff32b075d02ad"
ASSETS_SHA256 = "7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73"
CANDIDATE_IDS_SHA256 = "8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64"
W8_FILES = {
    "data/manifests/objaverse_200.json": "9dcc0afdab56adfd670ef1ecb0bc6e2a968a76eeb978be1ec0f32ff5fc7a9ffd",
    "data/manifests/home-interior-354-v1/assets_354.json": "93f65237ca51060aad75f0f672b2b16f76c89a64dce64d7473791f428e944614",
    "data/benchmark/candidate_assets.csv": "260599cbf4ad9ea56777122ffdf03826ccbe6dfc0e6f0f896f00de2ffe6d785e",
    "data/benchmark/queries.csv": "e202a0dc62406826ec29a2946d489c359a222133e6c530a9954832760d965470",
    "data/benchmark/qrels.csv": "cc1d42f6e3f41f92fab1b842c7a70ca68be4341cdd30e4262e13989f99019df5",
    "data/benchmark/image_queries_v1.csv": "24a706ea4bdb5b2e4b61fc127fa73d50c0464e37bf2685ed625e1536b489fc09",
    "data/benchmark/image_qrels_v1.csv": "964b6d46e65c360c6a174bbe5af919069755b46554951b959a5bab9c45b9c109",
}
SPLITS = ("validation", "test")


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def read_pinned(path):
    content = (ROOT / path).read_bytes()
    require(sha256(content).hexdigest() == W8_FILES[path], f"Frozen W8 SHA-256 mismatch: {path}")
    return content


def csv_rows(content):
    return list(csv.DictReader(StringIO(content.decode("utf-8-sig"), newline="")))


def unique_rows(rows, key):
    indexed = {row[key]: row for row in rows}
    require(len(indexed) == len(rows) and "" not in indexed, f"Missing or duplicate {key}")
    return indexed


def load_snapshot(bundle_path):
    # Use the same open file for checksum and ZIP reads. Do not extract the archive.
    with bundle_path.open("rb") as stream:
        require(file_digest(stream, "sha256").hexdigest() == ZIP_SHA256, "Issue #199 ZIP SHA-256 mismatch")
        with ZipFile(stream) as bundle:
            manifest = json.loads(bundle.read(f"{SNAPSHOT}/snapshot-manifest.json"))
            assets_raw = bundle.read(f"{SNAPSHOT}/assets.json")
            ids_raw = bundle.read(f"{SNAPSHOT}/candidate-ids.txt")
            preview_map = csv_rows(bundle.read(f"{SNAPSHOT}/package-preview-map.csv"))

    require(manifest["snapshot"] == SNAPSHOT, "Snapshot version mismatch")
    require(sha256(assets_raw).hexdigest() == manifest["assets_sha256"] == ASSETS_SHA256,
            "Snapshot assets SHA-256 mismatch")
    require(sha256(ids_raw).hexdigest() == manifest["candidate_ids_sha256"] == CANDIDATE_IDS_SHA256,
            "Candidate IDs SHA-256 mismatch")

    candidate_ids = ids_raw.decode("utf-8").splitlines()
    assets = unique_rows(json.loads(assets_raw), "asset_id")
    previews = unique_rows(preview_map, "asset_id")
    require(len(candidate_ids) == manifest["record_count"] == 1000
            and candidate_ids == list(assets) and previews.keys() == assets.keys(),
            "Candidate order, count, or preview mapping mismatch")
    return assets, previews


def summarize_coverage(queries, qrels, legacy_ids, candidate_ids):
    """Count judged pairs on inherited W8 inputs, including explicit relevance zero."""
    query_by_id = unique_rows(queries, "query_id")
    group_splits = {}
    for query in queries:
        split = query["split"]
        group = query["query_group_id"]
        require(split in SPLITS and bool(group), "Missing or invalid query group/split")
        require(group_splits.setdefault(group, split) == split, f"Query group spans both splits: {group}")

    judgments = {}
    for row in qrels:
        query_id, asset_id, relevance = row["query_id"], row["asset_id"], row["relevance"]
        require(query_id in query_by_id and asset_id in legacy_ids and asset_id in candidate_ids,
                f"Judgment references an unexpected query or candidate: {query_id}, {asset_id}")
        require(relevance in {"0", "1", "2"}, f"Invalid or unresolved relevance: {query_id}, {asset_id}")
        pair = (query_id, asset_id)
        require(pair not in judgments, f"Duplicate judgment: {query_id}, {asset_id}")
        judgments[pair] = int(relevance)

    by_split = {}
    for split in SPLITS:
        query_ids = {query["query_id"] for query in queries if query["split"] == split}
        relevant_pairs = [(query_id, asset_id, grade)
                          for (query_id, asset_id), grade in judgments.items() if query_id in query_ids]
        judged_per_query = Counter(query_id for query_id, _, _ in relevant_pairs)
        positives = {query_id for query_id, _, grade in relevant_pairs if grade > 0}
        total = len(query_ids) * len(candidate_ids)
        by_split[split] = {
            "queries": len(query_ids),
            "judged_pairs": len(relevant_pairs),
            "explicit_zero_pairs": sum(grade == 0 for _, _, grade in relevant_pairs),
            "positive_pairs": sum(grade > 0 for _, _, grade in relevant_pairs),
            "possible_pairs": total,
            "unjudged_pairs": total - len(relevant_pairs),
            "queries_without_known_positives": len(query_ids - positives),
            "fully_judged_queries": sum(judged_per_query[q] == len(candidate_ids) for q in query_ids),
        }

    judged_ids = {asset_id for _, asset_id in judgments}
    return {
        "by_split": by_split,
        "candidates_with_historical_judgments": len(judged_ids),
        "candidates_without_historical_judgments": len(candidate_ids - judged_ids),
        "judged_pairs": len(judgments),
        "unjudged_pairs": len(queries) * len(candidate_ids) - len(judgments),
    }


def build_report(bundle_path):
    assets, previews = load_snapshot(bundle_path)
    old200 = unique_rows(json.loads(read_pinned("data/manifests/objaverse_200.json")), "asset_id")
    old354 = unique_rows(json.loads(read_pinned("data/manifests/home-interior-354-v1/assets_354.json")), "asset_id")
    old_previews = unique_rows(csv_rows(read_pinned("data/benchmark/candidate_assets.csv")), "asset_id")
    require(len(old200) == 200 and len(old354) == 354 and old200.keys() == old_previews.keys()
            and old200.keys() <= old354.keys() <= assets.keys(), "Candidate cohorts differ from the #199 handoff")

    coverage = {}
    for name, stem in (("text", ""), ("image_similarity", "image_")):
        suffix = "_v1" if stem else ""
        coverage[name] = summarize_coverage(
            csv_rows(read_pinned(f"data/benchmark/{stem}queries{suffix}.csv")),
            csv_rows(read_pinned(f"data/benchmark/{stem}qrels{suffix}.csv")),
            old200.keys(), assets.keys(),
        )

    return {
        "schema_version": "issue205-label-coverage-v1",
        "scope": "historical_w8_pairs_on_candidate1000_offline",
        "snapshot": SNAPSHOT,
        "bundle_sha256": ZIP_SHA256,
        "assets_sha256": ASSETS_SHA256,
        "candidate_ids_sha256": CANDIDATE_IDS_SHA256,
        "w8_input_sha256": W8_FILES,
        "candidate_cohorts": {
            "total": len(assets),
            "w8_candidate200": len(old200),
            "inherited_354_outside_w8": len(old354.keys() - old200.keys()),
            "new_since_354": len(assets.keys() - old354.keys()),
        },
        "historical_reuse_checks": {
            "w8_records_identical": sum(assets[asset_id] == row for asset_id, row in old200.items()),
            "w8_preview_hashes_identical": sum(previews[asset_id]["sha256"] == row["preview_sha256"]
                                               for asset_id, row in old_previews.items()),
        },
        "historical_coverage": coverage,
        "unjudged_pairs_if_reusing_all_w8_queries": sum(item["unjudged_pairs"] for item in coverage.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path, help="Verified #199 ZIP")
    parser.add_argument("--output", type=Path, help="Optional new report file. Defaults to stdout.")
    args = parser.parse_args()
    text = json.dumps(build_report(args.bundle), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if args.output is None:
        print(text, end="")
    else:
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)


if __name__ == "__main__":
    main()
