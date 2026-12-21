"""C4 explicit preflight/run. Draft inputs never reach model construction."""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
sys.dont_write_bytecode = True
from evaluation.ood_run import preflight, run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preflight", "run"))
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--expected-protocol-sha256", required=True)
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--cache-root", type=Path, default=Path.home() / ".cache/huggingface/hub")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--source-sha")
    parser.add_argument("--execute-approved-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.action == "preflight":
            report, *_ = preflight(args.repo, args.protocol, args.queries,
                                   args.expected_protocol_sha256, args.cache_root)
            # Inventory/report only: no secret/environment expansion or model loading.
            print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
            return 0 if report["status"] == "ready_for_explicit_run" else 2
        if not args.execute_approved_run or args.output is None or args.source_sha is None:
            raise ValueError("explicit_run_flag_output_and_source_sha_required")
        report = run(args.repo, args.output, args.protocol, args.queries,
                     args.expected_protocol_sha256, args.cache_root, args.source_sha)
        print(json.dumps({k: report.get(k) for k in ("status", "error_type", "error_code", "service_calls",
                          "query_encode_calls", "reference_preserved", "sources_preserved")}, ensure_ascii=False))
        return 0 if report["status"] == "complete" else 2
    except Exception as error:
        report = {"status": "blocked", "error_type": type(error).__name__}
        if isinstance(error, ValueError) and str(error).replace("_", "").isalnum():
            report["error_code"] = str(error)
        print(json.dumps(report), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
