"""Build and serve the existing real-demo UI with loopback API/local-preview proxy."""
import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import mimetypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.parse import quote, unquote, urlsplit
from uuid import uuid4
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


class FrontendError(ValueError):
    """Safe frontend preparation/proxy validation failure."""


def require(condition, message):
    if not condition:
        raise FrontendError(message)


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def tree_hashes(root):
    root = Path(root).resolve()
    result = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink() and path.resolve().is_relative_to(root), "Unsafe frontend build member.")
        if path.is_file():
            result[path.relative_to(root).as_posix()] = digest(path)
    return result


def build_frontend(config, *, runner=None, output_loader=None):
    if output_loader is None:
        import setup_real_demo as setup
        output_loader = setup.load_prepared_output
    output, inputs = output_loader(config)
    runtime_plan = output / "runtime/runtime.json"
    runtime = json.loads(runtime_plan.read_text(encoding="utf-8-sig"))
    require(runtime.get("run_id") == inputs["run_id"] and runtime.get("status") == "runtime_prepared",
            "Matching prepared runtime plan required.")
    node = shutil.which("node")
    require(node is not None, "Node is missing.")
    frontend = ROOT / "frontend"
    tsc = frontend / "node_modules/typescript/bin/tsc"
    vite = frontend / "node_modules/vite/bin/vite.js"
    require(tsc.is_file() and vite.is_file(), "Frontend lockfile dependencies are not installed.")
    stage = output / "frontend"
    require(not stage.exists(), "Frontend stage already exists; inspect it before building again.")
    stage.mkdir(exist_ok=False)
    if runner is None:
        runner = subprocess.run
    report = {
        "schema_version": "real-demo-frontend-v1", "status": "frontend_building",
        "run_id": inputs["run_id"], "snapshot": config["snapshot"],
        "input_receipt_sha256": digest(output / "inputs-receipt.json"),
        "runtime_plan_sha256": digest(runtime_plan),
        "dist_root": str(stage / "dist"),
        "backend_origin": f"http://127.0.0.1:{config['ports']['backend']}",
        "frontend_origin": f"http://127.0.0.1:{config['ports']['frontend']}",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "search_mode": "api", "api_base_url": "",
        "frontend_verified": False, "demo_ready": False,
    }
    report_path = stage / "frontend-build.json"
    try:
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        env = os.environ.copy()
        env.update({"VITE_SEARCH_MODE": "api", "VITE_API_BASE_URL": ""})
        for name, command in (
            ("typecheck", [node, str(tsc), "--noEmit", "-p", str(frontend / "tsconfig.json")]),
            ("build", [node, str(vite), "build", "--outDir", str(stage / "dist")]),
        ):
            completed = runner(command, cwd=frontend, env=env, capture_output=True,
                               text=True, encoding="utf-8", timeout=300, shell=False)
            (stage / f"{name}.stdout.log").write_text(completed.stdout or "", encoding="utf-8")
            (stage / f"{name}.stderr.log").write_text(completed.stderr or "", encoding="utf-8")
            require(completed.returncode == 0, f"Frontend {name} failed; inspect local stage logs.")
        require((stage / "dist/index.html").is_file(), "Frontend index.html is missing.")
        hashes = tree_hashes(stage / "dist")
        require(bool(hashes), "Frontend build is empty.")
        report.update(status="frontend_built", dist_file_hashes=hashes)
    except Exception as error:
        report.update(status="frontend_build_failed",
                      reason=str(error) if isinstance(error, FrontendError) else "Frontend build process failed.")
    report["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {**report, "receipt_path": str(report_path)}


def load_preview_map(output, *, expected_count=1000):
    package = output / "package"
    rows = json.loads((package / "assets.json").read_text(encoding="utf-8-sig"))
    expected = {row["asset_id"] for row in rows}
    require(len(rows) == len(expected) == expected_count, "Preview reference IDs are invalid.")
    result = {}
    reader = csv.DictReader(io.StringIO((package / "package-preview-map.csv").read_text(encoding="utf-8-sig")))
    for row in reader:
        aid = row["asset_id"]
        require(aid not in result and aid in expected, "Duplicate or unknown preview mapping ID.")
        path = (package / row["preview_path"]).resolve()
        require(path.is_relative_to((package / "previews").resolve()) and path.is_file(),
                "Preview mapping points outside packaged previews.")
        require(digest(path) == row["sha256"], "Local preview checksum mismatch.")
        result[aid] = path
    require(set(result) == expected, "Preview mapping does not cover reference exactly.")
    return result


def localize_thumbnails(value, preview_map, origin):
    """Only change presentation thumbnail URLs; preserve source URLs, IDs and provenance."""
    if isinstance(value, list):
        return [localize_thumbnails(item, preview_map, origin) for item in value]
    if not isinstance(value, dict):
        return value
    result = {key: localize_thumbnails(item, preview_map, origin) for key, item in value.items()}
    if "asset_id" in value and "thumbnail_url" in value:
        aid = value["asset_id"]
        require(aid in preview_map, "API returned an asset outside the packaged preview map.")
        result["thumbnail_url"] = origin + "/__demo/previews/" + quote(aid, safe="")
    return result


def static_member(dist, request_path):
    relative = unquote(urlsplit(request_path).path).lstrip("/")
    require("\\" not in relative and ".." not in relative.split("/"), "Unsafe static path.")
    path = (dist / (relative or "index.html")).resolve()
    require(path.is_relative_to(dist.resolve()), "Static path escaped frontend build.")
    if path.is_file():
        return path
    if not Path(relative).suffix:
        return dist / "index.html"
    return None


def serve_frontend(config, *, stop_file=None, controller_token=None):
    import httpx
    import setup_real_demo as setup
    output, inputs = setup.load_prepared_output(config)
    from real_demo_orchestrator import validated_stop_file, watch_stop_file
    stop_file = validated_stop_file(stop_file, output)
    require(controller_token is None or (
        stop_file is not None and len(controller_token) == 32
        and all(c in "0123456789abcdef" for c in controller_token)
    ), "Controller token requires an owned stop file and a valid launch token.")
    stage = output / "frontend"
    build_path = stage / "frontend-build.json"
    build = json.loads(build_path.read_text(encoding="utf-8-sig"))
    origin = f"http://127.0.0.1:{config['ports']['frontend']}"
    backend = f"http://127.0.0.1:{config['ports']['backend']}"
    dist = stage / "dist"
    require(
        build.get("status") == "frontend_built" and build.get("run_id") == inputs["run_id"]
        and build.get("snapshot") == config["snapshot"]
        and build.get("input_receipt_sha256") == digest(output / "inputs-receipt.json")
        and build.get("runtime_plan_sha256") == digest(output / "runtime/runtime.json")
        and build.get("backend_origin") == backend and build.get("frontend_origin") == origin
        and Path(build.get("dist_root", "")).resolve() == dist.resolve()
        and tree_hashes(dist) == build.get("dist_file_hashes"),
        "Frontend build receipt/files do not match the owned run.",
    )
    snapshot_zip = Path(config["inputs"]["snapshot_zip"])
    require(digest(snapshot_zip) == setup.PINNED_ARTIFACT_HASHES["snapshot_zip"], "Snapshot ZIP pin changed.")
    with ZipFile(snapshot_zip) as archive:
        pinned_map = archive.read(config["snapshot"] + "/package-preview-map.csv")
    require((output / "package/package-preview-map.csv").read_bytes() == pinned_map,
            "Local preview map differs from the pinned snapshot ZIP.")
    previews = load_preview_map(output)
    with httpx.Client(trust_env=False, follow_redirects=False, timeout=10) as client:
        health = client.get(backend + "/healthz")
        require(health.status_code == 200 and health.json() == {"status": "ok"}, "Backend liveness unavailable.")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def respond(self, status, body, content_type, *, extra_headers=None):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for key, value in (extra_headers or {}).items():
                self.send_header(key, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def route(self):
            path = urlsplit(self.path).path
            if path == "/ui-healthz":
                self.respond(200, b'{"status":"ok"}', "application/json")
                return
            if path.startswith("/__demo/previews/") and self.command in {"GET", "HEAD"}:
                aid = unquote(path[len("/__demo/previews/"):])
                if aid not in previews:
                    self.respond(404, b"Preview not found", "text/plain")
                    return
                item = previews[aid]
                self.respond(200, item.read_bytes(), mimetypes.guess_type(item.name)[0] or "application/octet-stream")
                return
            if path.startswith("/api/") or path in {"/healthz", "/openapi.json"}:
                if self.headers.get("Transfer-Encoding"):
                    self.respond(400, b'{"error":{"code":"INVALID_REQUEST","message":"Content-Length required."}}', "application/json")
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    self.respond(400, b"Invalid Content-Length", "text/plain")
                    return
                if not 0 <= length <= 12 * 1024 * 1024:
                    self.respond(413, b"Request too large", "text/plain")
                    return
                content = self.rfile.read(length)
                headers = {key: self.headers[key] for key in ("Content-Type", "Accept", "X-Request-ID") if key in self.headers}
                headers["Accept-Encoding"] = "identity"
                try:
                    with httpx.Client(trust_env=False, follow_redirects=False, timeout=120) as client:
                        response = client.request(self.command, backend + self.path, content=content, headers=headers)
                    raw = response.content
                    content_type = response.headers.get("content-type", "application/octet-stream")
                    if response.status_code == 200 and "application/json" in content_type:
                        data = localize_thumbnails(response.json(), previews, origin)
                        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
                    forwarded = {}
                    if "x-request-id" in response.headers:
                        forwarded["X-Request-ID"] = response.headers["x-request-id"]
                    self.respond(response.status_code, raw, content_type, extra_headers=forwarded)
                except Exception:
                    self.respond(502, b'{"error":{"code":"DEMO_PROXY_UNAVAILABLE","message":"Demo API proxy unavailable.","details":[]}}', "application/json")
                return
            if self.command not in {"GET", "HEAD"}:
                self.respond(405, b"Method not allowed", "text/plain")
                return
            try:
                member = static_member(dist, self.path)
            except FrontendError:
                member = None
            if member is None:
                self.respond(404, b"Not found", "text/plain")
                return
            content_type = {
                ".js": "text/javascript", ".mjs": "text/javascript",
                ".css": "text/css", ".html": "text/html; charset=utf-8",
            }.get(member.suffix, mimetypes.guess_type(member.name)[0] or "application/octet-stream")
            self.respond(200, member.read_bytes(), content_type)

        def do_GET(self):
            self.route()

        def do_HEAD(self):
            self.route()

        def do_POST(self):
            self.route()

    server = ThreadingHTTPServer(("127.0.0.1", config["ports"]["frontend"]), Handler)
    state_path = stage / ("frontend-attempt-" + uuid4().hex + ".json")
    state = {
        "status": "frontend_serving", "run_id": inputs["run_id"], "pid": os.getpid(),
        "parent_pid": os.getppid(), "controller_token": controller_token,
        "controller_stop_file": str(stop_file) if stop_file is not None else None,
        "origin": origin, "backend_origin": backend, "packaged_previews": len(previews),
        "frontend_build_sha256": digest(build_path),
        "presentation_mapping": "Only thumbnail_url is mapped to checked local previews; source_url/DB metadata are preserved.",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "frontend_verified": False, "demo_ready": False,
    }
    state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    print("Frontend serving:", origin, flush=True)
    print("API proxy:", backend, flush=True)
    print("Checked local previews:", len(previews), flush=True)
    print("Receipt:", state_path, flush=True)
    done = watch_stop_file(stop_file, server.shutdown)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        done.set()
        server.server_close()
        state.update(status="frontend_stopped", completed_at_utc=datetime.now(timezone.utc).isoformat())
        state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--build", action="store_true")
    modes.add_argument("--serve", action="store_true")
    parser.add_argument("--stop-file", type=Path)
    parser.add_argument("--controller-token")
    args = parser.parse_args()
    sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "backend"), str(ROOT)]
    try:
        import setup_real_demo as setup
        config = json.loads(args.config.read_text(encoding="utf-8-sig"), object_pairs_hook=setup.unique_object)
        if args.build:
            report = build_frontend(config)
            print("STATUS:", report["status"])
            print("Report:", report["receipt_path"])
            return 0 if report["status"] == "frontend_built" else 1
        serve_frontend(config, stop_file=args.stop_file, controller_token=args.controller_token)
        return 0
    except Exception as error:
        print("Frontend step failed:", str(error) if isinstance(error, FrontendError)
              else "Inspect the owned frontend files and service availability.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
