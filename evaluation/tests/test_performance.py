"""Guards cho protocol timing; fixtures không phải bằng chứng model/latency thật."""

from dataclasses import make_dataclass
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from evaluation.performance import measure_call, nearest_rank, summarize
from scripts import run_issue150_performance as runner


def test_nearest_rank_known_distribution_and_small_cold_sample():
    assert nearest_rank(list(range(1, 21)), .5) == 10
    assert nearest_rank(list(range(1, 21)), .95) == 19
    assert nearest_rank([30, 10, 20], .95) == 30
    assert nearest_rank([], .95) is None


@pytest.mark.parametrize("values,quantile", [([float("nan")], .5), ([-1], .5), ([1], 0), ([1], 1.1)])
def test_invalid_samples_are_not_silently_summarized(values, quantile):
    with pytest.raises(ValueError):
        nearest_rank(values, quantile)


def test_warm_summary_excludes_warmups_and_failed_latency_but_counts_failed_wall_time():
    rows = [dict(phase="warmup", status="ok", latency_ms=999),
            dict(phase="cold", status="ok", latency_ms=888),
            dict(phase="warm", status="ok", latency_ms=10),
            dict(phase="warm", status="ok", latency_ms=20),
            dict(phase="warm", status="error", latency_ms=1000)]
    result = summarize(rows, phase="warm", wall_seconds=4)
    assert (result["attempts"], result["successes"], result["errors"]) == (3, 2, 1)
    assert result["latency_ms"]["p95"] == 20
    assert result["successful_requests_per_second"] == .5
    assert result["attempted_requests_per_second"] == .75


def test_timer_stops_before_validation_and_has_no_retry(monkeypatch):
    import evaluation.performance as performance
    ticks = iter([0, 10_000_000])
    monkeypatch.setattr(performance.time, "perf_counter_ns", lambda: next(ticks))
    called = []

    def call():
        called.append(1)
        return object()

    def invalid(_):
        raise ValueError("sensitive detail must not enter report")

    row = measure_call(call, invalid, query_id="test", phase="cold", repetition=1)
    assert len(called) == 1
    assert row["status"] == "error" and row["latency_ms"] == 10
    assert row["error_type"] == "ValueError"
    assert "sensitive" not in json.dumps(row)


def test_changed_protocol_is_rejected_before_models(monkeypatch, tmp_path):
    monkeypatch.setattr(runner, "ROOT", tmp_path)
    target = tmp_path / runner.PROTOCOL
    target.parent.mkdir(parents=True)
    target.write_text('{"warm_repetitions_per_query": 1}')
    with pytest.raises(ValueError, match="performance_protocol_hash_mismatch"):
        runner.load_protocol()


def test_cli_refuses_output_overwrite_before_queries(monkeypatch, tmp_path):
    monkeypatch.setattr(runner, "ROOT", tmp_path)
    monkeypatch.setattr(runner, "run", lambda *a: pytest.fail("Queries must not run"))
    monkeypatch.setattr(runner.sys, "argv", ["runner", "--output", str(tmp_path), "--acknowledge-frozen-benchmark"])
    with pytest.raises(SystemExit) as error:
        runner.main()
    assert error.value.code == 2


def test_version_validation_rejects_unfrozen_source_and_duplicate_results():
    document = json.loads((Path(__file__).parents[2] / "evaluation/configs/issue114-w6-retrieval.frozen.json").read_bytes())
    source_type = make_dataclass("Source", [("source", str), ("model_id", str),
                                          ("model_revision", str), ("index_version", str),
                                          ("config_version", str), ("dataset_snapshot", str)])
    sources = [source_type(name, **{key: document["sources"][name][key] for key in
                                   ("model_id", "model_revision", "index_version", "config_version", "dataset_snapshot")})
               for name in document["text"]["sources"]]
    ids = {f"asset-{index}" for index in range(200)}
    response = SimpleNamespace(hits=[SimpleNamespace(asset_id=aid) for aid in sorted(ids)],
                               sources=sources, parameters=document["text"]["rrf"],
                               config_version="fixture", corpus_sha256="fixture")
    runner.validate_response(response, kind="text", document=document, candidate_ids=ids)
    sources[1].model_revision = "different"
    with pytest.raises(ValueError, match="source_version_mismatch"):
        runner.validate_response(response, kind="text", document=document, candidate_ids=ids)
    response.hits[1] = response.hits[0]
    with pytest.raises(ValueError, match="candidate_universe_or_dedup"):
        runner.validate_response(response, kind="text", document=document, candidate_ids=ids)


def test_image_response_uses_real_product_execution_versions_schema():
    from backend.app.schemas.text_search import SearchExecutionVersions
    document = json.loads((Path(__file__).parents[2] / "evaluation/configs/issue114-w6-retrieval.frozen.json").read_bytes())
    pin = document["sources"]["clip_text_to_preview"]
    ids = {f"asset-{index}" for index in range(200)}
    versions = SearchExecutionVersions(model_version=f"{pin['model_id']}@{pin['model_revision']}",
                                       index_version=pin["index_version"],
                                       config_version=document["image"]["config_version"],
                                       dataset_snapshot=pin["dataset_snapshot"])
    response = SimpleNamespace(hits=[SimpleNamespace(asset_id=aid) for aid in sorted(ids)], versions=versions)
    result = runner.validate_response(response, kind="image", document=document, candidate_ids=ids)
    assert result["ranking_count"] == 200
    response.versions = versions.model_copy(update={"model_version": "other@revision"})
    with pytest.raises(ValueError, match="image_response_model_version_mismatch"):
        runner.validate_response(response, kind="image", document=document, candidate_ids=ids)
