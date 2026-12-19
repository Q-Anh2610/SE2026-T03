"""C5 fixtures: vectors giả, Qdrant local mới; không nạp weights/reference."""

from contextlib import closing
from dataclasses import asdict
import json
from math import sqrt
from struct import pack, unpack
from types import SimpleNamespace
from uuid import NAMESPACE_URL, uuid5

import pytest
from qdrant_client import QdrantClient

from app.embedding.batch import _read_image  # Import code only; no model construction.
from app.search import snapshot_index as index
from app.search.qdrant_store import QdrantStore
from backend.tests.unit.test_issue218_inputs import package, prep


PROVENANCE = {"source_sha": "a" * 40, "source_sha_provenance": "operator_supplied",
              "module_sha256": {"fixture.py": "b" * 64}, "package_versions": {"fixture": "1"}}


@pytest.fixture
def inputs(package, tmp_path, monkeypatch):
    root, _, _, _ = package
    output = tmp_path / "prepared"
    receipt = prep.prepare(root, output, "a" * 40)
    monkeypatch.setattr(index, "ASSET_COUNT", 2)
    monkeypatch.setattr(index, "SOURCE_SHA256", prep.INPUT_PINS["assets.json"])
    monkeypatch.setattr(index, "CANDIDATES_SHA256", prep.INPUT_PINS["candidate-ids.txt"])
    return index.load_prepared(output, expected_config_sha256=receipt["config_sha256"])


class FixtureEncoder:
    def __init__(self, profile, *, error=False, bad_vector=None):
        self.model_id, self.revision, self.dimension, self.preprocessing_version, _ = index.PROFILES[profile]
        self.tokenizer_revision = self.revision
        self.max_text_tokens = 512
        self.tokenizer = SimpleNamespace(is_fast=True, padding_side="right", truncation_side="right")
        self.calls = []
        self.error, self.bad_vector = error, bad_vector

    def _encode(self, values, batch_size):
        self.calls.append((len(values), batch_size))
        if self.error:
            raise RuntimeError("fixture encoding failure")
        vector = self.bad_vector if self.bad_vector is not None else [1.0] + [0.0] * (self.dimension - 1)
        return [list(vector) for _ in values]

    def encode_images(self, values, *, batch_size):
        return self._encode(values, batch_size)

    def encode_passages(self, values, *, batch_size):
        assert all(not value.startswith("passage: ") for value in values)
        return self._encode(values, batch_size)


def build(inputs, tmp_path, profile="e5", encoder=None, guard=None):
    output = tmp_path / "build"
    encoder = encoder or FixtureEncoder(profile)
    events = []
    manifest = index.build_index(inputs, profile, encoder, output, provenance=PROVENANCE,
                                 before_encode=guard or (lambda kind, ids: events.append((kind, ids))))
    return output, encoder, events, manifest


@pytest.mark.parametrize("profile", ["clip", "e5"])
def test_build_persistence_mapping_and_replay_without_extra_encodes(inputs, tmp_path, profile):
    before = {p.relative_to(inputs.root): p.read_bytes() for p in inputs.root.rglob("*") if p.is_file()}
    output, encoder, events, manifest = build(inputs, tmp_path, profile)
    assert encoder.calls == [(2, index.PROFILES[profile][-1])]
    assert events == [(profile + "_assets", [row["asset_id"] for row in inputs.records])]
    assert manifest["asset_ids"] == sorted(row["asset_id"] for row in inputs.records)
    assert manifest["index_config"] == asdict(index.index_config(inputs, profile))
    assert {p.relative_to(inputs.root): p.read_bytes() for p in inputs.root.rglob("*") if p.is_file()} == before
    raw = (output / "index-manifest.json").read_bytes()
    loaded, package = index.load_index(output, expected_manifest_sha256=index.digest(raw))
    assert loaded == manifest
    with closing(QdrantClient(path=str(output / "qdrant"))) as client:
        assert index.audit_index(package, profile, client) == manifest["audit"]
    receipt = json.loads((output / "build-receipt.json").read_bytes())
    assert receipt["asset_encode_attempts"] == receipt["encoded"] == receipt["upserted"] == 2
    assert receipt["failures"] == [] and receipt["retries"] == 0
    persistence = json.loads((output / "persistence-audit.json").read_bytes())
    assert persistence["persisted"] == persistence["expected_submitted"]
    replay = json.loads((output / "idempotency-audit.json").read_bytes())
    assert replay["status"] == "passed" and replay["encoder_calls"] == 0 and replay["upserts"] == 2
    assert not (output / "failure.json").exists()


def test_prepared_and_index_hashes_are_external_pins(inputs, tmp_path):
    with pytest.raises(ValueError, match="prepared_config_hash_mismatch"):
        index.load_prepared(inputs.root, expected_config_sha256="0" * 64)
    output, _, _, _ = build(inputs, tmp_path)
    with pytest.raises(ValueError, match="index_manifest_hash_mismatch"):
        index.load_index(output, expected_manifest_sha256="0" * 64)


@pytest.mark.parametrize("name", ["source.json", "corpus.jsonl", "ready.json", "point-id-map.json"])
def test_changed_input_fails_before_encoder(inputs, tmp_path, name):
    with (inputs.root / name).open("ab") as stream:
        stream.write(b" ")
    encoder = FixtureEncoder("e5")
    with pytest.raises(ValueError, match="prepared_member_hash_mismatch"):
        build(inputs, tmp_path, encoder=encoder)
    assert encoder.calls == [] and not (tmp_path / "build").exists()


@pytest.mark.parametrize("profile", ["clip", "e5"])
def test_encoder_failure_is_counted_without_fallback_or_manifest(inputs, tmp_path, profile):
    encoder = FixtureEncoder(profile, error=True)
    with pytest.raises(RuntimeError, match="fixture encoding failure"):
        build(inputs, tmp_path, profile, encoder)
    output = tmp_path / "build"
    failure = json.loads((output / "failure.json").read_bytes())
    assert failure["asset_encode_attempts"] == 2 and failure["encoded"] == 0
    assert failure["failed_batch_asset_ids"] == [row["asset_id"] for row in inputs.records]
    assert failure["retries"] == 0 and len(encoder.calls) == 1
    assert not (output / "index-manifest.json").exists()


@pytest.mark.parametrize("vector", [[1.0], [float("nan")] * 384, [0.0] * 384, [True] + [0.0] * 383])
def test_invalid_vector_fails_without_upsert_or_success_manifest(inputs, tmp_path, vector):
    encoder = FixtureEncoder("e5", bad_vector=vector)
    with pytest.raises(ValueError, match="encoder_invalid_vector"):
        build(inputs, tmp_path, encoder=encoder)
    assert len(encoder.calls) == 1
    assert not (tmp_path / "build/qdrant").exists()
    assert not (tmp_path / "build/index-manifest.json").exists()


def test_guard_blocks_before_model_attempt(inputs, tmp_path):
    encoder = FixtureEncoder("e5")

    def deny(kind, ids):
        raise ValueError("budget exhausted")

    with pytest.raises(ValueError, match="budget exhausted"):
        build(inputs, tmp_path, encoder=encoder, guard=deny)
    assert encoder.calls == []
    failure = json.loads((tmp_path / "build/failure.json").read_bytes())
    assert failure["asset_encode_attempts"] == 0


def test_wrong_encoder_pin_rejected_without_output(inputs, tmp_path):
    encoder = FixtureEncoder("e5")
    encoder.revision = "0" * 40
    with pytest.raises(ValueError, match="incompatible_encoder"):
        build(inputs, tmp_path, encoder=encoder)
    assert encoder.calls == [] and not (tmp_path / "build").exists()


def test_existing_output_never_overwritten(inputs, tmp_path):
    output = tmp_path / "build"
    output.mkdir()
    (output / "sentinel").write_text("preserved")
    with pytest.raises(ValueError, match="unsafe_or_existing_build_output"):
        build(inputs, tmp_path)
    assert list(output.iterdir()) == [output / "sentinel"]


@pytest.mark.parametrize("mutation", ["delete", "metadata", "version", "vector"])
def test_audit_detects_missing_point_payload_and_vector_drift(inputs, tmp_path, mutation):
    output, _, _, manifest = build(inputs, tmp_path)
    aid = inputs.records[0]["asset_id"]
    pid = str(uuid5(NAMESPACE_URL, f"ai04/asset/{aid}"))
    with closing(QdrantClient(path=str(output / "qdrant"))) as client:
        collection = manifest["collection"]
        if mutation == "delete":
            client.delete(collection, points_selector=[pid], wait=True)
        elif mutation == "metadata":
            client.set_payload(collection, {"license": "incorrect"}, points=[pid], wait=True)
        elif mutation == "version":
            client.set_payload(collection, {"index_version": "incorrect"}, points=[pid], wait=True)
        else:
            from qdrant_client import models
            client.update_vectors(collection, points=[models.PointVectors(id=pid,
                                  vector={manifest["vector_name"]: [0.0] * 384})], wait=True)
        with pytest.raises(ValueError):
            index.audit_index(inputs, "e5", client)


def test_audit_scrolls_multiple_pages(inputs, tmp_path):
    output, _, _, manifest = build(inputs, tmp_path)
    with closing(QdrantClient(path=str(output / "qdrant"))) as client:
        class PagedClient:
            def __getattr__(self, name):
                return getattr(client, name)

            def scroll(self, collection, **kwargs):
                return client.scroll(collection, **{**kwargs, "limit": 1})

        assert index.audit_index(inputs, "e5", PagedClient()) == manifest["audit"]


@pytest.mark.parametrize("profile", ["clip", "e5"])
def test_nontrivial_float32_vectors_replay_exactly_after_reopen(inputs, tmp_path, profile):
    """Regression: one-hot vectors masked local cosine add/update rounding."""
    dimension = index.PROFILES[profile][2]
    value = unpack("f", pack("f", 1 / sqrt(3)))[0]
    encoder = FixtureEncoder(profile, bad_vector=[value] * 3 + [0.0] * (dimension - 3))
    output, encoder, _, _ = build(inputs, tmp_path, profile, encoder)
    replay = json.loads((output / "idempotency-audit.json").read_bytes())
    assert replay["policy"] == "replay-closed-reopen-exact-submitted-v2"
    first, second = replay["observations"]
    assert first["persisted"] == second["persisted"] == replay["expected_submitted"]
    assert first["in_memory"] != second["in_memory"]
    assert len(encoder.calls) == 1 and replay["encoder_calls"] == 0
