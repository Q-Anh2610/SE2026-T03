"""Build/audit C5 độc lập; không thay các manifest/factory candidate200."""

from contextlib import ExitStack, closing
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
from math import isclose, isfinite, sqrt
from pathlib import Path
import re
import shutil
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient

from app.search.index_manifest import _portable_path
from app.search.qdrant_store import IndexConfig, QdrantStore


SNAPSHOT = "home-interior-1000-v1"
ASSET_COUNT = 1000
SOURCE_SHA256 = "7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73"
CANDIDATES_SHA256 = "8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64"
PROFILES = {
    "clip": ("openai/clip-vit-base-patch32", "3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268",
             512, "clip-slow-processor-rgb-l2-v1", 8),
    "e5": ("intfloat/multilingual-e5-small", "614241f622f53c4eeff9890bdc4f31cfecc418b3",
           384, "e5-fast-right-truncate512-mask-mean-fp32-l2-v1", 16),
}


def require(condition, code):
    if not condition:
        raise ValueError(code)


def digest(raw):
    return sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def read_member(root, name):
    _portable_path(name)
    root = Path(root).resolve()
    path = (root / name).resolve()
    require(path.is_relative_to(root) and path.is_file(), "unsafe_or_missing_member")
    return path.read_bytes()


def write_json(path, value):
    with Path(path).open("xb") as stream:
        stream.write(json_bytes(value))


@dataclass(frozen=True)
class PreparedSnapshot:
    root: Path
    config_sha256: str
    config: dict
    records: list
    ready: list
    corpus: list


def load_prepared(root, *, expected_config_sha256):
    """Hash kỳ vọng do caller chốt ngoài artifact; không lấy từ chính artifact."""
    require(bool(re.fullmatch(r"[0-9a-f]{64}", expected_config_sha256)), "invalid_config_pin")
    root = Path(root).resolve()
    raw = read_member(root, "config-draft.json")
    require(digest(raw) == expected_config_sha256, "prepared_config_hash_mismatch")
    config = json.loads(raw)
    require(config.get("schema_version") == "issue218-index-plan-draft-v1"
            and config.get("snapshot") == SNAPSHOT and config.get("asset_count") == ASSET_COUNT,
            "prepared_snapshot_mismatch")
    require(config.get("status") == "draft_not_authorized" and config.get("run_authorization") is None
            and config.get("executed") and not any(config["executed"].values()),
            "prepared_receipt_is_not_run_authorization")
    require(config.get("common") == {"device": "cpu", "distance": "Cosine", "local_files_only": True,
            "normalization": "L2", "point_id": "uuid5(NAMESPACE_URL, 'ai04/asset/{asset_id}')",
            "seed": 0, "torch_interop_threads": 4, "torch_threads": 4}, "prepared_common_policy_mismatch")
    require(set(config.get("prepared_sha256", {})) == {
        "source.json", "candidate-ids.txt", "package-preview-map.csv", "snapshot-manifest.json",
        "ready.json", "corpus.jsonl", "corpus-manifest.json", "point-id-map.json"}, "prepared_file_set_mismatch")
    for name, expected in config["prepared_sha256"].items():
        require(digest(read_member(root, name)) == expected, "prepared_member_hash_mismatch")
    require(digest(read_member(root, "source.json")) == SOURCE_SHA256
            and digest(read_member(root, "candidate-ids.txt")) == CANDIDATES_SHA256,
            "prepared_source_or_candidates_mismatch")
    records = json.loads(read_member(root, "source.json"))
    ids = [row["asset_id"] for row in records]
    require(len(ids) == ASSET_COUNT and len(set(ids)) == ASSET_COUNT
            and read_member(root, "candidate-ids.txt").decode("utf-8").splitlines() == ids,
            "prepared_ids_mismatch")
    ready = json.loads(read_member(root, "ready.json"))
    corpus = [json.loads(line) for line in read_member(root, "corpus.jsonl").splitlines()]
    require([row["metadata"] for row in ready] == records
            and [row["asset_id"] for row in corpus] == sorted(ids)
            and all(isinstance(row["passage"], str) and row["passage"].strip() for row in corpus),
            "prepared_ready_or_corpus_mismatch")
    expected_points = [{"asset_id": aid, "point_id": str(uuid5(NAMESPACE_URL, f"ai04/asset/{aid}"))}
                       for aid in sorted(ids)]
    require(json.loads(read_member(root, "point-id-map.json")) == expected_points, "point_map_mismatch")
    manifest = json.loads(read_member(root, "corpus-manifest.json"))
    require(manifest.get("snapshot") == SNAPSHOT and manifest.get("asset_count") == ASSET_COUNT
            and manifest.get("asset_ids") == sorted(ids) and manifest.get("prefix_in_corpus") is False
            and manifest.get("recipe_version") == "e5-metadata-passage-v1-draft"
            and manifest.get("corpus_sha256") == digest(read_member(root, "corpus.jsonl"))
            and manifest.get("source_manifest_sha256") == SOURCE_SHA256,
            "corpus_manifest_mismatch")
    for row in ready:
        require(row["image_path"].startswith("previews/")
                and digest(read_member(root, row["image_path"])) == row["checksum"],
                "prepared_preview_hash_mismatch")
    for profile, (model, revision, dimension, preprocessing, batch) in PROFILES.items():
        value = config["profiles"][profile]
        require(tuple(value.get(k) for k in ("model_id", "model_revision", "dimension",
                                             "preprocessing_version", "batch_size"))
                == (model, revision, dimension, preprocessing, batch), "prepared_profile_mismatch")
        require(value["collection"] == f"issue218_home_interior_1000_{profile}_v1"
                and value["index_version"] == f"issue218-home-interior-1000-v1-{profile}-v1",
                "prepared_index_identity_mismatch")
    require(config["profiles"]["clip"].get("processor_use_fast") is False
            and config["profiles"]["clip"].get("max_text_tokens") == 77
            and config["profiles"]["e5"].get("tokenizer_use_fast") is True
            and config["profiles"]["e5"].get("max_text_tokens") == 512
            and config["profiles"]["e5"].get("padding_side") == "right"
            and config["profiles"]["e5"].get("truncation_side") == "right"
            and config["profiles"]["e5"].get("passage_prefix") == "passage: "
            and config["profiles"]["e5"].get("query_prefix") == "query: "
            and config["profiles"]["e5"].get("recipe_version") == "e5-metadata-passage-v1-draft",
            "prepared_tokenizer_policy_mismatch")
    return PreparedSnapshot(root, expected_config_sha256, config, records, ready, corpus)


def index_config(prepared, profile):
    require(profile in PROFILES, "unsupported_c5_profile")
    model, revision, dimension, preprocessing, _ = PROFILES[profile]
    return IndexConfig(model, revision, dimension, preprocessing,
                       f"{SNAPSHOT}-sha256:{SOURCE_SHA256}",
                       prepared.config["profiles"][profile]["index_version"])


def metadata_for(prepared, profile, row):
    if profile == "clip":
        return dict(row)
    return {**row, "_corpus": {
        "sha256": prepared.config["prepared_sha256"]["corpus.jsonl"],
        "manifest_sha256": prepared.config["prepared_sha256"]["corpus-manifest.json"],
        "recipe_version": "e5-metadata-passage-v1-draft",
    }}


def submitted_records(prepared, profile, embedded):
    config = index_config(prepared, profile)
    store = QdrantStore(None, collection_name=prepared.config["profiles"][profile]["collection"], config=config)
    return sorted([{"point_id": str(uuid5(NAMESPACE_URL, f"ai04/asset/{row['asset_id']}")),
                    "payload": {**row["metadata"], "model_version": f"{config.model_id}@{config.model_revision}",
                                "index_version": config.index_version,
                                "_index": {**asdict(config), "distance": "Cosine"}},
                    "vector": {store.vector_name: [float(v) for v in row["vector"]]}}
                   for row in embedded], key=lambda item: item["point_id"])


def audit_index(prepared, profile, client):
    config = index_config(prepared, profile)
    store = QdrantStore(client, collection_name=prepared.config["profiles"][profile]["collection"], config=config)
    store.validate_collection()
    require(client.count(store.collection_name, exact=True).count == ASSET_COUNT, "index_count_mismatch")
    metadata = {row["asset_id"]: metadata_for(prepared, profile, row) for row in prepared.records}
    found, cursors, offset = {}, set(), None
    while True:
        page, offset = client.scroll(store.collection_name, limit=256, offset=offset,
                                     with_payload=True, with_vectors=True)
        for point in page:
            aid = (point.payload or {}).get("asset_id")
            require(aid in metadata and aid not in found, "index_missing_extra_or_duplicate_id")
            require(str(point.id) == str(uuid5(NAMESPACE_URL, f"ai04/asset/{aid}")), "index_point_id_mismatch")
            expected = {**metadata[aid], "model_version": f"{config.model_id}@{config.model_revision}",
                        "index_version": config.index_version, "_index": {**asdict(config), "distance": "Cosine"}}
            require(point.payload == expected, "index_payload_mismatch")
            require(isinstance(point.vector, dict) and set(point.vector) == {store.vector_name}, "index_vector_name_mismatch")
            vector = point.vector[store.vector_name]
            require(len(vector) == config.dimension
                    and all(isinstance(v, (int, float)) and not isinstance(v, bool) and isfinite(v) for v in vector)
                    and isclose(sqrt(sum(v * v for v in vector)), 1.0, rel_tol=0, abs_tol=1e-5),
                    "index_vector_invalid")
            found[aid] = {"point_id": str(point.id), "payload": point.payload, "vector": point.vector}
        require(len(found) <= ASSET_COUNT, "index_count_overflow")
        if offset is None:
            break
        require(page and str(offset) not in cursors, "invalid_scroll_cursor")
        cursors.add(str(offset))
    require(set(found) == set(metadata), "index_id_set_mismatch")
    serialized = sorted(found.values(), key=lambda item: item["point_id"])
    return {"asset_count": len(found), "point_count": len(found),
            "point_payload_vector_sha256": digest(json_bytes(serialized))}


def check_encoder(prepared, profile, encoder):
    config = index_config(prepared, profile)
    require(tuple(getattr(encoder, k, None) for k in ("model_id", "revision", "dimension", "preprocessing_version"))
            == (config.model_id, config.model_revision, config.dimension, config.preprocessing_version),
            "incompatible_encoder")
    if profile == "e5":
        tokenizer = getattr(encoder, "tokenizer", None)
        require(getattr(encoder, "tokenizer_revision", None) == config.model_revision
                and getattr(encoder, "max_text_tokens", None) == 512
                and getattr(tokenizer, "is_fast", None) is True
                and getattr(tokenizer, "padding_side", None) == "right"
                and getattr(tokenizer, "truncation_side", None) == "right", "incompatible_e5_tokenizer")


def replay_idempotency(prepared, profile, embedded, output):
    """Replay cùng vectors, so exact persisted bytes sau mỗi lần đóng/mở.

    Qdrant local dùng float32 khi add và float64 khi update vector cosine.
    Không dùng equality của hai matrix RAM có normalization khác đường đi
    để kết luận idempotency. Cả hai bản persisted phải khớp input submitted.
    """
    output = Path(output)
    require(not output.exists(), "idempotency_output_exists")
    output.mkdir(parents=True, exist_ok=False)
    config = index_config(prepared, profile)
    expected = {"asset_count": ASSET_COUNT, "point_count": ASSET_COUNT,
                "point_payload_vector_sha256": digest(json_bytes(submitted_records(prepared, profile, embedded)))}
    observations = []
    for number in (1, 2):
        with closing(QdrantClient(path=str(output / "qdrant"))) as client:
            store = QdrantStore(client, collection_name=prepared.config["profiles"][profile]["collection"], config=config)
            require(store.upsert(embedded) == ASSET_COUNT, "idempotency_upsert_incomplete")
            in_memory = audit_index(prepared, profile, client)
        with closing(QdrantClient(path=str(output / "qdrant"))) as reopened:
            persisted = audit_index(prepared, profile, reopened)
        require(persisted == expected, "idempotency_persisted_data_changed")
        observations.append({"upsert": number, "in_memory": in_memory, "persisted": persisted})
    return {"status": "passed", "policy": "replay-closed-reopen-exact-submitted-v2",
            "upserts": 2, "encoder_calls": 0, "expected_submitted": expected,
            "observations": observations, **expected}


def validate_vectors(config, vectors, count):
    require(isinstance(vectors, list) and len(vectors) == count, "encoder_incomplete_batch")
    for vector in vectors:
        require(isinstance(vector, list) and len(vector) == config.dimension
                and all(isinstance(v, (int, float)) and not isinstance(v, bool) and isfinite(v) for v in vector)
                and isclose(sqrt(sum(v * v for v in vector)), 1.0, rel_tol=0, abs_tol=1e-5),
                "encoder_invalid_vector")


def copy_prepared(prepared, destination):
    names = set(prepared.config["prepared_sha256"]) | {
        row["image_path"] for row in prepared.ready} | {"config-draft.json", "CHECKSUMS.sha256"}
    for name in sorted(names):
        content = read_member(prepared.root, name)
        target = Path(destination) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(content)
    load_prepared(destination, expected_config_sha256=prepared.config_sha256)


def check_provenance(provenance):
    require(bool(re.fullmatch(r"[0-9a-f]{40}", provenance.get("source_sha", "")))
            and provenance.get("module_sha256") and provenance.get("package_versions")
            and provenance.get("source_sha_provenance") == "operator_supplied", "invalid_build_provenance")


def make_manifest(prepared, profile, provenance, audit):
    config = index_config(prepared, profile)
    store = QdrantStore(None, collection_name=prepared.config["profiles"][profile]["collection"], config=config)
    return {"schema_version": "issue218-index-manifest-v1", "profile": profile,
            "snapshot": SNAPSHOT, "asset_count": ASSET_COUNT, "point_count": ASSET_COUNT,
            "asset_ids": sorted(row["asset_id"] for row in prepared.records),
            "prepared_config_sha256": prepared.config_sha256,
            "index_config": asdict(config), "collection": store.collection_name,
            "vector_name": store.vector_name, "input_sha256": prepared.config["prepared_sha256"],
            "corpus_sha256": prepared.config["prepared_sha256"]["corpus.jsonl"] if profile == "e5" else None,
            "recipe_version": "e5-metadata-passage-v1-draft" if profile == "e5" else None,
            "normalization": "L2", "distance": "Cosine", "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "provenance": provenance, "audit": audit}


def adopt_partial_clip(prepared, origin_clip, output, *, origin, provenance, checkpoint):
    """Kiểm và dùng lại persisted CLIP trên cold copy; không nhận/nạp encoder.

    Caller giữ OS locks của origin và pin toàn bộ origin files. Không sửa hoặc
    bổ sung receipts vào lượt cũ. Dữ liệu copy chỉ trở thành artifact thành công
    sau audit IDs/payload/vectors và replay idempotency v2 trên storage riêng.
    """
    from app.search.rebuild_audit import storage_hashes
    require(callable(checkpoint), "missing_recovery_checkpoint")
    check_provenance(provenance)
    output, origin_clip = Path(output).resolve(), Path(origin_clip).resolve()
    require(not output.exists() and not output.is_relative_to(origin_clip)
            and not origin_clip.is_relative_to(output)
            and not output.is_relative_to(prepared.root) and not prepared.root.is_relative_to(output),
            "unsafe_or_existing_recovery_output")
    require(storage_hashes(origin_clip / "qdrant") == origin["clip_storage_sha256"], "origin_storage_changed")
    prepared = load_prepared(prepared.root, expected_config_sha256=prepared.config_sha256)
    load_prepared(origin_clip / "inputs", expected_config_sha256=prepared.config_sha256)
    output.mkdir(parents=True, exist_ok=False)
    try:
        checkpoint()
        copy_prepared(prepared, output / "inputs")
        shutil.copytree(origin_clip / "qdrant", output / "qdrant", ignore=shutil.ignore_patterns(".lock"))
        require(storage_hashes(output / "qdrant") == origin["clip_storage_sha256"], "recovery_copy_mismatch")
        config = index_config(prepared, "clip")
        metadata = {row["asset_id"]: row for row in prepared.records}
        embedded, offset = [], None
        with closing(QdrantClient(path=str(output / "qdrant"))) as client:
            persisted = audit_index(prepared, "clip", client)
            store = QdrantStore(client, collection_name=prepared.config["profiles"]["clip"]["collection"], config=config)
            while True:
                checkpoint()
                page, offset = client.scroll(store.collection_name, limit=256, offset=offset,
                                             with_payload=True, with_vectors=True)
                embedded.extend({"asset_id": p.payload["asset_id"],
                                 "metadata": metadata[p.payload["asset_id"]],
                                 "vector": list(p.vector[store.vector_name])} for p in page)
                require(len(embedded) <= ASSET_COUNT, "recovery_scroll_overflow")
                if offset is None:
                    break
                require(page, "recovery_scroll_invalid")
        expected = {"asset_count": ASSET_COUNT, "point_count": ASSET_COUNT,
                    "point_payload_vector_sha256": digest(json_bytes(submitted_records(prepared, "clip", embedded)))}
        require(persisted == expected, "recovered_vectors_or_payload_mismatch")
        checkpoint()
        idempotency = replay_idempotency(prepared, "clip", embedded, output / "idempotency")
        checkpoint()
        require(storage_hashes(output / "qdrant") == origin["clip_storage_sha256"], "recovered_storage_modified")
        require(storage_hashes(origin_clip / "qdrant") == origin["clip_storage_sha256"], "origin_storage_modified")
        provenance = {**provenance, "vector_origin": {
            "policy": "reuse-verified-persisted-clip-no-reencode-v1", "source_sha": origin["source_sha"],
            "plan_sha256": origin["plan_sha256"], "run_summary_sha256": origin["summary_sha256"],
            "clip_storage_sha256": origin["clip_storage_sha256"]}}
        manifest = make_manifest(prepared, "clip", provenance, persisted)
        write_json(output / "persistence-audit.json", {
            "policy": "recovered-persisted-clip-exact-v1", "origin": origin,
            "expected_reused_vectors": expected, "persisted_copy": persisted,
            "limit": "Recovered persisted vectors; no new independent encoder output was created."})
        write_json(output / "idempotency-audit.json", idempotency)
        write_json(output / "build-receipt.json", {"status": "passed", "profile": "clip",
            "mode": "reused_persisted_vectors", "asset_encode_attempts": 0, "encoded": 0,
            "reused_vectors": ASSET_COUNT, "origin_asset_encode_attempts": ASSET_COUNT,
            "upserted_this_run": 0, "point_count": ASSET_COUNT, "failures": [], "retries": 0,
            "scope": "CLIP adoption-audit-idempotency; no encoder or retrieval calls"})
        write_json(output / "index-manifest.json", manifest)
        return manifest
    except Exception as error:
        write_json(output / "failure.json", {"status": "failed", "profile": "clip",
            "mode": "reuse_persisted_vectors", "asset_encode_attempts": 0, "error_type": type(error).__name__})
        raise


def build_index(prepared, profile, encoder, output, *, provenance, before_encode):
    """Caller giao quyền/guard budget; helper không tự nạp encoder hoặc gọi Git.

    before_encode(kind, asset_ids) được gọi trước mỗi batch, kể cả batch lỗi.
    Không fallback/retry. Manifest thành công chỉ được ghi sau persistence audit.
    """
    require(callable(before_encode), "missing_encode_budget_guard")
    check_provenance(provenance)
    prepared = load_prepared(prepared.root, expected_config_sha256=prepared.config_sha256)
    check_encoder(prepared, profile, encoder)
    output = Path(output).resolve()
    require(not output.exists() and not output.is_relative_to(prepared.root)
            and not prepared.root.is_relative_to(output), "unsafe_or_existing_build_output")
    output.mkdir(parents=True, exist_ok=False)
    config = index_config(prepared, profile)
    batch_size = prepared.config["profiles"][profile]["batch_size"]
    by_id = {row["asset_id"]: row for row in prepared.records}
    rows = prepared.ready if profile == "clip" else prepared.corpus
    embedded, attempts, failed_ids = [], 0, []
    started = datetime.now(timezone.utc).isoformat()
    try:
        copy_prepared(prepared, output / "inputs")
        for start in range(0, len(rows), batch_size):
            group = rows[start:start + batch_size]
            ids = [row["metadata"]["asset_id"] if profile == "clip" else row["asset_id"] for row in group]
            failed_ids = ids
            with ExitStack() as stack:
                if profile == "clip":
                    from app.embedding.batch import _read_image
                    images = [stack.enter_context(_read_image(prepared.root / row["image_path"])) for row in group]
                before_encode(profile + "_assets", ids)
                attempts += len(ids)
                with (output / "attempts.jsonl").open("ab") as stream:
                    stream.write(json_bytes({"profile": profile, "asset_ids": ids, "attempt": "started"}))
                if profile == "clip":
                    vectors = encoder.encode_images(images, batch_size=batch_size)
                else:
                    vectors = encoder.encode_passages([row["passage"] for row in group], batch_size=batch_size)
            validate_vectors(config, vectors, len(ids))
            embedded.extend({"asset_id": aid, "metadata": metadata_for(prepared, profile, by_id[aid]), "vector": vector}
                            for aid, vector in zip(ids, vectors, strict=True))
            failed_ids = []
        with closing(QdrantClient(path=str(output / "qdrant"))) as client:
            store = QdrantStore(client, collection_name=prepared.config["profiles"][profile]["collection"], config=config)
            require(store.upsert(embedded) == ASSET_COUNT, "upsert_incomplete")
            in_memory = audit_index(prepared, profile, client)
        expected = {"asset_count": ASSET_COUNT, "point_count": ASSET_COUNT,
                    "point_payload_vector_sha256": digest(json_bytes(submitted_records(prepared, profile, embedded)))}
        with closing(QdrantClient(path=str(output / "qdrant"))) as reopened:
            persisted = audit_index(prepared, profile, reopened)
        require(persisted == expected, "persisted_vectors_or_payload_mismatch")
        idempotency = replay_idempotency(prepared, profile, embedded, output / "idempotency")
        write_json(output / "persistence-audit.json", {"policy": "qdrant-local-submitted-vectors-exact-v1",
                   "in_memory": in_memory, "expected_submitted": expected, "persisted": persisted})
        write_json(output / "idempotency-audit.json", idempotency)
        manifest = make_manifest(prepared, profile, provenance, persisted)
        write_json(output / "build-receipt.json", {"status": "passed", "profile": profile, "started_at_utc": started,
                   "finished_at_utc": datetime.now(timezone.utc).isoformat(), "asset_encode_attempts": attempts,
                   "encoded": len(embedded), "upserted": ASSET_COUNT, "failures": [], "retries": 0,
                   "scope": "index-build-persistence-idempotency; no retrieval smoke or benchmark"})
        write_json(output / "index-manifest.json", manifest)
        return manifest
    except Exception as error:
        write_json(output / "failure.json", {"status": "failed", "profile": profile,
                   "asset_encode_attempts": attempts, "encoded": len(embedded),
                   "failed_batch_asset_ids": failed_ids, "error_type": type(error).__name__, "retries": 0})
        raise


def load_index(root, *, expected_manifest_sha256):
    """Đọc manifest C5 với hash ngoài gói; không nhận manifest candidate200."""
    raw = read_member(root, "index-manifest.json")
    require(digest(raw) == expected_manifest_sha256, "index_manifest_hash_mismatch")
    manifest = json.loads(raw)
    require(manifest.get("schema_version") == "issue218-index-manifest-v1"
            and manifest.get("profile") in PROFILES and manifest.get("snapshot") == SNAPSHOT,
            "index_manifest_profile_mismatch")
    prepared = load_prepared(Path(root) / "inputs", expected_config_sha256=manifest["prepared_config_sha256"])
    profile = manifest["profile"]
    expected_config = index_config(prepared, profile)
    store = QdrantStore(None, collection_name=prepared.config["profiles"][profile]["collection"], config=expected_config)
    require(manifest.get("index_config") == asdict(expected_config)
            and manifest.get("collection") == store.collection_name and manifest.get("vector_name") == store.vector_name
            and manifest.get("asset_count") == ASSET_COUNT and manifest.get("point_count") == ASSET_COUNT
            and manifest.get("asset_ids") == sorted(row["asset_id"] for row in prepared.records)
            and manifest.get("input_sha256") == prepared.config["prepared_sha256"]
            and manifest.get("normalization") == "L2" and manifest.get("distance") == "Cosine"
            and manifest.get("corpus_sha256") == (prepared.config["prepared_sha256"]["corpus.jsonl"] if profile == "e5" else None)
            and manifest.get("recipe_version") == ("e5-metadata-passage-v1-draft" if profile == "e5" else None)
            and manifest.get("audit", {}).get("asset_count") == ASSET_COUNT
            and manifest.get("audit", {}).get("point_count") == ASSET_COUNT,
            "index_manifest_binding_mismatch")
    return manifest, prepared
