"""#244 retrieval policy artifact; independent of the English C4 HTTP schema.

Only stdlib imports: input/preflight tooling must not load a second ML runtime.
Hashes identify bytes/configuration, never evidence of label correctness.
"""

from dataclasses import dataclass
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re


POLICY_VERSION = "issue244-vi-c5-ood-v1"
SIGNAL_VERSION = "vi-translated-c5-top1-full-precision-ge-v1"
PROCESSOR_VERSION = "issue240-vi-query-v1-8b32593b9a0cd145984bae7c370b526f5298133273f849b93243b18099b88c89"
INDEX_MANIFEST_SHA256 = "8f14d72383ca0d390664be93d5d2ef19c31cb74749ec9b6b63636c96e30120cd"
CANDIDATES_SHA256 = "8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64"
SOURCE_SHA256 = "7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73"
# Filled from the exact packaged JSON bytes, not from a user supplied artifact.
PACKAGED_POLICY_SHA256 = "63532b0fd77fd1fcc4d039769248e9f6de4a70defc7e5c08d9a2473ed04056f6"


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def is_sha256(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate_json_key")
            result[key] = value
        return result

    def invalid_constant(_):
        raise ValueError("nonfinite_json_number")

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid_constant)


def expected_identity():
    # Fresh dict each time; no mutable global identity or caller-provided pins.
    return {
        "mode": "clip_text_to_preview", "input_language": "vi",
        "retrieval_language": "en", "processing_mode": "translated", "filters": {},
        "candidate_count": 1000, "candidate_ids_sha256": CANDIDATES_SHA256,
        "source_manifest_sha256": SOURCE_SHA256,
        "dataset_snapshot": "home-interior-1000-v1-sha256:" + SOURCE_SHA256,
        "model_id": "openai/clip-vit-base-patch32",
        "model_revision": "3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268",
        "dimension": 512, "normalization": "L2", "distance": "Cosine",
        "preprocessing_version": "clip-slow-processor-rgb-l2-v1",
        "index_version": "issue218-home-interior-1000-v1-clip-v1",
        "index_manifest_sha256": INDEX_MANIFEST_SHA256,
        "collection": "issue218_home_interior_1000_clip_v1",
        "vector_name": "clip_6f3a271647617274", "score_type": "cosine",
        "candidate_limit": 200,
        "base_config_version": "clip-text-exact-all-filtered-v1-k200",
        "config_version": "clip-text-exact-all-filtered-v1-k200+" + PROCESSOR_VERSION,
        "processor_version": PROCESSOR_VERSION,
        "translator_model": "Helsinki-NLP/opus-mt-vi-en",
        "translator_revision": "c8d2853e77f5fae31124d993e0b35176b1c8914e",
        "translator_preprocessing": "marian-vi-en-nfc-space-moses-greedy-v1",
        "audit_policy": "native-c5-cold-private-copy-before-first-query-v1",
    }


@dataclass(frozen=True)
class OODPolicy:
    version: str
    signal_version: str
    status: str
    threshold: float | None
    identity_json: str
    validation_report_sha256: str | None
    sha256: str


def load_policy(path=None, *, expected_sha256=None):
    if path is None:
        path = Path(__file__).with_name("vi_ood_policy.json")
        require(expected_sha256 is None or expected_sha256 == PACKAGED_POLICY_SHA256,
                "packaged_policy_pin_mismatch")
        expected_sha256 = PACKAGED_POLICY_SHA256
    require(is_sha256(expected_sha256), "external_policy_sha256_required")
    raw = Path(path).read_bytes()
    require(sha256(raw).hexdigest() == expected_sha256, "ood_policy_hash_mismatch")
    value = strict_json(raw)
    require(isinstance(value, dict) and set(value) == {
        "schema", "policy_version", "signal_version", "status", "threshold",
        "identity", "validation_report_sha256"}, "invalid_ood_policy_fields")
    require(value["schema"] == "issue244-vi-c5-ood-policy-v1"
            and value["policy_version"] == POLICY_VERSION
            and value["signal_version"] == SIGNAL_VERSION, "unsupported_ood_policy")
    require(canonical(value["identity"]) == canonical(expected_identity()), "ood_policy_identity_mismatch")
    threshold, status = value["threshold"], value["status"]
    if status == "validated_candidate":
        require(type(threshold) in (int, float) and isfinite(threshold) and -1 <= threshold <= 1
                and is_sha256(value["validation_report_sha256"]), "invalid_validated_ood_policy")
    else:
        require(status == "disabled_pending_validation" and threshold is None
                and value["validation_report_sha256"] is None, "invalid_disabled_ood_policy")
    return OODPolicy(POLICY_VERSION, SIGNAL_VERSION, status, threshold,
                     canonical(value["identity"]), value["validation_report_sha256"], expected_sha256)
