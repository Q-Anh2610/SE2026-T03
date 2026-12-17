"""Build a local C4 human-review packet from pinned bytes; no inference/network."""

import base64
from hashlib import sha256
import json
from pathlib import Path

from evaluation.model_comparison import member
from evaluation.ood_threshold import file_hash, validate_queries


FROZEN_SHA256 = "1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5"


def review_packet(repo, queries_path):
    repo = Path(repo).resolve()
    artifact = repo / "evaluation/configs/issue114-w6-retrieval.frozen.json"
    if file_hash(artifact) != FROZEN_SHA256:
        raise ValueError("frozen_artifact_hash_mismatch")
    frozen = json.loads(artifact.read_bytes())
    metadata_path = member(repo, frozen["files"]["candidate_metadata"]["path"])
    if file_hash(metadata_path) != frozen["files"]["candidate_metadata"]["sha256"]:
        raise ValueError("candidate_hash_mismatch")
    metadata = json.loads(metadata_path.read_bytes())
    by_id = {row["asset_id"]: row for row in metadata}
    if len(metadata) != len(by_id) or len(by_id) != 200:
        raise ValueError("candidate_count_mismatch")
    root = (repo / frozen["local_files"]["clip_input_root"]).resolve()
    if not root.is_relative_to(repo):
        raise ValueError("external_preview_root")
    ready_path = member(root, "ready.json")
    ready_pin = next(b["sha256"] for b in frozen["local_files"]["bindings"]
                     if b["path"] == ready_path.relative_to(repo).as_posix())
    if file_hash(ready_path) != ready_pin:
        raise ValueError("ready_hash_mismatch")
    ready = json.loads(ready_path.read_bytes())
    seen, assets = set(), []
    for row in ready:
        aid = row["metadata"]["asset_id"]
        if aid in seen or row["metadata"] != by_id.get(aid):
            raise ValueError("ready_metadata_mismatch")
        preview = member(root, row["image_path"])
        raw = preview.read_bytes()
        if sha256(raw).hexdigest() != row["preview_sha256"]:
            raise ValueError("preview_hash_mismatch")
        from PIL import Image
        with Image.open(preview) as picture:
            picture.verify()
        # Original bytes: no generated/replaced preview, remote URL or image edit.
        mime = "image/png" if raw.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg"
        assets.append({"metadata": by_id[aid], "preview_sha256": row["preview_sha256"],
                       "preview": "data:" + mime + ";base64," + base64.b64encode(raw).decode("ascii")})
        seen.add(aid)
    if seen != set(by_id):
        raise ValueError("ready_candidate_set_mismatch")
    queries = [json.loads(line) for line in Path(queries_path).read_text(encoding="utf-8").splitlines()]
    validate_queries(queries, set(by_id), reviewed=False)
    return {"schema_version": "issue209-human-review-v1", "queries_sha256": file_hash(queries_path),
            "candidate_sha256": file_hash(metadata_path), "ready_sha256": ready_pin,
            "queries": queries, "assets": sorted(assets, key=lambda a: a["metadata"]["asset_id"])}


def write_review_html(packet, output):
    template = Path(__file__).with_name("ood_review.html").read_text(encoding="utf-8")
    payload = json.dumps(packet, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    with Path(output).open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(template.replace("__C4_PACKET__", payload))
