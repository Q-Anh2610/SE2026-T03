"""Chạy orchestration C2 qua service thật với encoder fixture, không nạp weights."""

from dataclasses import asdict
import json
from types import SimpleNamespace

from PIL import Image
from qdrant_client import QdrantClient
import torch

from app.embedding import clip_encoder, siglip2_encoder
from app.search import image_index_manifest
from app.search.qdrant_store import IndexConfig, QdrantStore
from app.search.smoke import audit_index
from evaluation.model_comparison import cache_snapshot, tree_hashes, write_json
from scripts import run_issue196_model_comparison as runner


def test_worker_uses_both_services_and_preserves_reference_storage(tmp_path_factory, monkeypatch):
    tmp_path = tmp_path_factory.mktemp("c2w")
    config = IndexConfig(model_id="fixture-model", model_revision="a" * 40, dimension=3,
                         preprocessing_version="fixture", dataset_snapshot="fixture", index_version="fixture")
    metadata = {f"asset-{i:03}": {"asset_id": f"asset-{i:03}"} for i in range(200)}
    reference = tmp_path / "reference/qdrant"
    client = QdrantClient(path=str(reference))
    store = QdrantStore(client, collection_name="fixture", config=config)
    store.upsert([dict(asset_id=aid, metadata=row, vector=[1.0, 0.0, 0.0])
                  for aid, row in metadata.items()])
    fingerprint = audit_index(store, metadata)["point_payload_vector_sha256"]
    client.close()
    original = tree_hashes(reference)
    output = tmp_path / "out"
    output.mkdir()
    image = tmp_path / "query.jpg"
    with Image.new("RGB", (4, 4)) as pixels:
        pixels.save(image, format="JPEG")
    queries = {"text": [dict(query_id="text-v", split="validation", query_text="chair")],
               "image": [dict(query_id="image-v", split="validation", query_image_path="query.jpg")]}
    write_json(output / "preflight.json", dict(metadata=metadata, queries=queries,
        qrels={kind: {rows[0]["query_id"]: ["asset-000"]} for kind, rows in queries.items()}))
    calls = {"text": 0, "image": 0, "construct": 0}

    class FixtureEncoder:
        def __init__(self, **kwargs):
            assert kwargs["local_files_only"] is True
            calls["construct"] += 1
            self.model_id, self.revision = config.model_id, config.model_revision
            self.dimension, self.preprocessing_version = 3, config.preprocessing_version
            self.model = SimpleNamespace(config=SimpleNamespace(_commit_hash=self.revision),
                                         parameters=lambda: iter([torch.zeros(1)]))

        def encode_text(self, query):
            calls["text"] += 1
            return [1.0, 0.0, 0.0]

        def encode_images(self, images, *, batch_size):
            calls["image"] += 1
            return [[1.0, 0.0, 0.0]]

    monkeypatch.setattr(clip_encoder, "CLIPEncoder", FixtureEncoder)
    monkeypatch.setattr(siglip2_encoder, "SigLIP2Encoder", FixtureEncoder)
    monkeypatch.setattr(torch, "set_num_threads", lambda _: None)
    monkeypatch.setattr(torch, "set_num_interop_threads", lambda _: None)
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE", "TOKENIZERS_PARALLELISM"):
        monkeypatch.setenv(key, "fixture")
    manifest = SimpleNamespace(verify_input_hashes=lambda _: None, check_encoder=lambda _: None,
        make_store=lambda copied_client: QdrantStore(copied_client, collection_name="fixture", config=config))
    monkeypatch.setattr(image_index_manifest, "load_image_index_manifest", lambda _: manifest)
    spec = dict(index_root="reference", index_config=asdict(config),
                cache_files=["config.json"], reference_fingerprint=fingerprint)
    cache = tmp_path / "cache"
    snapshot = cache_snapshot(cache, spec)
    snapshot.mkdir(parents=True)
    (snapshot / "config.json").write_text("fixture")
    protocol = dict(models={"clip": spec}, packages={}, input_root="inputs", torch_threads=1,
        torch_interop_threads=1, seed=0, warmup_calls_per_kind=5, repetitions_per_query=3)
    args = SimpleNamespace(repo=tmp_path, output=output, model="clip", split="validation",
                           clip_cache=cache, siglip_cache=cache)
    assert runner.worker(args, protocol) == 0
    result = json.loads((output / "clip-worker.json").read_bytes())
    assert result["status"] == "complete"
    assert calls == {"text": 9, "image": 9, "construct": 1}
    assert result["peak_process_bytes"] > 0
    for kind in ("text", "image"):
        assert result["measurements"][kind]["summary"]["attempts"] == 3
        assert result["quality"][kind]["metrics"]["recall@10"]["macro_average"] == 1.0
        assert result["quality"][kind]["metrics"]["ndcg@10"]["macro_average"] == 1.0
    assert result["storage_source_unchanged"] is True
    assert tree_hashes(reference) == original
