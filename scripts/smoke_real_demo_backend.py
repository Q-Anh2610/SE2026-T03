"""Real loopback HTTP smoke for #251; requests create two demo search events."""
import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[1]


class SmokeError(ValueError):
    """Safe smoke failure without raw database/connection exceptions."""


def require(condition, message):
    if not condition:
        raise SmokeError(message)


def expected_asset(row):
    def public(value):
        if value is None:
            return None
        parts = urlsplit(value)
        return value if parts.scheme in {"http", "https"} and parts.hostname and not parts.username and not parts.password else None
    return {
        **{k: row[k] for k in (
            "asset_id", "description", "category", "tags", "formats", "face_count",
            "source", "author", "license",
        )},
        "name": row["name"] if row["name"] and row["name"].strip() else row["asset_id"],
        "source_url": public(row["source_url"]),
        "thumbnail_url": public(row["thumbnail_path"]),
    }


def expected_versions(kind):
    return {
        "model_version": "openai/clip-vit-base-patch32@3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268",
        "index_version": "issue218-home-interior-1000-v1-clip-v1",
        "dataset_snapshot": "home-interior-1000-v1-sha256:7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73",
        "config_version": (
            "clip-text-exact-all-filtered-v1-k200" if kind == "text"
            else "image-exact-all-filtered-rgb-v1-k200"
        ),
    }


def check_search(body, reference, kind, query):
    from app.schemas.clip_threshold import CLIPTextSearchResponse
    from app.schemas.image_search import LiveImageSearchResponse
    try:
        model = (CLIPTextSearchResponse if kind == "text" else LiveImageSearchResponse).model_validate(body)
    except ValueError:
        raise SmokeError("Search response violates the live response contract.") from None
    require(body.get("mock") is False, "Search returned mock results.")
    require(body["versions"] == expected_versions(kind), "Search versions do not match pinned C5.")
    require(model.query == query and model.pagination.page == 1 and model.pagination.limit == 5,
            "Search query or pagination mismatch.")
    require(0 < len(model.results) <= 5, "Smoke search returned no visible results.")
    for result in model.results:
        aid = result.asset.asset_id
        require(aid in reference, "Search returned an ID outside the snapshot.")
        require(result.asset.model_dump(mode="json") == expected_asset(reference[aid]),
                "Search public metadata differs from reference.")
    if kind == "text":
        require(body["threshold_decision"]["state"] == "not_applied"
                and body["threshold_decision"]["reason"] == "disabled",
                "Unexpected threshold policy in C5 demo.")
    return model


def check_event(row, response, kind, query):
    require(str(row["search_event_id"]) == response["search_event_id"] == response["query_id"],
            "Durable event ID mismatch.")
    require(row["query_type"] == kind and row["filters"] == {}, "Durable event type/filters mismatch.")
    require(row["result_asset_ids"] == [x["asset"]["asset_id"] for x in response["results"]],
            "Durable event result IDs differ from HTTP response.")
    for key, value in response["versions"].items():
        require(row[key] == value, "Durable event versions differ from HTTP response.")
    require(
        (row["query_text"] == query and row["query_image_ref"] is None) if kind == "text"
        else (row["query_image_ref"] == query and row["query_text"] is None),
        "Durable event query mismatch.",
    )
    if kind == "text":
        provenance = row["retrieval_provenance"]
        require(isinstance(provenance, dict) and provenance.get("threshold_decision") == response["threshold_decision"],
                "Durable text threshold provenance differs from HTTP.")
    require(row["created_at"] is not None and row["created_at"].tzinfo is not None,
            "Durable event timestamp is missing.")


def select_image(output):
    from PIL import Image
    mapping = csv.DictReader(io.StringIO((output / "package/package-preview-map.csv").read_text(encoding="utf-8-sig")))
    for row in mapping:
        path = (output / "package" / row["preview_path"]).resolve()
        require(path.is_relative_to((output / "package/previews").resolve()), "Unsafe smoke image path.")
        raw = path.read_bytes()
        require(sha256(raw).hexdigest() == row["sha256"], "Smoke image checksum mismatch.")
        if not 0 < len(raw) <= 5 * 1024 * 1024:
            continue
        with Image.open(io.BytesIO(raw)) as image:
            if image.format in {"JPEG", "PNG"} and max(image.size) <= 4096:
                return row["asset_id"], path.name, raw, "image/jpeg" if image.format == "JPEG" else "image/png"
    raise SmokeError("No supported mapped preview for image smoke.")


def run(config, evidence):
    import httpx
    from sqlalchemy import create_engine, select, text
    import setup_real_demo as setup
    from run_real_demo_backend import backend_options
    from app.models import SearchEvent

    output, inputs = setup.load_prepared_output(config)
    plan = json.loads((output / "runtime/runtime.json").read_text(encoding="utf-8-sig"))
    require(plan.get("run_id") == inputs["run_id"] and plan.get("status") == "runtime_prepared"
            and plan.get("backend_port") == config["ports"]["backend"], "Runtime plan mismatch.")
    raw = (output / "package/assets.json").read_bytes()
    require(sha256(raw).hexdigest() == setup.ASSETS_SHA256, "Reference hash mismatch.")
    rows = json.loads(raw)
    reference = {row["asset_id"]: row for row in rows}
    require(len(rows) == len(reference) == 1000, "Unexpected reference count.")
    engine = create_engine(
        backend_options(config, output, plan)["database_url"],
        hide_parameters=True, connect_args={"connect_timeout": 5},
    )

    def save(name, value):
        (evidence / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def checked_response(response, filename):
        require(response.status_code == 200, f"{filename}: HTTP status {response.status_code}.")
        try:
            body = response.json()
        except ValueError:
            raise SmokeError(f"{filename}: non-JSON response.") from None
        save(filename, body)
        return body

    responses = {}
    try:
        with engine.connect() as con:
            con.execute(text("SET TRANSACTION READ ONLY"))
            identity = con.execute(text("SELECT current_database(), current_user")).one()
            require(tuple(identity) == ("test_issue251_demo", "semantic"), "Smoke DB identity mismatch.")
            con.rollback()
        origin = f"http://127.0.0.1:{config['ports']['backend']}"
        with httpx.Client(base_url=origin, timeout=120, trust_env=False, follow_redirects=False) as client:
            require(checked_response(client.get("/healthz"), "health.json") == {"status": "ok"}, "Liveness mismatch.")
            ordered = sorted(reference)
            seen = []
            for page in range(1, 21):
                body = checked_response(client.get("/api/v1/assets", params={"page": page, "limit": 50}),
                                        f"assets-page-{page:02d}.json")
                require(body.get("mock") is False, "Asset list returned mock data.")
                require(body["pagination"] == {
                    "page": page, "limit": 50, "total": 1000, "pages": 20, "has_next": page < 20,
                }, "Asset list pagination mismatch.")
                expected_ids = ordered[(page - 1) * 50:page * 50]
                require(body["items"] == [expected_asset(reference[aid]) for aid in expected_ids],
                        "Asset list IDs or metadata mismatch.")
                seen.extend(x["asset_id"] for x in body["items"])
            require(seen == ordered, "Asset list does not cover snapshot exactly.")
            text_query = "wooden chair"
            text_body = checked_response(client.post("/api/v1/search/text", json={
                "query": text_query, "query_language": "en", "filters": {}, "page": 1, "limit": 5,
            }), "text-response.json")
            check_search(text_body, reference, "text", text_query)
            image_aid, filename, image_raw, mime = select_image(output)
            image_query = "sha256:" + sha256(image_raw).hexdigest()
            image_body = checked_response(client.post("/api/v1/search/image", data={
                "filters": "{}", "page": "1", "limit": "5",
            }, files={"image": (filename, image_raw, mime)}), "image-response.json")
            check_search(image_body, reference, "image", image_query)
            responses = {"text": (text_body, text_query), "image": (image_body, image_query)}
            detail_ids = sorted({x["asset"]["asset_id"] for body, _ in responses.values() for x in body["results"]})
            for index, aid in enumerate(detail_ids):
                body = checked_response(client.get("/api/v1/assets/" + aid), f"detail-{index:02d}.json")
                require(body.get("mock") is False and body["asset"] == expected_asset(reference[aid]),
                        "Asset detail metadata mismatch.")

        events = []
        with engine.connect() as con:
            con.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
            require(con.scalar(text("SHOW transaction_read_only")) == "on", "Event verification is not read-only.")
            try:
                for kind, (body, query) in responses.items():
                    event_id = UUID(body["search_event_id"])
                    matches = con.execute(select(SearchEvent.__table__).where(
                        SearchEvent.search_event_id == event_id
                    )).mappings().all()
                    require(len(matches) == 1, "Search event not durable in target DB.")
                    check_event(matches[0], body, kind, query)
                    events.append({
                        "query_type": kind, "search_event_id": str(event_id),
                        "result_asset_ids": matches[0]["result_asset_ids"],
                        "versions": body["versions"], "durable": True,
                    })
            finally:
                con.rollback()
        save("durable-events.json", events)
        return {
            "status": "backend_smoke_passed", "snapshot": config["snapshot"], "run_id": inputs["run_id"],
            "origin": origin, "transport": "loopback_http",
            "input_receipt_sha256": setup.file_sha256(output / "inputs-receipt.json"),
            "runtime_plan_sha256": setup.file_sha256(output / "runtime/runtime.json"),
            "asset_list_pages_verified": 20, "asset_count": 1000,
            "text_search_passed": True, "image_search_passed": True,
            "image_query_asset_id": image_aid, "detail_records_verified": len(detail_ids),
            "durable_events_verified": 2, "events": events,
            "mock": False, "frontend_verified": False, "demo_ready": False,
            "quality_latency_benchmark_performed": False,
        }
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    args = parser.parse_args()
    sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "scripts"), str(ROOT)]
    evidence = ROOT / "work" / ("issue251-backend-smoke-" + uuid4().hex)
    evidence.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    try:
        config = json.loads(args.config.read_text(encoding="utf-8-sig"))
        summary = run(config, evidence)
        exit_code = 0
    except Exception as error:
        summary = {
            "status": "backend_smoke_failed", "error_type": type(error).__name__,
            "reason": str(error) if isinstance(error, SmokeError)
            else "HTTP/DB dependency or input check failed; inspect local responses.",
            "demo_ready": False,
        }
        exit_code = 1
    summary.update(started_at_utc=started, completed_at_utc=datetime.now(timezone.utc).isoformat(),
                   helper_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
    (evidence / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (evidence / "exit-code.txt").write_text(f"{exit_code}\n", encoding="ascii")
    files = sorted(p for p in evidence.iterdir() if p.is_file())
    (evidence / "CHECKSUMS.sha256").write_text("".join(
        f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in files
    ), encoding="utf-8")
    print("STATUS:", summary["status"])
    if exit_code:
        print("Reason:", summary["reason"])
    print("Report:", evidence / "summary.json")
    print("Exit code:", exit_code)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
