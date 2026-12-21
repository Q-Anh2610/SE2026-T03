"""C4 offline query-level policy/report; never opens an encoder or an index."""

from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path

from evaluation.metrics.ranking import hit_at_k, ndcg_at_k
from evaluation.metrics.recall import recall_at_k


LABELS = {"id", "ood", "snapshot_missing", "ambiguous"}
ERRORS = {"dependency_error", "invalid_input"}
STATES = ("accepted", "rejected_by_threshold", "empty_before_threshold",
          "dependency_error", "invalid_input")
SIGNAL_VERSION = "query-top1-full-precision-ge-v1"


def file_hash(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def _number(value):
    return type(value) in (int, float) and isfinite(value)


def _rate(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
            "rate": numerator / denominator if denominator else None}


def validate_queries(queries, candidate_ids, *, reviewed=True):
    """Draft suggestions are not labels; only actual reviewers can finalize them."""
    if not isinstance(queries, list) or not queries:
        raise ValueError("empty_queries")
    ids, texts = set(), set()
    groups = {}
    for row in queries:
        qid, text, group = row["query_id"], row["query"], row["query_group_id"]
        normalized = " ".join(text.casefold().split())
        if (not isinstance(qid, str) or not qid.strip() or qid in ids
                or not 1 <= len(text.strip()) <= 500 or normalized in texts
                or row["language"] != "en" or row["split"] != "validation"
                or not isinstance(group, str) or not group.strip()
                or not isinstance(row["provenance"], str) or not row["provenance"].strip()):
            raise ValueError("invalid_query_identity_or_scope")
        ids.add(qid)
        texts.add(normalized)
        if group in groups and groups[group] != row["split"]:
            raise ValueError("query_group_split_leakage")
        groups[group] = row["split"]
        positives = row["relevant_asset_ids"]
        if (not isinstance(positives, list) or not all(isinstance(p, str) for p in positives)
                or len(positives) != len(set(positives)) or not set(positives) <= candidate_ids):
            raise ValueError("invalid_positive_ids")
        if reviewed:
            review = row["review"]
            if (row["label"] not in LABELS or review["status"] != "reviewed"
                    or not all(isinstance(review.get(k), str) and review[k].strip()
                               for k in ("reviewer", "reviewed_at", "rationale"))
                    or review.get("near_duplicate_groups_checked") is not True
                    or review.get("candidate_coverage") != "all_200_metadata_and_previews"):
                raise ValueError("unreviewed_label")
            if (row["label"] == "id") != bool(positives):
                raise ValueError("label_positive_mismatch")
    return Counter(row["label"] for row in queries)


def validate_criteria(criteria):
    """Share preregistered criteria validation between lock gate and reporter."""
    minimums = ("min_id", "min_ood")
    rates = ("max_id_false_rejection", "max_ood_false_acceptance",
             "min_ood_acceptance_drop", "max_ndcg10_loss")
    if (not isinstance(criteria, dict)
            or any(type(criteria.get(k)) is not int or criteria[k] < 1 for k in minimums)
            or any(not _number(criteria.get(k)) or not 0 <= criteria[k] <= 1 for k in rates)):
        raise ValueError("invalid_selection_criteria")


def check_lock(protocol, queries_path, candidate_path, *, expected_protocol_sha256):
    """Fail closed before scoring; the expected hash must come from the run agreement."""
    if (len(expected_protocol_sha256) != 64
            or file_hash(protocol) != expected_protocol_sha256):
        raise ValueError("protocol_hash_mismatch")
    document = json.loads(Path(protocol).read_bytes())
    authorization = document["run_authorization"]
    if (document["status"] != "locked" or not isinstance(authorization, dict)
            or not all(isinstance(authorization.get(k), str) and authorization[k].strip()
                       for k in ("approved_by", "approved_at", "scope"))):
        raise ValueError("protocol_not_locked_or_run_not_authorized")
    if (document.get("schema_version") != "issue209-ood-protocol-v1"
            or document.get("language") != "en" or document.get("filters") != {}
            or document.get("split") != "validation"
            or set(document["profiles"]) != {"clip", "rrf"}):
        raise ValueError("protocol_scope_mismatch")
    if (file_hash(queries_path) != document["queries_sha256"]
            or file_hash(candidate_path) != document["candidate_sha256"]):
        raise ValueError("input_hash_mismatch")
    queries = [json.loads(line) for line in Path(queries_path).read_text(encoding="utf-8").splitlines()]
    candidates = {row["asset_id"] for row in json.loads(Path(candidate_path).read_bytes())}
    if len(candidates) != 200 or len(queries) != document["query_count"]:
        raise ValueError("query_or_candidate_count_mismatch")
    counts = validate_queries(queries, candidates)
    if dict(counts) != document["label_counts"]:
        raise ValueError("label_counts_mismatch")
    validate_criteria(document.get("criteria"))
    if (counts["id"] < document["criteria"]["min_id"]
            or counts["ood"] < document["criteria"]["min_ood"]):
        raise ValueError("insufficient_reviewed_labels_before_run")
    for profile in document["profiles"].values():
        if profile["signal_version"] != SIGNAL_VERSION or profile["identity"]["filters"] != {}:
            raise ValueError("signal_or_filter_scope_mismatch")
        _validate_thresholds(profile)
    if (document["profiles"]["clip"]["identity"]["score_type"] != "cosine"
            or document["profiles"]["rrf"]["identity"]["score_type"] != "rrf"):
        raise ValueError("profile_score_type_mismatch")
    return document, queries, candidates


def observation_from_result(query_id, result, profile):
    """Serialize existing CLIPTextSource / C3 outputs; no retrieval reimplementation.

    Lazy backend imports keep offline statistics independent of model dependencies.
    This function does not call search_text or catch dependency failures.
    """
    from app.search.experimental_text_search import FusionSearchResult, SourceRanking

    if isinstance(result, SourceRanking):
        identity = {"score_type": result.score_type,
                    "config_version": result.provenance.config_version,
                    "candidate_snapshot": result.provenance.dataset_snapshot,
                    "source_manifest_sha256": result.provenance.source_manifest_sha256,
                    "filters": result.filters, "sources": [asdict(result.provenance)]}
    elif isinstance(result, FusionSearchResult):
        identity = {"score_type": result.score_type, "config_version": result.config_version,
                    "candidate_snapshot": result.candidate_snapshot,
                    "source_manifest_sha256": result.source_manifest_sha256,
                    "filters": result.filters, "sources": [asdict(p) for p in result.sources],
                    "parameters": result.parameters,
                    "candidate_ids_sha256": result.candidate_ids_sha256,
                    "corpus_sha256": result.corpus_sha256, "recipe_version": result.recipe_version}
    else:
        raise ValueError("unsupported_service_result")
    if identity != profile["identity"]:
        raise ValueError("result_config_score_type_or_provenance_mismatch")
    return {"query_id": query_id, "status": "success", "identity": identity,
            "hits": [asdict(hit) for hit in result.hits], "raw_result": asdict(result)}


def _validate_thresholds(profile):
    score_type = profile["identity"]["score_type"]
    limits = {"cosine": (-1, 1), "rrf": (0, 2 / 21)}
    if score_type not in limits or profile["signal_version"] != SIGNAL_VERSION:
        raise ValueError("unsupported_score_type_or_signal")
    thresholds = profile["threshold_candidates"]
    lo, hi = limits[score_type]
    if (not thresholds or any(not _number(t) or not lo <= t <= hi for t in thresholds)
            or len(thresholds) != len(set(thresholds))):
        raise ValueError("invalid_threshold_candidates")


def classify(observation, profile, threshold):
    """None means no-threshold baseline. Errors and pre-existing empty stay separate."""
    _validate_thresholds(profile)
    if threshold is not None and (not _number(threshold)
                                  or threshold not in profile["threshold_candidates"]):
        raise ValueError("threshold_not_preregistered")
    status = observation["status"]
    if status in ERRORS:
        if observation.get("hits") or not observation.get("reason_code"):
            raise ValueError("invalid_error_observation")
        return status
    if status != "success" or observation["identity"] != profile["identity"]:
        raise ValueError("observation_config_or_score_type_mismatch")
    hits = observation["hits"]
    if not isinstance(hits, list) or len(hits) > 200:
        raise ValueError("invalid_ranking")
    lo, hi = (-1, 1) if profile["identity"]["score_type"] == "cosine" else (0, 2 / 21)
    ids = []
    for hit in hits:
        if (not isinstance(hit["asset_id"], str) or not hit["asset_id"].strip()
                or not _number(hit["score"]) or not lo <= hit["score"] <= hi):
            raise ValueError("invalid_hit")
        ids.append(hit["asset_id"])
    if (len(ids) != len(set(ids))
            or hits != sorted(hits, key=lambda h: (-h["score"], h["asset_id"]))):
        raise ValueError("duplicate_or_unsorted_ranking")
    if not hits:
        return "empty_before_threshold"
    return ("accepted" if threshold is None or hits[0]["score"] >= threshold
            else "rejected_by_threshold")


def operating_point(queries, observations, profile, threshold, candidate_ids):
    """All ID queries remain in retrieval denominators, including errors/rejections."""
    validate_queries(queries, candidate_ids)
    by_id = {o["query_id"]: o for o in observations}
    if (len(by_id) != len(observations) or set(by_id) != {q["query_id"] for q in queries}):
        raise ValueError("missing_duplicate_or_extra_observation")
    counts = {label: Counter({state: 0 for state in STATES}) for label in sorted(LABELS)}
    metrics, decisions, errors = [], [], []
    for query in queries:
        observation = by_id[query["query_id"]]
        state = classify(observation, profile, threshold)
        if any(h["asset_id"] not in candidate_ids for h in observation.get("hits", [])):
            raise ValueError("hit_outside_candidate_snapshot")
        counts[query["label"]][state] += 1
        decisions.append({"query_id": query["query_id"], "state": state,
                          "top1": observation["hits"][0]["score"]
                          if state not in ERRORS and observation["hits"] else None})
        if state in ERRORS:
            errors.append({"query_id": query["query_id"], "state": state,
                           "reason_code": observation["reason_code"]})
        if query["label"] == "id":
            metrics.append({"query_id": query["query_id"],
                            "relevant_asset_ids": query["relevant_asset_ids"],
                            "retrieved_asset_ids": [h["asset_id"] for h in observation["hits"]]
                            if state == "accepted" else []})
    rates = {}
    for label, states in counts.items():
        total = sum(states.values())
        successful = total - states["dependency_error"] - states["invalid_input"]
        rates[label] = {"total": total, "successful": successful, "states": dict(states),
                       "accepted_all": _rate(states["accepted"], total),
                       "accepted_successful": _rate(states["accepted"], successful),
                       "rejected_by_threshold_all": _rate(states["rejected_by_threshold"], total),
                       "rejected_by_threshold_successful": _rate(states["rejected_by_threshold"], successful)}
    quality = {"denominator": len(metrics)}
    if metrics:
        quality.update({"recall@5": recall_at_k(metrics, 5)["macro_average"],
                        "recall@10": recall_at_k(metrics, 10)["macro_average"],
                        "hit@5": hit_at_k(metrics, 5)["macro_average"],
                        "hit@10": hit_at_k(metrics, 10)["macro_average"],
                        "ndcg@10": ndcg_at_k(metrics, 10)["macro_average"]})
    return {"threshold": threshold, "groups": rates, "id_retrieval": quality,
            "errors": errors, "decisions": decisions,
            "id_false_rejection": rates["id"]["rejected_by_threshold_successful"],
            "ood_false_acceptance": rates["ood"]["accepted_successful"]}


def evaluate(queries, observations, profile, candidate_ids, criteria):
    """Fixed candidates + fixed criteria; no tuning on historical held-out queries."""
    validate_criteria(criteria)
    points = [operating_point(queries, observations, profile, t, candidate_ids)
              for t in [None, *profile["threshold_candidates"]]]
    baseline = points[0]
    enough = (baseline["groups"]["id"]["total"] >= criteria["min_id"]
              and baseline["groups"]["ood"]["total"] >= criteria["min_ood"])
    if baseline["errors"] or not enough:
        return {"decision": "insufficient_evidence", "threshold": None,
                "reason": "execution_errors_or_insufficient_reviewed_labels", "operating_points": points}
    eligible = []
    for point in points[1:]:
        fr = point["id_false_rejection"]["rate"]
        fa = point["ood_false_acceptance"]["rate"]
        base_fa = baseline["ood_false_acceptance"]["rate"]
        loss = baseline["id_retrieval"]["ndcg@10"] - point["id_retrieval"]["ndcg@10"]
        if (fr <= criteria["max_id_false_rejection"] and fa <= criteria["max_ood_false_acceptance"]
                and base_fa - fa >= criteria["min_ood_acceptance_drop"]
                and loss <= criteria["max_ndcg10_loss"]):
            eligible.append(point)
    # Preregistered: minimum OOD acceptance, ID rejection, quality loss, then threshold.
    chosen = min(eligible, key=lambda p: (p["ood_false_acceptance"]["rate"],
                 p["id_false_rejection"]["rate"], -p["id_retrieval"]["ndcg@10"], p["threshold"])) if eligible else None
    return {"decision": "use_within_evaluated_scope" if chosen else "do_not_use",
            "threshold": chosen["threshold"] if chosen else None,
            "signal_version": SIGNAL_VERSION, "score_type": profile["identity"]["score_type"],
            "config_version": profile["identity"]["config_version"],
            "operating_points": points}
