"""C4 orchestration fixtures: no model weights, no reference Qdrant opens."""

from contextlib import ExitStack
from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
from types import SimpleNamespace

import portalocker
import pytest

from app.search.experimental_text_search import FusionSearchResult, RankedCandidate, SourceProvenance, SourceRanking
from app.search.rebuild_audit import storage_hashes
from app.search.rrf import RRFConfig, reciprocal_rank_fusion
from app.search.vector_search import SearchUnavailableError
from evaluation import ood_run
from evaluation.ood_threshold import file_hash


def profiles():
    repo = Path(__file__).resolve().parents[3]
    return json.loads((repo / "evaluation/configs/issue209-ood-threshold.draft.json").read_bytes())["profiles"]


def result_for(name):
    p = profiles()[name]["identity"]
    if name == "clip":
        return SourceRanking("clip_text_to_preview", (RankedCandidate("a", 1, 0.4),), {}, SourceProvenance(**p["sources"][0]))
    hits = reciprocal_rank_fusion(["a"], ["a"], config=RRFConfig(20, 200, 200, 200)).hits
    return FusionSearchResult(hits, p["config_version"], {}, p["parameters"], p["candidate_snapshot"],
           p["source_manifest_sha256"], p["candidate_ids_sha256"], p["corpus_sha256"], p["recipe_version"],
           tuple(SourceProvenance(**pin) for pin in p["sources"]), ())


class EncoderFixture:
    def encode_text(self, text):
        return [1.0, 0.0]


class ServiceFixture:
    def __init__(self, name, clip, e5):
        self.name, self.clip, self.e5, self.calls = name, clip, e5, []
        self.failure = None

    def search_text(self, query, filters):
        assert filters == {}
        self.calls.append(query)
        self.clip.encode_text(query)
        if self.name == "rrf":
            self.e5.encode_text(query)
        if self.failure is not None:
            raise self.failure
        return result_for(self.name)


def fixture_services(count):
    encoders = {"clip": ood_run.CountedEncoder(EncoderFixture(), 2 * count),
                "e5": ood_run.CountedEncoder(EncoderFixture(), count)}
    return {name: ServiceFixture(name, **encoders) for name in ("clip", "rrf")}, encoders


def test_one_call_per_profile_query_and_encode_caps():
    services, encoders = fixture_services(2)
    saved, attempts = [], []
    rows, calls = ood_run.collect([{"query_id": str(i), "query": str(i)} for i in range(2)], profiles(),
        services, {"a"}, lambda name, row: saved.append((name, row)), lambda *a: attempts.append(a))
    assert calls == {"clip": 2, "rrf": 2}
    assert encoders["clip"].calls == 4 and encoders["e5"].calls == 2
    assert len(saved) == len(attempts) == 4
    assert all(len(group) == 2 for group in rows.values())
    with pytest.raises(ValueError, match="budget_exhausted"):
        encoders["clip"].encode_text("extra")


def test_dependency_failures_remain_errors_without_retry():
    services, encoders = fixture_services(1)
    services["rrf"].failure = SearchUnavailableError("encoder_unavailable")
    rows, calls = ood_run.collect([{"query_id": "q", "query": "fixture"}], profiles(), services, {"a"}, lambda *a: None)
    assert calls == {"clip": 1, "rrf": 1}
    assert rows["rrf"][0]["status"] == "dependency_error"
    assert rows["rrf"][0]["reason_code"] == "encoder_unavailable"
    assert encoders["clip"].calls == 2


def test_invalid_input_is_separate_from_dependency_error(monkeypatch):
    from pydantic import TypeAdapter, ValidationError

    services, _ = fixture_services(1)
    def invalid(*args):
        TypeAdapter(int).validate_python("invalid-fixture")
    monkeypatch.setattr(services["clip"], "search_text", invalid)
    rows, calls = ood_run.collect([{"query_id": "q", "query": "fixture"}], profiles(), services, {"a"}, lambda *a: None)
    assert rows["clip"][0]["status"] == "invalid_input"
    assert rows["rrf"][0]["status"] == "success"
    assert calls == {"clip": 1, "rrf": 1}


def test_mismatch_aborts_instead_of_becoming_ood_rejection(monkeypatch):
    services, _ = fixture_services(1)
    monkeypatch.setattr(services["clip"], "search_text", lambda *a: replace(result_for("clip"), score_type="rrf"))
    attempts = []
    with pytest.raises(ValueError, match="mismatch"):
        ood_run.collect([{"query_id": "q", "query": "fixture"}], profiles(), services, {"a"},
                        lambda *a: pytest.fail("invalid observation published"), lambda *a: attempts.append(a))
    assert len(attempts) == 1 and not services["rrf"].calls


def reference(root):
    (root / "qdrant/collection/fixture").mkdir(parents=True)
    (root / "qdrant/meta.json").write_text('{}', encoding="utf-8")
    (root / "qdrant/collection/fixture/storage.sqlite").write_bytes(b"synthetic cold SQLite placeholder")
    (root / "qdrant/.lock").write_bytes(b"fixture existing lock")
    (root / "index-manifest.json").write_text('{}', encoding="utf-8")
    return root


def test_reference_lock_refuses_active_writer_and_never_modifies_lock_bytes(tmp_path):
    root = reference(tmp_path / "source")
    path = root / "qdrant/.lock"
    before = path.read_bytes()
    with path.open("r+b") as writer:
        portalocker.lock(writer, portalocker.LockFlags.EXCLUSIVE | portalocker.LockFlags.NON_BLOCKING)
        try:
            with pytest.raises(ValueError, match="in_use"):
                with ood_run.reference_locks([root]):
                    pytest.fail("active reference admitted")
        finally:
            portalocker.unlock(writer)
    with ood_run.reference_locks([root]):
        pass
    assert path.read_bytes() == before


@pytest.fixture
def run_fixture(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    roots = {name: reference(repo / name) for name in ("clip", "e5")}
    before = {name: storage_hashes(root / "qdrant") for name, root in roots.items()}
    protocol_path, queries_path = repo / "protocol.json", repo / "queries.jsonl"
    protocol_path.write_text('{"fixture":"synthetic approved run metadata"}', encoding="utf-8")
    queries_path.write_text('{"fixture":"not a real reviewed query"}', encoding="utf-8")
    data = {"status": "ready_for_explicit_run", "budget": {"fixture": True}, "cache": {}, "packages": {},
            "reference_storage_hashes": before, "queries_sha256": file_hash(queries_path)}
    frozen = SimpleNamespace(clip_index_root=roots["clip"], e5_index_root=roots["e5"])
    queries = [{"query_id": "q1", "query": "fixture one"}, {"query_id": "q2", "query": "fixture two"}]
    monkeypatch.setattr(ood_run, "preflight", lambda *a: (data, {"profiles": profiles()}, queries, {"a"}, frozen))
    monkeypatch.setattr(ood_run, "require_fresh_process", lambda: None)
    monkeypatch.setattr(ood_run, "source_hashes", lambda root: {"fixture": file_hash(protocol_path)})
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "TOKENIZERS_PARALLELISM", "HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE"):
        monkeypatch.setenv(key, os.environ.get(key, ""))
    services, encoders = fixture_services(2)
    destinations = []
    def build(frozen, copies, budget, stack):
        destinations.extend(copies.values())
        assert len(copies) == 3
        assert all("private-copies" in str(path) for path in copies.values())
        return services, encoders
    monkeypatch.setattr(ood_run, "build_services", build)
    return repo, roots, before, protocol_path, queries_path, services, encoders, destinations


def invoke_fixture(fixture):
    repo, _, _, protocol, queries, *_ = fixture
    output = repo / "data/processed/issue209/run-fixture"
    summary = ood_run.run(repo, output, protocol, queries, file_hash(protocol), repo / "unused-cache", "a" * 40)
    return output, summary


def test_guarded_run_copies_only_private_storages_and_keeps_reference_bytes(run_fixture):
    output, summary = invoke_fixture(run_fixture)
    repo, roots, before, *_ = run_fixture
    assert summary["status"] == "complete"
    assert summary["reference_preserved"] is True
    assert summary["locked_inputs_preserved"] is True
    assert summary["service_calls"] == {"clip": 2, "rrf": 2}
    assert summary["query_encode_calls"] == {"clip": 4, "e5": 2}
    assert all(storage_hashes(root / "qdrant") == before[name] for name, root in roots.items())
    assert (output / "protocol.json").read_bytes() == (repo / "protocol.json").read_bytes()
    raw = json.loads((output / "raw-results.json").read_bytes())
    assert all(len(rows) == 2 for rows in raw["profiles"].values())
    assert len((output / "observations.jsonl").read_text(encoding="utf-8").splitlines()) == 8
    with pytest.raises(ValueError, match="output_must_be_new"):
        invoke_fixture(run_fixture)


def test_error_run_keeps_raw_errors_and_actual_counts(run_fixture):
    run_fixture[5]["rrf"].failure = SearchUnavailableError("encoder_unavailable")
    output, summary = invoke_fixture(run_fixture)
    assert summary["status"] == "complete_with_errors"
    assert summary["service_calls"] == {"clip": 2, "rrf": 2}
    raw = json.loads((output / "raw-results.json").read_bytes())
    assert all(row["status"] == "dependency_error" for row in raw["profiles"]["rrf"])


def test_fatal_result_mismatch_keeps_attempt_count_and_never_publishes_final_raw(run_fixture, monkeypatch):
    monkeypatch.setattr(run_fixture[5]["clip"], "search_text", lambda *a: replace(result_for("clip"), score_type="rrf"))
    output, summary = invoke_fixture(run_fixture)
    assert summary["status"] == "blocked"
    assert summary["service_calls"] == {"clip": 1}
    assert summary["reference_preserved"] is True
    assert not (output / "raw-results.json").exists()


def test_hot_sqlite_sidecar_blocks_copy_and_model_construction(run_fixture, monkeypatch):
    root = run_fixture[1]["clip"]
    (root / "qdrant/collection/fixture/storage.sqlite-wal").write_bytes(b"active writer fixture")
    monkeypatch.setattr(ood_run, "build_services", lambda *a: pytest.fail("model path reached with hot reference"))
    output, summary = invoke_fixture(run_fixture)
    assert summary["status"] == "blocked"
    assert not (output / "raw-results.json").exists()
    assert summary["service_calls"] == {}


def test_changed_reference_after_queries_prevents_publishing_final_raw(run_fixture, monkeypatch):
    original = run_fixture[5]["rrf"].search_text
    def mutate(*args):
        result = original(*args)
        (run_fixture[1]["clip"] / "qdrant/meta.json").write_text('{"changed":true}', encoding="utf-8")
        return result
    monkeypatch.setattr(run_fixture[5]["rrf"], "search_text", mutate)
    output, summary = invoke_fixture(run_fixture)
    assert summary["status"] == "blocked"
    assert summary["reference_preserved"] is False
    assert not (output / "raw-results.json").exists()


def test_build_services_uses_existing_factories_and_only_copy_clients(monkeypatch, tmp_path):
    from app.embedding import clip_encoder, e5_encoder
    from app.search import experimental_text_search, frozen_text_search
    from app.search.frozen_retrieval_config import FrozenSourceBinding
    from qdrant_client import QdrantClient
    import qdrant_client
    import torch

    calls = {"construct": [], "clients": [], "solo": [], "fusion": []}
    class Encoder:
        def __init__(self, **kwargs):
            calls["construct"].append(kwargs)
            self.revision = "fixture-revision"
            self.model = SimpleNamespace(config=SimpleNamespace(_commit_hash=self.revision), parameters=lambda: iter([]))
    class Client:
        def __init__(self, **kwargs):
            calls["clients"].append(kwargs)
            self.closed = False
        def close(self):
            self.closed = True
    pin = {k: v for k, v in profiles()["clip"]["identity"]["sources"][0].items()
           if k in FrozenSourceBinding.__dataclass_fields__}
    frozen = SimpleNamespace(candidate_asset_ids=("a",), clip_input_root=tmp_path / "read-only-inputs",
                             source_bindings=(FrozenSourceBinding(**pin),))
    class Solo:
        def __init__(self, *args, **kwargs):
            calls["solo"].append((args, kwargs)); self.asset_ids = ("a",)
        def provenance(self, limit):
            assert limit == 200
            return SimpleNamespace(**pin)
    def fusion(**kwargs):
        calls["fusion"].append(kwargs)
        return "fixture-existing-c3-service"
    monkeypatch.setattr(torch, "set_num_threads", lambda n: None)
    monkeypatch.setattr(torch, "set_num_interop_threads", lambda n: None)
    monkeypatch.setattr(torch, "manual_seed", lambda n: None)
    monkeypatch.setattr(clip_encoder, "CLIPEncoder", Encoder)
    monkeypatch.setattr(e5_encoder, "E5Encoder", Encoder)
    monkeypatch.setattr(qdrant_client, "QdrantClient", Client)
    monkeypatch.setattr(experimental_text_search, "CLIPTextSource", Solo)
    monkeypatch.setattr(frozen_text_search, "create_frozen_text_search_service", fusion)
    copies = {name: tmp_path / "private-copies" / name for name in ("clip_only", "fusion_clip", "fusion_e5")}
    with ExitStack() as stack:
        services, encoders = ood_run.build_services(frozen, copies,
            {"torch_threads": 4, "torch_interop_threads": 4, "seed": 0,
             "max_clip_query_encodes": 80, "max_e5_query_encodes": 40}, stack)
        assert services["rrf"] == "fixture-existing-c3-service"
        assert all(encoder.calls == 0 for encoder in encoders.values())
    assert calls["construct"] == [{"device": "cpu", "local_files_only": True}] * 2
    assert len(calls["clients"]) == 3 and all("private-copies" in row["path"] for row in calls["clients"])
    assert calls["fusion"][0]["clip_index_root"] == copies["fusion_clip"]
    assert calls["fusion"][0]["e5_index_root"] == copies["fusion_e5"]
