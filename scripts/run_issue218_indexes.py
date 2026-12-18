"""C5: plan/preflight không inference; run cần external plan và giao việc riêng."""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
sys.dont_write_bytecode = True


def main(argv=None):
    from app.search import snapshot_run as runner
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "preflight", "run"))
    parser.add_argument("--prepared-root", type=Path)
    parser.add_argument("--expected-config-sha256")
    parser.add_argument("--source-sha")
    parser.add_argument("--cache-root", type=Path)
    parser.add_argument("--run-output", type=Path)
    parser.add_argument("--reuse-clip-run", type=Path)
    parser.add_argument("--expected-origin-summary-sha256")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--expected-plan-sha256")
    parser.add_argument("--authorization", type=Path)
    parser.add_argument("--expected-authorization-sha256")
    parser.add_argument("--execute-approved-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.action == "plan":
            if any(value is None for value in (args.prepared_root, args.expected_config_sha256,
                       args.source_sha, args.cache_root, args.run_output, args.output)):
                parser.error("plan requires prepared/config/source/cache/run-output/output")
            output = runner.output_path(ROOT, args.output)
            plan = runner.create_plan(ROOT, args.prepared_root, args.expected_config_sha256,
                                      args.cache_root, args.run_output, args.source_sha,
                                      reuse_clip_run=args.reuse_clip_run,
                                      expected_origin_summary_sha256=args.expected_origin_summary_sha256)
            runner.index.require(not output.is_relative_to(Path(plan["run_output"])), "plan_output_overlaps_run_output")
            output.parent.mkdir(parents=True, exist_ok=True)
            runner.index.write_json(output, plan)
            print(json.dumps({"status": "draft_plan_created", "plan_sha256": runner.file_hash(output),
                              "protected_files": len(plan["protected_sha256"]), "model_calls": 0,
                              "resources": plan["resources_observed"]}))
            return 0
        if args.plan is None or args.expected_plan_sha256 is None:
            parser.error("plan and expected-plan-sha256 required")
        if args.action == "preflight":
            report, _ = runner.preflight(args.plan, args.expected_plan_sha256)
        else:
            if args.authorization is None or args.expected_authorization_sha256 is None:
                parser.error("run requires authorization and expected-authorization-sha256")
            report = runner.run(args.plan, args.expected_plan_sha256, args.authorization,
                                args.expected_authorization_sha256, execute=args.execute_approved_run)
        if args.action == "run":
            displayed = {name: report.get(name) for name in ("status", "source_sha", "used", "references_preserved",
                          "sources_preserved", "cache_preserved", "inputs_preserved", "agreement_preserved", "handoff_zip_sha256",
                          "origin_preserved", "aggregate_used", "model_load_attempts", "error_type", "error_code")}
            displayed["profiles"] = {name: {key: value[key] for key in ("status", "asset_count")}
                                     for name, value in report["profiles"].items()}
            displayed["smoke_observations"] = len(report["smoke"])
        else:
            displayed = report
        print(json.dumps(displayed, ensure_ascii=False))
        return 0 if report["status"] in {"ready_for_explicit_assignment", "complete"} else 2
    except Exception as error:
        report = {"status": "blocked", "error_type": type(error).__name__}
        if isinstance(error, ValueError) and str(error).replace("_", "").isalnum():
            report["error_code"] = str(error)
        print(json.dumps(report), file=sys.stderr)
        return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
