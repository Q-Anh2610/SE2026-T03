"""C4 review/run gates with small synthetic byte fixtures, never a model run."""

from copy import deepcopy
from html.parser import HTMLParser
import json
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
import pytest

from evaluation import ood_review, ood_run
from evaluation.ood_threshold import file_hash


def test_review_label_menu_has_all_five_options():
    class Labels(HTMLParser):
        def __init__(self):
            super().__init__()
            self.in_labels, self.values = False, []
        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "select":
                self.in_labels = attrs.get("id") == "label"
            elif tag == "option" and self.in_labels:
                self.values.append(attrs.get("value"))
        def handle_endtag(self, tag):
            if tag == "select":
                self.in_labels = False
    parser = Labels()
    parser.feed(Path(ood_review.__file__).with_name("ood_review.html").read_text(encoding="utf-8"))
    assert parser.values == ["", "id", "ood", "snapshot_missing", "ambiguous"]


@pytest.fixture
def packet_repo(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    root = repo / "inputs"
    (root / "previews").mkdir(parents=True)
    preview = root / "previews/a.jpg"
    with Image.new("RGB", (4, 4)) as image:
        image.save(preview)
    metadata = [{"asset_id": f"asset-{i:03}", "name": "fixture </script><script>alert(1)</script>"} for i in range(200)]
    (repo / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
    ready = [{"metadata": row, "image_path": "previews/a.jpg", "preview_sha256": file_hash(preview)} for row in metadata]
    (root / "ready.json").write_text(json.dumps(ready), encoding="utf-8")
    artifact = repo / "evaluation/configs/issue114-w6-retrieval.frozen.json"
    artifact.parent.mkdir(parents=True)
    artifact.write_text(json.dumps({"files": {"candidate_metadata": {"path": "metadata.json", "sha256": file_hash(repo / "metadata.json")}},
          "local_files": {"clip_input_root": "inputs", "bindings": [{"path": "inputs/ready.json", "sha256": file_hash(root / "ready.json")}]}}), encoding="utf-8")
    monkeypatch.setattr(ood_review, "FROZEN_SHA256", file_hash(artifact))
    query = {"query_id": "fixture-q", "query": "fixture question", "query_group_id": "fixture-q",
             "label": None, "language": "en", "split": "validation", "provenance": "synthetic test",
             "relevant_asset_ids": [], "review": {"status": "pending", "reviewer": None}}
    queries = repo / "queries.jsonl"
    queries.write_text(json.dumps(query) + "\n", encoding="utf-8")
    return repo, queries, preview, artifact


def test_review_packet_is_self_contained_and_does_not_assign_labels(packet_repo, tmp_path):
    repo, queries, _, _ = packet_repo
    original = queries.read_bytes()
    packet = ood_review.review_packet(repo, queries)
    assert len(packet["assets"]) == 200
    assert packet["assets"][0]["preview"].startswith("data:image/jpeg;base64,")
    assert packet["queries"][0]["label"] is None
    assert packet["queries"][0]["review"]["reviewer"] is None
    output = tmp_path / "review.html"
    ood_review.write_review_html(packet, output)
    html = output.read_text(encoding="utf-8")
    assert "\\u003c/script>" in html
    assert "fixture </script>" not in html
    assert "connect-src 'none'" in html
    assert "new Date().toISOString()" in html  # Only the manual completion handler sets this.
    assert queries.read_bytes() == original
    with pytest.raises(FileExistsError):
        ood_review.write_review_html(packet, output)


@pytest.mark.parametrize("mutation", ["frozen", "metadata", "ready", "preview"])
def test_review_packet_rejects_byte_drift(packet_repo, mutation):
    repo, queries, preview, artifact = packet_repo
    target = {"frozen": artifact, "metadata": repo / "metadata.json", "ready": repo / "inputs/ready.json", "preview": preview}[mutation]
    target.write_bytes(target.read_bytes() + b" ")
    with pytest.raises(ValueError, match="hash_mismatch"):
        ood_review.review_packet(repo, queries)


def approved_budget(count):
    return {"clip_service_calls": count, "c3_service_calls": count,
            "max_clip_query_encodes": 2 * count, "max_e5_query_encodes": count,
            "retries": 0, "extra_warmup_queries": 0, "rebuilds": 0,
            "model_or_dataset_downloads": 0, "device": "cpu", "torch_threads": 4,
            "torch_interop_threads": 4, "seed": 0}


def test_exact_approved_budget():
    doc = {"run_authorization": {"budget": approved_budget(40)}, "frozen_artifact_sha256": ood_run.FROZEN_SHA256,
           "tie_break": ["ood_false_acceptance_asc", "id_false_rejection_asc", "ndcg10_desc", "threshold_asc"],
           "max_execution_errors_for_use": 0}
    assert ood_run.budget_for(doc, 40)["max_clip_query_encodes"] == 80
    for key, replacement in (("retries", 1), ("clip_service_calls", 41), ("device", "cuda"), ("seed", False)):
        bad = deepcopy(doc)
        bad["run_authorization"]["budget"][key] = replacement
        with pytest.raises(ValueError, match="budget"):
            ood_run.budget_for(bad, 40)
    for key, replacement in (("tie_break", ["threshold_asc"]), ("max_execution_errors_for_use", 1)):
        bad = deepcopy(doc)
        bad[key] = replacement
        with pytest.raises(ValueError, match="unsupported_selection"):
            ood_run.budget_for(bad, 40)


def test_draft_preflight_stops_before_model_cache_or_reference_access(monkeypatch):
    repo = Path(__file__).resolve().parents[2]
    path = repo / "evaluation/configs/issue209-ood-threshold.draft.json"
    monkeypatch.setattr(ood_run, "cache_inventory", lambda *a: pytest.fail("cache touched before draft rejection"))
    with pytest.raises(ValueError, match="not_locked"):
        ood_run.preflight(repo, path, repo / "data/benchmark/issue209-queries.draft.jsonl", file_hash(path), Path("unused"))


def test_cache_inventory_needs_weights_and_tokenizer_without_loading_them(tmp_path):
    pins = [SimpleNamespace(model_id="fixture/clip", model_revision="r1"), SimpleNamespace(model_id="fixture/e5", model_revision="r2")]
    data = ood_run.cache_inventory(tmp_path, pins)
    assert all(item["missing"] for item in data.values())
    for name, item in data.items():
        folder = Path(item["snapshot"])
        folder.mkdir(parents=True)
        required = ["config.json", "tokenizer_config.json", "special_tokens_map.json", "tokenizer.json", "model.safetensors"]
        if name == "clip":
            required += ["preprocessor_config.json", "vocab.json", "merges.txt"]
        for filename in required:
            (folder / filename).write_bytes(b"synthetic cache bytes; not real weights")
    assert not any(item["missing"] for item in ood_run.cache_inventory(tmp_path, pins).values())


def test_output_is_new_and_scoped(tmp_path):
    assert ood_run.output_path(tmp_path, tmp_path / "data/processed/issue209/new").name == "new"
    for path in (tmp_path, tmp_path / "outside", tmp_path / "data/processed/issue209"):
        with pytest.raises(ValueError):
            ood_run.output_path(tmp_path, path)


def test_offline_cli_requires_explicit_run_flag_before_invoking_runner(monkeypatch, tmp_path):
    from scripts import run_issue209_thresholds as cli

    monkeypatch.setattr(cli, "run", lambda *a: pytest.fail("runner called without explicit flag"))
    assert cli.main(["run", "--protocol", str(tmp_path / "unused"), "--queries", "unused",
                     "--expected-protocol-sha256", "0" * 64]) == 2
