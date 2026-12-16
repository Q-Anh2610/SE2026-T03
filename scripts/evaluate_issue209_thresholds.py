"""Offline C4 report from reviewed locked inputs and existing service observations."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluation.ood_threshold import check_lock, evaluate, file_hash


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--expected-protocol-sha256", required=True)
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--observations", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        protocol, queries, candidates = check_lock(
            args.protocol, args.queries, args.candidates,
            expected_protocol_sha256=args.expected_protocol_sha256)
        raw = json.loads(args.observations.read_bytes())
        if (raw["protocol_sha256"] != args.expected_protocol_sha256
                or raw["queries_sha256"] != file_hash(args.queries)
                or set(raw["profiles"]) != set(protocol["profiles"])):
            raise ValueError("observations_protocol_or_query_binding_mismatch")
        report = {"schema_version": "issue209-ood-report-v1",
                  "scope": "validation-only, English, candidate200, filters={}; no HTTP activation",
                  "protocol_sha256": file_hash(args.protocol), "queries_sha256": file_hash(args.queries),
                  "observations_sha256": file_hash(args.observations),
                  "profiles": {name: evaluate(queries, raw["profiles"][name], profile, candidates,
                                               protocol["criteria"])
                               for name, profile in protocol["profiles"].items()}}
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(f"C4 offline report refused: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
