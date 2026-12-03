"""Đối chiếu số học archive #128/#150; không chạy retrieval hoặc mở storage."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
parser.add_argument("--output", type=Path, required=True, help="File JSON mới, không ghi đè.")
args = parser.parse_args()
root = args.repo.resolve()
output = args.output.resolve()
if output.exists():
    parser.error("Output đã tồn tại; chọn file mới để giữ lịch sử.")
if sys.flags.optimize:
    parser.error("Không dùng -O/-OO vì auditor cần giữ các assertions.")

def read(relative):
    return json.loads((root / relative).read_text(encoding="utf-8"))

def sha(relative):
    return hashlib.sha256((root / relative).read_bytes()).hexdigest()

def near(actual, expected, label):
    assert math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12), (label, actual, expected)

def percentile(values, p):
    return sorted(values)[math.ceil(len(values) * p) - 1]

protected = subprocess.check_output(
    ["rtk", "proxy", "git", "ls-files", "evaluation/configs", "evaluation/results",
     "data/benchmark", "data/manifests", "docs/configs"], cwd=root, text=True
).splitlines()
before = {name: sha(name) for name in protected}
raw128 = read("evaluation/results/issue128-w6-20261119-rerun1/raw-results.json")
report128 = read("evaluation/results/issue128-w6-20261119-rerun1/report.json")
assert raw128["status"] == report128["status"] == "complete"
quality = {}
for kind, expected_n in [("text", 42), ("image", 12)]:
    records = raw128[kind]["records"]
    assert len(records) == expected_n and not raw128[kind]["errors"]
    positive = [r for r in records if r["relevant_asset_ids"]]
    assert len({r["query_id"] for r in records}) == expected_n
    for record in records:
        assert len(record["retrieved_asset_ids"]) == len(set(record["retrieved_asset_ids"])) == 200
        assert record["status"] == "ok"
    metrics = {}
    for k in (5, 10):
        ndcgs, recalls, hits = [], [], []
        for record in records:
            relevant = set(record["relevant_asset_ids"])
            found = [asset in relevant for asset in record["retrieved_asset_ids"][:k]]
            hits.append(float(any(found)))
            dcg = sum(int(flag) / math.log2(rank + 1) for rank, flag in enumerate(found, 1))
            ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(k, len(relevant)) + 1))
            ndcgs.append(dcg / ideal if ideal else 0.0)
            if relevant:
                recalls.append(sum(found) / len(relevant))
        for name, values in [(f"ndcg@{k}", ndcgs), (f"recall@{k}", recalls)]:
            metrics[name] = sum(values) / len(values)
            for origin in (raw128, report128):
                near(origin[kind]["metrics"][name]["macro_average"], metrics[name], name)
                assert origin[kind]["metrics"][name]["denominator"] == len(values)
        if kind == "text":
            metrics[f"hit@{k}"] = sum(hits) / len(hits)
            for origin in (raw128, report128):
                near(origin[kind]["metrics"][f"hit@{k}"]["macro_average"], metrics[f"hit@{k}"], "hit")
                assert origin[kind]["metrics"][f"hit@{k}"]["denominator"] == expected_n
        else:
            assert f"hit@{k}" not in report128[kind]["metrics"]
    latencies = [r["latency_ms"] for r in records]
    for p in (0.5, 0.95):
        near(report128[kind]["latency_ms"][f"p{int(p*100)}"], percentile(latencies, p), "latency128")
    quality[kind] = {"query_count": len(records), "positive_count": len(positive),
                     "no_positive_query_ids": [r["query_id"] for r in records if not r["relevant_asset_ids"]],
                     "metrics_recomputed": metrics}

assert quality["text"]["positive_count"] == 38
assert quality["text"]["no_positive_query_ids"] == ["q0031", "q0053", "q0057", "q0066"]
qrels_paths = {"text": "data/benchmark/qrels.csv", "image": "data/benchmark/image_qrels_v1.csv"}
for kind, relative in qrels_paths.items():
    with (root / relative).open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for record in raw128[kind]["records"]:
        expected = {r["asset_id"] for r in rows if r["query_id"] == record["query_id"] and int(r["relevance"]) >= 1}
        assert set(record["relevant_asset_ids"]) == expected

performance = {}
report150 = read("evaluation/results/issue150-w7-20261201-run2/report.json")
assert report150["status"] == "complete" and all(report150["preservation"].values())
sample_counts = {"cold": 0, "warmup": 0, "warm": 0}
pids = set()
for kind, n in [("text", 126), ("image", 36)]:
    warm = read(f"evaluation/results/issue150-w7-20261201-run2/warm-{kind}-1.json")
    assert warm["status"] == "complete"
    pids.add(warm["pid"])
    measured = [s for s in warm["samples"] if s["phase"] == "warm"]
    warmups = [s for s in warm["samples"] if s["phase"] == "warmup"]
    assert len(measured) == n and len(warmups) == 5
    assert all(s["status"] == "ok" and s["ranking_count"] == 200 for s in warm["samples"])
    sample_counts["warm"] += len(measured)
    sample_counts["warmup"] += len(warmups)
    actual = report150["warm"][kind]
    assert actual["successes"] == n and actual["errors"] == 0
    for p in (0.5, 0.95):
        near(actual["latency_ms"][f"p{int(p*100)}"], percentile([s["latency_ms"] for s in measured], p), "latency150")
    near(actual["successful_requests_per_second"], n / warm["warm_summary"]["wall_seconds"], "throughput")
    cold_values = []
    for i in range(1, 4):
        cold = read(f"evaluation/results/issue150-w7-20261201-run2/cold-{kind}-{i}.json")
        assert cold["status"] == "complete" and len(cold["samples"]) == 1
        assert cold["samples"][0]["status"] == "ok"
        pids.add(cold["pid"])
        cold_values.append(cold["first_service_call_ms"])
        sample_counts["cold"] += 1
    for p in (0.5, 0.95):
        near(report150["cold"][kind][f"first_call_p{int(p*100)}_ms"], percentile(cold_values, p), "cold150")
    performance[kind] = {"warm_count": n, "warm_p50_ms": actual["latency_ms"]["p50"],
                         "warm_p95_ms": actual["latency_ms"]["p95"],
                         "successful_requests_per_second": actual["successful_requests_per_second"]}
assert len(pids) == 8 and sample_counts == {"cold": 6, "warmup": 10, "warm": 162}
assert all(sha(name) == value for name, value in before.items())
result = {
    "schema_version": "issue167-offline-archive-audit-v1", "status": "passed",
    "audited_at_utc": datetime.now(timezone.utc).isoformat(),
    "python_version": sys.version.split()[0],
    "checkout_head": subprocess.check_output(["rtk", "proxy", "git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
    "checkout_dirty": bool(subprocess.check_output(["rtk", "proxy", "git", "status", "--porcelain"], cwd=root, text=True).strip()),
    "auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "benchmark_executed": False, "models_loaded": False, "network_used": False,
    "quality_raw_report_and_qrels_consistent": quality,
    "performance_raw_report_consistent": performance,
    "service_call_counts": sample_counts, "total_calls": sum(sample_counts.values()), "worker_pids": len(pids),
    "protected_file_count": len(before), "protected_raw_bytes_unchanged": True,
    "artifact_sha256": {name: before[name] for name in before if name.startswith("evaluation/results/issue128-w6-20261119-rerun1/") or name.endswith("issue150-w7-20261201-run2/report.json")},
    "limitations": ["Recomputed existing rankings/latencies only; no new retrieval observations.",
                    "Storage preservation read from historical evidence, not a new live storage audit.",
                    "Source SHA and environment belong to historical runs, not this documentation checkout."]
}
output.parent.mkdir(parents=True, exist_ok=True)
assert not output.exists(), "Refuse to overwrite an audit result"
output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"status": result["status"], "quality_queries": 54, "service_calls": result["total_calls"], "protected_files": len(before)}))
