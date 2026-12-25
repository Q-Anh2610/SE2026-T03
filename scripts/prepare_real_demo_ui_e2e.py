"""Prepare immutable local inputs for the #251 real browser smoke."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    args = parser.parse_args()
    sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "backend"), str(ROOT)]
    try:
        import setup_real_demo as setup
        from run_real_demo_frontend import load_preview_map
        from smoke_real_demo_backend import expected_versions, select_image
        config = json.loads(args.config.read_text(encoding="utf-8-sig"), object_pairs_hook=setup.unique_object)
        output, receipt = setup.load_prepared_output(config)
        build = output / "frontend/frontend-build.json"
        built = json.loads(build.read_text(encoding="utf-8-sig"))
        setup.require(built["status"] == "frontend_built" and built["run_id"] == receipt["run_id"],
                      "Successful matching frontend build required.")
        reference = (output / "package/assets.json").read_bytes()
        setup.require(sha256(reference).hexdigest() == setup.ASSETS_SHA256, "Reference hash mismatch.")
        previews = load_preview_map(output)
        aid, name, image, mime = select_image(output)
        evidence = ROOT / "work" / ("issue251-ui-e2e-" + uuid4().hex)
        evidence.mkdir(parents=True, exist_ok=False)
        (evidence / "assets.json").write_bytes(reference)
        image_name = "query.jpg" if mime == "image/jpeg" else "query.png"
        (evidence / image_name).write_bytes(image)
        suite = {
            "schema_version": "issue251-real-ui-v1",
            "run_id": receipt["run_id"], "snapshot": config["snapshot"],
            "origin": f"http://127.0.0.1:{config['ports']['frontend']}",
            "reference_file": "assets.json", "reference_sha256": setup.ASSETS_SHA256,
            "asset_count": 1000, "candidate_limit": 200,
            "query_image": image_name, "query_mime": mime,
            "query_sha256": sha256(image).hexdigest(), "query_asset_id": aid,
            "preview_sha256": {key: sha256(path.read_bytes()).hexdigest() for key, path in previews.items()},
            "text_versions": expected_versions("text"), "image_versions": expected_versions("image"),
            "input_receipt_sha256": setup.file_sha256(output / "inputs-receipt.json"),
            "frontend_build_sha256": setup.file_sha256(build),
            "prepared_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        input_path = evidence / "suite-input.json"
        input_path.write_text(json.dumps(suite, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (evidence / "INPUT-CHECKSUMS.sha256").write_text("".join(
            f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n"
            for p in sorted(evidence.iterdir()) if p.is_file()
        ), encoding="utf-8")
        print(json.dumps({"status": "ui_input_prepared", "input": str(input_path), "evidence": str(evidence)}))
        return 0
    except Exception as error:
        print(json.dumps({"status": "ui_input_failed", "error_type": type(error).__name__}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
