"""Stdlib input locks and offline selection for #244. No models, Git or .env."""

from collections import Counter
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import sys
import unicodedata

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
from app.search.vi_ood_policy import (
    CANDIDATES_SHA256, SIGNAL_VERSION, canonical, expected_identity,
    is_sha256, require, strict_json,
)

TEMPLATE = REPO / "docs/configs/issue244-ood-validation-v2.json"
COUNTS = {"id": 15, "ood": 16, "snapshot_missing": 5, "ambiguous": 4}


def file_hash(path):
    value = sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def read_protocol(path=TEMPLATE, expected_sha256=None):
    raw = Path(path).read_bytes()
    pin = sha256(raw).hexdigest()
    require(expected_sha256 is None or pin == expected_sha256, "protocol_hash_mismatch")
    protocol, template = strict_json(raw), strict_json(TEMPLATE.read_bytes())
    mutable = {"status", "queries_path", "queries_sha256", "receipt_path", "receipt_sha256"}
    require(set(protocol) == set(template) and all(canonical(protocol[k]) == canonical(template[k])
            for k in set(template) - mutable), "protocol_changed_requires_new_version")
    require(protocol["schema"] == "issue244-ood-validation-v2"
            and protocol["identity"] == expected_identity() and protocol["signal_version"] == SIGNAL_VERSION
            and protocol["required_counts"] == COUNTS, "unsupported_calibration_scope")
    require(protocol["status"] in {"blocked_missing_reviewed_inputs", "locked_before_model_run"},
            "invalid_protocol_status")
    if protocol["status"] == "locked_before_model_run":
        require(all(is_sha256(protocol[k]) for k in ("queries_sha256", "receipt_sha256"))
                and all(isinstance(protocol[k], str) and protocol[k]
                        for k in ("queries_path", "receipt_path")), "incomplete_input_lock")
    else:
        require(all(protocol[k] is None for k in mutable - {"status"}), "draft_must_not_claim_input_lock")
    return protocol, pin


def read_rows(path):
    return [strict_json(line) for line in Path(path).read_bytes().splitlines() if line.strip()]


def normalized_query(query):
    require(isinstance(query, str) and query == query.strip() and 1 <= len(query) <= 500,
            "invalid_input_query")
    require(not any(unicodedata.category(c) in {"Cc", "Cs"} and c not in "\t\r\n" for c in query),
            "invalid_input_query_character")
    return " ".join(unicodedata.normalize("NFC", query).split())


def validate_rows(protocol, rows, receipt, seed, candidate_ids, queries_sha256):
    require(len(candidate_ids) == 1000 and len(set(candidate_ids)) == 1000, "candidate_universe_mismatch")
    require(len(rows) == 40 and len({r.get("query_id") for r in rows}) == 40,
            "validation_query_count_or_ids_mismatch")
    require(len({r.get("query_group_id") for r in rows}) == 40, "one_vi_query_per_group_required")
    seed_by_id = {r["query_id"]: r for r in seed}
    require(len(seed_by_id) == 6 and set(seed_by_id) <= {r["query_id"] for r in rows}, "seed_queries_missing")
    allowed = {"query_id", "query_group_id", "query", "language", "split", "label",
               "relevant_asset_ids", "qrels_scope", "review_status", "reviewed_by", "evidence", "rationale"}
    seen = set()
    for row in rows:
        require(set(row) == (allowed | {"source_sha256"} if row["query_id"] in seed_by_id else allowed),
                "query_fields_mismatch")
        require(all(isinstance(row[k], str) and row[k].strip() for k in
                    ("query_id", "query_group_id", "reviewed_by", "evidence", "rationale")),
                "missing_label_or_group_review_evidence")
        require(row["split"] == "validation" and row["language"] == "vi", "only_vi_validation_allowed")
        require(row["query_group_id"] not in protocol["published_k3_test_group_ids_excluded"],
                "published_test_group_excluded")
        text = normalized_query(row["query"])
        require(text not in seen, "duplicate_normalized_query")
        seen.add(text)
        label, ids = row["label"], row["relevant_asset_ids"]
        require(label in COUNTS and isinstance(ids, list) and all(isinstance(a, str) for a in ids)
                and len(ids) == len(set(ids)) and set(ids) <= set(candidate_ids), "invalid_domain_label_or_positive_ids")
        require(row["qrels_scope"] in {"complete_candidate1000", "known_positives", "not_applicable"},
                "qrels_scope_required")
        if label == "id":
            require(bool(ids) and row["qrels_scope"] != "not_applicable", "id_requires_positive_evidence")
        else:
            require(not ids and row["qrels_scope"] == "not_applicable", "diagnostic_label_not_retrieval_qrels")
        if row["query_id"] in seed_by_id:
            require(canonical(row) == canonical(seed_by_id[row["query_id"]]), "historical_seed_changed")
        else:
            require(row["review_status"] == "reviewed", "new_labels_require_review")
    require(dict(Counter(r["label"] for r in rows)) == COUNTS, "label_counts_mismatch")
    require(receipt.get("schema") == "issue244-label-receipt-v1"
            and receipt.get("snapshot") == "home-interior-1000-v1"
            and receipt.get("candidate_ids_sha256") == CANDIDATES_SHA256
            and receipt.get("queries_sha256") == queries_sha256, "label_receipt_binding_mismatch")
    require(receipt.get("validation_only") is True and receipt.get("near_duplicate_groups_reviewed") is True
            and receipt.get("published_test_intents_excluded") is True
            and receipt.get("domain_labels_from_scores") is False,
            "label_and_split_review_receipt_required")
    require(receipt.get("query_group_ids") == sorted(r["query_group_id"] for r in rows)
            and all(isinstance(receipt.get(k), str) and receipt[k].strip()
                    for k in ("reviewed_by", "review_reference")), "group_review_provenance_required")
    return sorted(rows, key=lambda r: r["query_id"])


def read_inputs(protocol, candidate_ids):
    require(protocol["status"] == "locked_before_model_run", "reviewed_inputs_not_locked")
    paths = {name: (REPO / protocol[name + "_path"]).resolve() for name in ("queries", "receipt", "seed")}
    require(paths["queries"].is_relative_to((REPO / "data/processed/issue244").resolve())
            and paths["queries"].suffix == ".jsonl"
            and paths["receipt"].is_relative_to((REPO / "data/processed/issue244").resolve())
            and paths["receipt"].suffix == ".json", "dedicated_issue244_input_paths_required")
    for name, path in paths.items():
        require(path.is_relative_to(REPO.resolve()) and file_hash(path) == protocol[name + "_sha256"],
                name + "_hash_or_path_mismatch")
    rows, seed = read_rows(paths["queries"]), read_rows(paths["seed"])
    receipt = strict_json(paths["receipt"].read_bytes())
    return validate_rows(protocol, rows, receipt, seed, candidate_ids, protocol["queries_sha256"])


def operating_points(rows, samples, protocol):
    """Offline only. Same translated rankings; no model/query reruns per threshold."""
    from evaluation.metrics.recall import recall_at_k
    from evaluation.metrics.ranking import ndcg_at_k

    require(len(rows) == 40 and dict(Counter(r["label"] for r in rows)) == COUNTS,
            "observation_label_counts_mismatch")
    by_id = {s["query_id"]: s for s in samples}
    require(len(by_id) == len(samples) == len(rows) and set(by_id) == {r["query_id"] for r in rows},
            "missing_or_duplicate_observation")
    # An error never enters either OOD denominator as rejection/acceptance.
    errors = [s for s in samples if s.get("status") != "ok"]
    expected = expected_identity()
    for row in rows:
        sample = by_id[row["query_id"]]
        if sample.get("status") != "ok":
            continue
        provenance = sample["query_processing"]
        require(provenance["original_query"] == row["query"]
                and provenance["input_language"] == "vi" and provenance["retrieval_language"] == "en"
                and provenance["mode"] == "translated" and provenance["cache_hit"] is False
                and all(provenance[k] == expected[k] for k in ("processor_version", "translator_model",
                       "translator_revision", "translator_preprocessing")), "observation_pipeline_mismatch")
        normalized_query(provenance["retrieval_query"])
        require(sample.get("identity") == expected and sample.get("versions") == {
            "model_version": expected["model_id"] + "@" + expected["model_revision"],
            "index_version": expected["index_version"], "config_version": expected["config_version"],
            "dataset_snapshot": expected["dataset_snapshot"]}, "observation_identity_mismatch")
        ranking = sample["ranking"]
        require(isinstance(ranking, list) and len(ranking) <= 200, "invalid_observation_window")
        require(all(isinstance(h, dict) and set(h) == {"asset_id", "score"}
                    and isinstance(h["asset_id"], str) and h["asset_id"]
                    and type(h["score"]) in (int, float) and isfinite(h["score"])
                    and -1 <= h["score"] <= 1 for h in ranking), "invalid_observation_score")
        require(len({h["asset_id"] for h in ranking}) == len(ranking)
                and ranking == sorted(ranking, key=lambda h: (-h["score"], h["asset_id"])),
                "invalid_observation_ranking")
    eligible = [s for s in samples if s.get("status") == "ok"
                and s.get("decision", {}).get("state") == "not_applied"
                and s.get("decision", {}).get("reason") == "policy_not_validated"]
    coverage = len(eligible) / len(rows)
    signal_coverage = sum(s.get("status") == "ok" and bool(s.get("ranking")) for s in samples) / len(rows)
    if errors or coverage != 1:
        return {"decision": "keep_disabled", "reason": "query_errors_or_ineligible_observations",
                "query_errors": len(errors), "eligibility_coverage": coverage, "signal_coverage": signal_coverage,
                "operating_points": [], "selected_threshold": None}
    before = [{"query_id": r["query_id"], "relevant_asset_ids": r["relevant_asset_ids"],
               "retrieved_asset_ids": [h["asset_id"] for h in by_id[r["query_id"]]["ranking"]]}
              for r in rows if r["label"] == "id"]
    def quality(records):
        return {"known_positive_recall10": recall_at_k(records, 10)["macro_average"],
                "binary_ndcg10": ndcg_at_k(records, 10)["macro_average"]}
    baseline, points = quality(before), []
    for threshold in protocol["threshold_grid"]:
        accepted, empty = {}, 0
        for row in rows:
            ranking = by_id[row["query_id"]]["ranking"]
            if not ranking:
                empty += 1
            accepted[row["query_id"]] = bool(ranking and ranking[0]["score"] >= threshold)
        n_id, n_ood = COUNTS["id"], COUNTS["ood"]
        fr = sum(bool(by_id[r["query_id"]]["ranking"]) and not accepted[r["query_id"]]
                 for r in rows if r["label"] == "id")
        fa = sum(accepted[r["query_id"]] for r in rows if r["label"] == "ood")
        after = quality([{**r, "retrieved_asset_ids": r["retrieved_asset_ids"] if accepted[r["query_id"]] else []}
                         for r in before])
        point = {"threshold": threshold, "id_false_rejection": {"count": fr, "denominator": n_id, "rate": fr / n_id},
                 "ood_false_acceptance": {"count": fa, "denominator": n_ood, "rate": fa / n_ood},
                 "empty_before_threshold": empty,
                 "id_empty_before_threshold": sum(not by_id[r["query_id"]]["ranking"] for r in rows if r["label"] == "id"),
                 "id_quality_before": baseline, "id_quality_after": after}
        for label in ("snapshot_missing", "ambiguous"):
            point[label] = {"accepted": sum(accepted[r["query_id"]] for r in rows if r["label"] == label),
                            "denominator": COUNTS[label]}
        rule = protocol["selection"]
        point["passes"] = (fr / n_id <= rule["maximum_id_false_rejection_rate"]
                           and fa / n_ood <= rule["maximum_ood_false_acceptance_rate"]
                           and signal_coverage >= rule["minimum_signal_coverage"]
                           and all(after[k] >= baseline[k] for k in baseline))
        points.append(point)
    passing = [p for p in points if p["passes"]]
    best = min(passing, key=lambda p: (p["ood_false_acceptance"]["rate"], p["threshold"])) if passing else None
    return {"decision": "validated_candidate_for_owner_review" if best else "keep_disabled",
            "reason": "validation_criteria_met" if best else "no_operating_point_passes",
            "query_errors": 0, "eligibility_coverage": coverage, "signal_coverage": signal_coverage,
            "selected_threshold": None if best is None else best["threshold"],
            "selected_operating_point": best, "operating_points": points}
