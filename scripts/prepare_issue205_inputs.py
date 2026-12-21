"""Build offline annotation sheets and a draft measurement plan for Issue #205."""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path

from scripts.audit_issue205_label_coverage import (
    ROOT, SNAPSHOT, SPLITS, build_report, csv_rows, load_snapshot, read_pinned, require, unique_rows,
)

QUERIES = ROOT / "data/benchmark/issue205/queries.csv"
PLAN = ROOT / "evaluation/configs/issue205-candidate1000.draft.json"
QREL_FIELDS = (
    "query_id", "asset_id", "relevance", "adjudication_status", "adjudication_note",
    "adjudicated_by", "adjudicated_at_utc",
)
ANNOTATION_FIELDS = (
    "query_group_id", "query_en", "query_vi", "asset_id", "cohort",
    "preview_path", "preview_sha256", "annotator", "relevance", "evidence_note", "annotated_at_utc",
)
LATENCY_FIELDS = (
    "modality", "phase", "pass", "position", "query_id", "query_source",
    "image_path", "image_sha256", "image_license", "image_source_url",
)


def seeded_key(seed, identifier):
    return sha256(f"{seed}:{identifier}".encode("utf-8")).hexdigest()


def group_queries(queries, seed, split_plan):
    unique_rows(queries, "query_id")
    groups = defaultdict(list)
    for row in queries:
        require(row["query_type"] == "text" and 0 < len(row["query_text"].strip()) <= 500,
                f"Invalid text query: {row['query_id']}")
        groups[row["query_group_id"]].append(row)
    validation_count = split_plan["validation_groups"]
    require(len(groups) == validation_count + split_plan["test_groups"] and "" not in groups,
            "Missing or unexpected number of query groups")
    ordered = sorted(groups, key=lambda group: seeded_key(seed, group))
    validation = set(ordered[:validation_count])
    for group, rows in groups.items():
        require(sorted(row["language"] for row in rows) == ["en", "vi"],
                f"Expected one English and one Vietnamese query for {group}")
        expected = "validation" if group in validation else "test"
        require(all(row["split"] == expected for row in rows), f"Unexpected split in {group}")
    return groups


def annotation_rows(groups, split, previews, cohorts):
    for group, rows in sorted(groups.items()):
        by_language = unique_rows(rows, "language")
        if by_language["en"]["split"] != split:
            continue
        for asset_id, preview in previews.items():
            yield {
                "query_group_id": group,
                "query_en": by_language["en"]["query_text"],
                "query_vi": by_language["vi"]["query_text"],
                "asset_id": asset_id,
                "cohort": cohorts[asset_id],
                "preview_path": preview["preview_path"],
                "preview_sha256": preview["sha256"],
                "annotator": "",
                "relevance": "",
                "evidence_note": "",
                "annotated_at_utc": "",
            }


def latency_rows(plan, text_queries, image_queries, image_sources):
    settings = plan["latency"]
    seed = plan["seed"]
    size = settings["warm_queries_per_modality"]
    receipts = unique_rows(image_sources, "local_image_path")
    batches = {
        "text": [row for row in text_queries if row["split"] == "validation"],
        "image": image_queries,
    }
    for modality, rows in batches.items():
        ordered = sorted(rows, key=lambda row: seeded_key(seed, row["query_id"]))
        require(len(ordered) >= size, f"Insufficient W8 {modality} requests for the latency plan")
        warm = ordered[:size]
        for phase, repeat, requests in (
            ("cold", 1, warm[:settings["cold_requests"]]),
            ("warmup", 1, warm[:settings["warmup_requests"]]),
            ("warm", settings["warm_passes"], warm),
        ):
            for pass_number in range(1, repeat + 1):
                for position, query in enumerate(requests, start=1):
                    row = {
                        "modality": modality, "phase": phase, "pass": pass_number,
                        "position": position, "query_id": query["query_id"],
                        "query_source": settings[f"{modality}_source"],
                    }
                    if modality == "image":
                        path = query["query_image_path"]
                        receipt = receipts[path]
                        require(receipt["visual_review_status"] == "accepted"
                                and receipt["source_page_url"] == query["image_source"]
                                and len(receipt["sha256"]) == 64 and receipt["license"],
                                f"Incomplete W8 image attribution: {query['query_id']}")
                        row.update(image_path=path, image_sha256=receipt["sha256"],
                                   image_license=receipt["license"], image_source_url=receipt["source_page_url"])
                    yield row


def write_csv(path, fields, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        count = 0
        for count, row in enumerate(rows, start=1):
            writer.writerow(row)
        return count


def prepare(bundle, output):
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    require(plan["status"] == "draft" and plan["prerequisites"]["integrated_audit"]["accepted_report"] is None
            and plan["prerequisites"]["input_lock"]["receipt"] is None, "Expected an unlocked draft plan")
    require(plan["snapshot"]["version"] == SNAPSHOT, "Measurement plan snapshot mismatch")
    coverage = build_report(bundle)
    require(plan["snapshot"]["source_assets_sha256"] == coverage["assets_sha256"]
            and plan["snapshot"]["candidate_ids_sha256"] == coverage["candidate_ids_sha256"]
            and plan["snapshot"]["candidate_count"] == coverage["candidate_cohorts"]["total"],
            "Measurement plan candidate pins mismatch")
    require(all(value == 200 for value in coverage["historical_reuse_checks"].values()),
            "W8 records or their preview hashes changed")
    _, previews = load_snapshot(bundle)
    legacy = {row["asset_id"] for row in json.loads(read_pinned("data/manifests/objaverse_200.json"))}
    inherited = {
        row["asset_id"] for row in json.loads(read_pinned("data/manifests/home-interior-354-v1/assets_354.json"))
    }
    cohorts = dict.fromkeys(previews, "new_since_354")
    cohorts.update(dict.fromkeys(inherited, "outside_w8_354"))
    cohorts.update(dict.fromkeys(legacy, "w8_200"))
    queries = csv_rows(QUERIES.read_bytes())
    groups = group_queries(queries, plan["seed"], plan["split"])

    reference = plan["quality"]["w8_reference"]
    text_queries = csv_rows(read_pinned(reference["text_queries"]))
    image_queries = csv_rows(read_pinned(reference["image_queries"]))
    w8_qrels = csv_rows(read_pinned(reference["text_qrels"])) + csv_rows(read_pinned(reference["image_qrels"]))
    image_sources = csv_rows((ROOT / reference["image_sources"]).read_bytes())

    output.mkdir()
    write_csv(output / "queries.csv", queries[0].keys(), queries)
    w8_queries = text_queries + image_queries
    write_csv(output / "w8-reference-queries.csv", w8_queries[0].keys(), w8_queries)
    write_csv(output / "w8-reference-qrels.csv", QREL_FIELDS, w8_qrels)
    write_csv(output / "new-qrels.template.csv", QREL_FIELDS, ())
    counts = {
        split: write_csv(output / f"annotations-{split}.csv", ANNOTATION_FIELDS,
                         annotation_rows(groups, split, previews, cohorts))
        for split in SPLITS
    }
    request_count = write_csv(output / "latency-order.csv", LATENCY_FIELDS,
                              latency_rows(plan, text_queries, image_queries, image_sources))
    (output / "measurement.draft.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n",
    )
    receipt = {
        "status": "draft",
        "snapshot": SNAPSHOT,
        "issue199_zip_sha256": coverage["bundle_sha256"],
        "candidate_ids_sha256": coverage["candidate_ids_sha256"],
        "new_query_count": len(queries),
        "new_query_groups": len(groups),
        "annotation_pairs_per_reviewer": counts,
        "new_final_judgments": 0,
        "w8_reference_judgments": len(w8_qrels),
        "prospective_latency_requests": request_count,
        "files_sha256": {path.name: sha256(path.read_bytes()).hexdigest() for path in sorted(output.iterdir())},
    }
    (output / "receipt.draft.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8", newline="\n",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path, help="Verified Issue #199 ZIP")
    parser.add_argument("--output", required=True, type=Path, help="New local output directory")
    args = parser.parse_args()
    prepare(args.bundle, args.output)


if __name__ == "__main__":
    main()
