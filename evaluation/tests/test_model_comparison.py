"""C2 gates/metrics/provenance bằng fixtures nhỏ; không import torch hoặc tải model."""

from pathlib import Path
from types import SimpleNamespace
import csv
import json
import math
import sys

import pytest

from evaluation import model_comparison as module
from scripts import run_issue196_model_comparison as runner


def csv_file(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def json_file(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def query(qid, split, kind="text"):
    return dict(query_id=qid, query_type="text" if kind == "text" else "similarity",
                split=split, query_group_id=qid, language="en" if kind == "text" else "",
                query_text="chair" if kind == "text" else "", source_asset_id="",
                query_image_path="images/query.jpg" if kind == "image" else "")


@pytest.fixture
def inputs(tmp_path_factory):
    # Short basename keeps the Hugging Face snapshot fixture below Windows MAX_PATH.
    repo = tmp_path_factory.mktemp("c2")
    candidate_rows = [{"asset_id": "a"}, {"asset_id": "b"}]
    json_file(repo / "candidates.json", candidate_rows)
    (repo / "inputs").mkdir()
    (repo / "inputs/source.json").write_bytes((repo / "candidates.json").read_bytes())
    ready = []
    for aid in ("a", "b"):
        (repo / f"inputs/{aid}.jpg").write_bytes(aid.encode())
        ready.append(dict(metadata={"asset_id": aid}, image_path=f"{aid}.jpg",
                          preview_sha256=module.digest(repo / f"inputs/{aid}.jpg")))
    json_file(repo / "inputs/ready.json", ready)
    (repo / "images").mkdir()
    (repo / "images/query.jpg").write_bytes(b"query fixture, not a decoded image")
    csv_file(repo / "image_sources.csv", [dict(local_image_path="images/query.jpg",
                                             sha256=module.digest(repo / "images/query.jpg"))])
    files = {"candidate_metadata": "candidates.json", "image_sources": "image_sources.csv"}
    for kind, qkey, rkey in (("text", "queries", "qrels"), ("image", "image_queries", "image_qrels")):
        qs = [query(kind + "-v", "validation", kind), query(kind + "-t", "test", kind)]
        csv_file(repo / f"{kind}.csv", qs)
        csv_file(repo / f"{kind}-qrels.csv", [dict(query_id=q["query_id"], asset_id=aid, relevance="1")
                                             for q in qs for aid in ("a", "b")])
        files.update({qkey: f"{kind}.csv", rkey: f"{kind}-qrels.csv"})
    models, caches = {}, {}
    for model in ("clip", "siglip2"):
        manifest = dict(index_config={"model_id": model, "model_revision": "a" * 40},
                        source_manifest_sha256=module.digest(repo / "candidates.json"),
                        ready_manifest_sha256=module.digest(repo / "inputs/ready.json"), asset_count=2)
        json_file(repo / f"{model}/index-manifest.json", manifest)
        (repo / f"{model}/qdrant").mkdir()
        (repo / f"{model}/qdrant/storage.json").write_text("fixture")
        files[model + "_index_manifest"] = f"{model}/index-manifest.json"
        models[model] = dict(index_config=manifest["index_config"], index_root=model,
                             manifest=model + "_index_manifest", cache_files=["config.json", "tokenizer.json"])
        caches[model] = repo / "cache" / model
        snapshot = module.cache_snapshot(caches[model], models[model])
        snapshot.mkdir(parents=True)
        for filename in models[model]["cache_files"]:
            (snapshot / filename).write_text("fixture")
    (repo / "frozen.json").write_text("untouched fixture")
    protocol = dict(files={key: dict(path=path, sha256=module.digest(repo / path)) for key, path in files.items()},
        frozen_config=dict(path="frozen.json", sha256=module.digest(repo / "frozen.json")),
        input_root="inputs", ready_sha256=module.digest(repo / "inputs/ready.json"), candidate_count=2,
        models=models, splits={"validation": {"text": 1, "image": 1}, "test": {"text": 1, "image": 1}},
        packages={})
    return repo, protocol, caches


def test_preflight_verifies_inputs_without_importing_models(inputs):
    repo, protocol, caches = inputs
    before = "torch" in sys.modules
    result = module.preflight(repo, protocol, caches)
    assert result["status"] == "ready"
    assert result["models_loaded"] is False
    assert result["candidate_count"] == 2
    assert ("torch" in sys.modules) == before


def test_missing_tokenizer_is_explicit_blocker(inputs):
    repo, protocol, caches = inputs
    (module.cache_snapshot(caches["siglip2"], protocol["models"]["siglip2"]) / "tokenizer.json").unlink()
    result = module.preflight(repo, protocol, caches)
    assert result["status"] == "blocked"
    assert result["missing_cache_files"]["siglip2"] == ["tokenizer.json"]


def test_missing_query_images_are_reported_without_loading_model(inputs):
    repo, protocol, caches = inputs
    (repo / "images/query.jpg").unlink()
    result = module.preflight(repo, protocol, caches)
    assert result["status"] == "blocked"
    assert result["missing_query_images"] == ["images/query.jpg", "images/query.jpg"]
    assert result["models_loaded"] is False


def test_package_mismatch_blocks_before_model_load(inputs):
    repo, protocol, caches = inputs
    protocol["packages"] = {"package-that-does-not-exist-c2": "1"}
    result = module.preflight(repo, protocol, caches)
    assert result["status"] == "blocked"
    assert result["package_mismatches"]["package-that-does-not-exist-c2"]["actual"] is None


@pytest.mark.parametrize("name", ["candidates.json", "text.csv", "frozen.json", "image_sources.csv"])
def test_changed_locked_bytes_are_rejected(inputs, name):
    repo, protocol, caches = inputs
    with (repo / name).open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(ValueError, match="pinned_file_hash_mismatch"):
        module.preflight(repo, protocol, caches)


def test_changed_preview_and_query_image_are_rejected(inputs):
    repo, protocol, caches = inputs
    (repo / "inputs/a.jpg").write_bytes(b"different")
    with pytest.raises(ValueError, match="candidate_preview_mismatch"):
        module.preflight(repo, protocol, caches)
    (repo / "inputs/a.jpg").write_bytes(b"a")
    (repo / "images/query.jpg").write_bytes(b"different")
    with pytest.raises(ValueError, match="query_image_checksum_mismatch"):
        module.preflight(repo, protocol, caches)


def test_group_cannot_cross_validation_and_test():
    qs = [query("v", "validation"), query("t", "test")]
    qs[1]["query_group_id"] = qs[0]["query_group_id"]
    with pytest.raises(ValueError, match="split_leakage"):
        module.validate_queries(qs, "text", {"splits": {"validation": {"text": 1}, "test": {"text": 1}}})


@pytest.mark.parametrize("qrels", [
    [dict(query_id="q", asset_id="a", relevance="1")] * 2,
    [dict(query_id="q", asset_id="b", relevance="1")],
    [dict(query_id="q", asset_id="a", relevance="3")], [],
])
def test_invalid_qrels_cannot_silently_change_denominator(qrels):
    with pytest.raises(ValueError):
        module.positive_qrels(qrels, {"q"}, {"a"})


def sample(qid, relevant, retrieved, **kwargs):
    return dict(query_id=qid, relevant_asset_ids=relevant, retrieved_asset_ids=retrieved,
                phase="warm", repetition=0, status="ok", **kwargs)


def test_metrics_reuse_known_binary_no_positive_policy():
    records = [sample("positive", ["a", "b"], ["a"]), sample("negative", [], ["c"])]
    result = module.quality_report(records, [{"query_id": "positive"}, {"query_id": "negative"}])
    assert result["status"] == "complete"
    metrics = result["metrics"]
    assert metrics["recall@10"]["macro_average"] == 0.5
    assert metrics["recall@10"]["defined_query_count"] == 1
    assert metrics["ndcg@10"]["macro_average"] == pytest.approx(1 / (1 + 1 / math.log2(3)) / 2)
    assert not any(key.startswith("hit") for key in metrics)


@pytest.mark.parametrize("alteration", ["failure", "missing", "warmup_failure"])
def test_partial_results_are_not_reported_as_full_quality(alteration):
    records = [sample("a", ["a"], ["a"])]
    if alteration == "failure":
        records[0]["status"] = "error"
    elif alteration == "missing":
        records = []
    else:
        records.append(dict(query_id="a", phase="warmup", status="error", repetition=0))
    assert module.quality_report(records, [{"query_id": "a"}])["metrics"] is None


def test_missing_repetitions_cannot_claim_complete_run():
    records = [sample("a", ["a"], ["a"])]
    assert module.quality_report(records, [{"query_id": "a"}], repetitions=3)["metrics"] is None


def validation_report(score_clip=0.5, score_siglip=0.6):
    models = {}
    for name, score in (("clip", score_clip), ("siglip2", score_siglip)):
        models[name] = dict(quality={kind: dict(status="complete", metrics={
            metric: dict(macro_average=score) for metric in ("ndcg@10", "recall@10")})
            for kind in ("text", "image")})
    return dict(schema_version="issue196-comparison-report-v1", split="validation", status="complete",
                protocol_sha256=module.PROTOCOL_SHA256, protected_files_unchanged=True,
                source_hashes={"source.py": "hash"}, models=models)


def test_selection_uses_validation_and_predeclared_tie_break():
    assert module.select_model(validation_report())["selected_model"] == "siglip2"
    assert module.select_model(validation_report(0.5, 0.5))["selected_model"] == "clip"


@pytest.mark.parametrize("field,value", [("split", "test"), ("status", "partial"),
                                         ("protected_files_unchanged", False), ("protocol_sha256", "wrong")])
def test_selection_rejects_test_partial_or_changed_provenance(field, value):
    report = validation_report()
    report[field] = value
    with pytest.raises(ValueError):
        module.select_model(report)


def test_gate_refuses_test_without_decision_before_model_work(tmp_path):
    args = SimpleNamespace(acknowledge_model_run=True, protocol_sha=module.PROTOCOL_SHA256,
                           source_sha="a" * 40, split="test", validation_decision=None)
    with pytest.raises(ValueError, match="validation_decision_required"):
        module.require_run_gate(args, tmp_path, {})
    args.split = "validation"
    args.acknowledge_model_run = False
    with pytest.raises(ValueError, match="acknowledgement_required"):
        module.require_run_gate(args, tmp_path, {})


def test_changed_validation_source_cannot_reuse_decision(tmp_path, monkeypatch):
    report = validation_report()
    json_file(tmp_path / "report.json", report)
    monkeypatch.setattr(module, "validation_bundle", lambda *args: report)
    decision = module.select_model(report)
    decision.update(validation_report="report.json", validation_report_sha256=module.digest(tmp_path / "report.json"))
    json_file(tmp_path / "decision.json", decision)
    with pytest.raises(ValueError, match="source_changed"):
        module.validate_test_decision(tmp_path, tmp_path / "decision.json", {"source.py": "different"})


def test_tampered_decision_is_rejected(tmp_path, monkeypatch):
    report = validation_report()
    json_file(tmp_path / "report.json", report)
    monkeypatch.setattr(module, "validation_bundle", lambda *args: report)
    decision = module.select_model(report)
    decision.update(validation_report="report.json", validation_report_sha256=module.digest(tmp_path / "report.json"),
                    selected_model="clip")
    json_file(tmp_path / "decision.json", decision)
    with pytest.raises(ValueError, match="decision_mismatch"):
        module.validate_test_decision(tmp_path, tmp_path / "decision.json", report["source_hashes"])


@pytest.mark.parametrize("alteration", ["none", "worker_bytes", "raw_metrics", "summary_metrics", "raw_qrels"])
def test_validation_bundle_recomputes_raw_metrics_and_checks_worker_hashes(inputs, monkeypatch, alteration):
    repo, protocol, caches = inputs
    protocol.update(repetitions_per_query=1, warmup_calls_per_kind=0)
    monkeypatch.setattr(module, "load_protocol", lambda _: protocol)
    report = validation_report()
    for model in ("clip", "siglip2"):
        quality, measurements = {}, {}
        for kind in ("text", "image"):
            qid = kind + "-v"
            records = [sample(qid, ["a", "b"], ["a"]),
                       dict(query_id=qid, phase="first_call", repetition=0, status="ok")]
            quality[kind] = module.quality_report(records, [{"query_id": qid}], first_calls=1)
            measurements[kind] = dict(samples=records)
        worker = dict(model=model, split="validation", protocol_sha256=module.PROTOCOL_SHA256,
                      status="complete", quality=quality, measurements=measurements)
        path = repo / f"{model}-worker.json"
        json_file(path, worker)
        report["models"][model] = dict(quality=quality, exit_code=0, worker_file=path.name,
                                      worker_sha256=module.digest(path))
    if alteration == "worker_bytes":
        with (repo / "clip-worker.json").open("ab") as stream:
            stream.write(b" ")
    elif alteration in {"raw_metrics", "raw_qrels"}:
        path = repo / "clip-worker.json"
        worker = json.loads(path.read_bytes())
        if alteration == "raw_metrics":
            worker["measurements"]["text"]["samples"][0]["retrieved_asset_ids"] = []
        else:
            worker["measurements"]["text"]["samples"][0]["relevant_asset_ids"] = ["a"]
        json_file(path, worker)
        report["models"]["clip"]["worker_sha256"] = module.digest(path)
    elif alteration == "summary_metrics":
        report["models"]["clip"]["quality"]["text"]["metrics"]["recall@10"]["macro_average"] = 0.0
    json_file(repo / "report.json", report)
    if alteration == "none":
        assert module.validation_bundle(repo, repo / "report.json")["status"] == "complete"
    else:
        with pytest.raises(ValueError):
            module.validation_bundle(repo, repo / "report.json")


def test_output_never_overwrites_or_targets_reference_index(tmp_path):
    with pytest.raises(ValueError):
        runner.output_path(tmp_path, Path("data/processed/issue89/existing"))
    path = runner.output_path(tmp_path, Path("data/processed/issue196/run1"))
    path.mkdir(parents=True)
    with pytest.raises(ValueError):
        runner.output_path(tmp_path, path)
    module.write_json(path / "already.json", {})
    with pytest.raises(FileExistsError):
        module.write_json(path / "already.json", {})


def test_cli_preflight_does_not_launch_worker(inputs, monkeypatch, capsys):
    repo, protocol, caches = inputs
    monkeypatch.setattr(runner, "load_protocol", lambda _: protocol)
    monkeypatch.setattr(runner.subprocess, "run", lambda *args, **kwargs: pytest.fail("worker launched"))
    status = runner.main(["preflight", "--repo", str(repo), "--clip-cache", str(caches["clip"]),
                          "--siglip-cache", str(caches["siglip2"])])
    assert status == 0
    assert json.loads(capsys.readouterr().out)["models_loaded"] is False


@pytest.mark.parametrize("outcome", ["complete", "worker_error", "protected_file_changed", "timeout"])
def test_parent_preserves_report_and_returns_actual_status(inputs, monkeypatch, outcome):
    repo, protocol, caches = inputs
    protocol["worker_timeout_seconds"] = 1
    data = module.preflight(repo, protocol, caches)
    args = SimpleNamespace(acknowledge_model_run=True, protocol_sha=module.PROTOCOL_SHA256,
        source_sha="a" * 40, split="validation", validation_decision=None,
        output=Path("data/processed/issue196/run1"), clip_cache=caches["clip"], siglip_cache=caches["siglip2"])
    monkeypatch.setattr(runner, "source_hashes", lambda _: {"fixture-source": "unchanged"})

    def launch(command, **kwargs):
        assert command[1] == "-B" and command[3] == "_worker"
        assert kwargs["env"]["HF_HUB_OFFLINE"] == "1"
        model = command[command.index("--model") + 1]
        output = Path(command[command.index("--output") + 1])
        if outcome == "timeout":
            raise runner.subprocess.TimeoutExpired(command, 1)
        if outcome == "protected_file_changed":
            (repo / "images/query.jpg").write_bytes(b"changed by fixture")
        module.write_json(output / f"{model}-worker.json", dict(status="blocked" if outcome == "worker_error"
                                                               else "complete", measurements={}))
        return SimpleNamespace(returncode=1 if outcome == "worker_error" else 0)

    monkeypatch.setattr(runner.subprocess, "run", launch)
    exit_code = runner.run(args, repo, protocol, data)
    report = json.loads((repo / args.output / "report.json").read_bytes())
    assert exit_code == (0 if outcome == "complete" else 1)
    assert report["status"] == ("complete" if outcome == "complete" else "partial")
    assert report["protected_files_unchanged"] is (outcome != "protected_file_changed")
    assert (repo / args.output / "preflight.json").is_file()
    assert (repo / args.output / "storage-source-hashes-before.json").is_file()
