"""Validation and scoring for a separate same-ID image benchmark."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re

from PIL import Image

from evaluation.metrics.ranking import hit_at_k


def image_signature(content: bytes) -> tuple[str, int]:
    """Use a byte hash and a grayscale difference hash to screen reused previews."""
    with Image.open(BytesIO(content)) as image:
        pixels = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS).tobytes()
    difference = 0
    for row in range(8):
        for col in range(8):
            offset = row * 9 + col
            difference = (difference << 1) | (pixels[offset] > pixels[offset + 1])
    return sha256(content).hexdigest(), difference


def validation_ids(asset_ids: list[str], seed: int, count: int) -> set[str]:
    def split_key(asset_id):
        return sha256(f"{seed}:split:{asset_id}".encode()).digest()

    return set(sorted(asset_ids, key=split_key)[:count])


def validate_queries(queries, candidates, preview_signatures, query_root: Path, policy):
    """Validate labeled inputs before loading the model or retrieving any query."""
    asset_ids = [row["target_asset_id"] for row in queries]
    if not 2 <= len(asset_ids) <= policy["maximum_queries"] or len(set(asset_ids)) != len(asset_ids):
        raise ValueError("invalid_query_count_or_repeated_target")
    if set(preview_signatures) != set(candidates):
        raise ValueError("preview_scope_mismatch")
    preview_hashes = {signature[0] for signature in preview_signatures.values()}
    if len(preview_hashes) != len(candidates):
        raise ValueError("duplicate_indexed_preview")
    validation = validation_ids(asset_ids, policy["seed"], max(1, 2 * len(queries) // 5))
    mesh_hashes = set()
    query_signatures = []
    result = []
    for row in queries:
        asset = candidates.get(row["target_asset_id"])
        if asset is None:
            raise ValueError("unknown_target_asset")
        asset_id, source_id = asset["asset_id"], asset["source_id"]
        if (not re.fullmatch(r"[0-9a-f]{32}", source_id) or row["source_id"] != source_id
                or row["query_id"] != f"sid-{source_id}" or row["query_group_id"] != asset_id
                or row["query_type"] != "same_id" or row["relevance"] != 2
                or row["split"] != ("validation" if asset_id in validation else "test")):
            raise ValueError("query_identity_or_split_mismatch")
        if (row["asset_source_url"] != asset["source_url"] or row["author"] != asset["author"]
                or row["license"] != "by" or asset["license"] != "by"
                or not row["mesh_url"].startswith(policy["mesh_source_prefix"])
                or not re.fullmatch(rf"glbs/[0-9-]+/{source_id}\.glb",
                                    row["mesh_url"].removeprefix(policy["mesh_source_prefix"]))):
            raise ValueError("mesh_provenance_mismatch")
        mesh_sha = row["mesh_sha256"]
        if not re.fullmatch(r"[0-9a-f]{64}", mesh_sha) or mesh_sha in mesh_hashes:
            raise ValueError("missing_or_duplicate_mesh")
        mesh_hashes.add(mesh_sha)

        content = (query_root / f"{source_id}.png").read_bytes()
        digest, signature = image_signature(content)
        if (digest != row["query_sha256"]
                or row["indexed_preview_sha256"] != preview_signatures[asset_id][0]):
            raise ValueError("query_or_preview_sha256_mismatch")
        if digest in preview_hashes:
            raise ValueError("query_reuses_indexed_preview")
        distance = min((signature ^ value).bit_count() for _, value in preview_signatures.values())
        if distance != row["minimum_indexed_dhash_distance"]:
            raise ValueError("preview_leakage_receipt_mismatch")
        if distance <= policy["dhash_reject_distance"] or any(
            (signature ^ previous).bit_count() <= policy["dhash_reject_distance"]
            for previous in query_signatures
        ):
            raise ValueError("query_near_duplicate")
        query_signatures.append(signature)
        result.append((row, content))
    return result


def summarize_hits(records, cutoffs):
    """Report a denominator per split, without silently discarding failed queries."""
    report = {}
    for split in ("validation", "test"):
        subset = [row for row in records if row["split"] == split]
        successful = [row for row in subset if "error" not in row]
        ranking_records = [{"query_id": row["query_id"],
                            "relevant_asset_ids": [row["target_asset_id"]],
                            "retrieved_asset_ids": [hit["asset_id"] for hit in row["top_hits"]]}
                           for row in successful]
        metrics = {}
        if subset and len(successful) == len(subset):
            for k in cutoffs:
                metric = hit_at_k(ranking_records, k)
                metrics[f"hit@{k}"] = {"hits": sum(row["hit"] for row in metric["per_query"]),
                                       "denominator": len(subset), "value": metric["macro_average"]}
        report[split] = {"queries": len(subset), "succeeded": len(successful),
                         "failed": len(subset) - len(successful), "metrics": metrics}
    return report
