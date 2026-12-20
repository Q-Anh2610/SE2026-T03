"""Serve the offline, independent annotation workspace for Issue #205."""

import argparse
from contextlib import closing, contextmanager
import csv
from datetime import datetime, timezone
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO, StringIO
import json
import mimetypes
import re
from pathlib import Path
import sqlite3
from urllib.parse import parse_qs, urlsplit
import webbrowser
from zipfile import ZIP_DEFLATED, ZipFile

from scripts.audit_issue205_label_coverage import (
    CANDIDATE_IDS_SHA256, ROOT, SNAPSHOT, ZIP_SHA256, csv_rows, load_snapshot,
)
from scripts.prepare_issue205_inputs import PLAN, QUERIES, group_queries, seeded_key


REVIEWERS = {
    "khue": ("Đoàn Thị Minh Khuê", "Doan Thi Minh Khue", 8205),
    "huyen": ("Trịnh Thị Thu Huyền", "Trinh Thi Thu Huyen", 8206),
}
NOTES = (
    "Đối tượng hoặc công dụng trong ảnh không phù hợp với truy vấn.",
    "Asset cùng loại hoặc cùng công dụng chính. Ít nhất một đặc điểm yêu cầu còn thiếu hoặc chưa thấy rõ.",
    "Đối tượng và các đặc điểm yêu cầu đều thấy rõ trên asset.",
)
LABEL_FIELDS = (
    "query_id", "asset_id", "annotator", "relevance", "evidence_note", "annotated_at_utc",
)
UI = ROOT / "data/benchmark/issue205/labeler"
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/labeler.css": ("labeler.css", "text/css; charset=utf-8"),
    "/labeler.js": ("labeler.js", "text/javascript; charset=utf-8"),
}


class LabelConflict(Exception):
    """The reviewer's saved state changed since the browser last read it."""


class LabelSession:
    def __init__(self, bundle, work_dir, reviewer):
        self.bundle = bundle
        self.reviewer = reviewer
        self.display_name, self.annotator, _ = REVIEWERS[reviewer]
        assets, self.previews = load_snapshot(bundle)
        plan = json.loads(PLAN.read_text(encoding="utf-8"))
        query_bytes = QUERIES.read_bytes().replace(b"\r\n", b"\n")
        groups = group_queries(csv_rows(query_bytes), plan["seed"], plan["split"])
        self.groups = {}
        for group_id, rows in groups.items():
            by_language = {row["language"]: row for row in rows}
            self.groups[group_id] = {
                "id": group_id,
                "split": rows[0]["split"],
                "en": by_language["en"]["query_text"],
                "vi": by_language["vi"]["query_text"],
                "query_ids": [by_language[language]["query_id"] for language in ("en", "vi")],
            }
        self.asset_order = sorted(assets, key=lambda asset_id: seeded_key(plan["seed"], asset_id))
        self.assets = {
            asset_id: {"id": asset_id, "name": assets[asset_id]["name"] or ""}
            for asset_id in self.asset_order
        }
        self.identity = {
            "schema": "issue205-independent-labels-v1",
            "snapshot": SNAPSHOT,
            "bundle_sha256": ZIP_SHA256,
            "candidate_ids_sha256": CANDIDATE_IDS_SHA256,
            "queries_sha256": sha256(query_bytes).hexdigest(),
            "annotator": self.annotator,
        }
        work_dir.mkdir(parents=True, exist_ok=True)
        self.path = work_dir / f"labels-issue205-{reviewer}.sqlite3"
        with self.connect() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS session (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    identity TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS decisions (
                    group_id TEXT PRIMARY KEY,
                    decision TEXT NOT NULL CHECK (decision IN ('equivalent','revise'))
                );
                CREATE TABLE IF NOT EXISTS labels (
                    group_id TEXT NOT NULL,
                    asset_id TEXT NOT NULL,
                    relevance INTEGER NOT NULL CHECK (relevance BETWEEN 0 AND 2),
                    evidence_note TEXT NOT NULL,
                    annotated_at_utc TEXT NOT NULL,
                    PRIMARY KEY (group_id, asset_id)
                );
            """)
            encoded = json.dumps(self.identity, sort_keys=True)
            connection.execute("INSERT OR IGNORE INTO session VALUES (1, ?)", (encoded,))
            if connection.execute("SELECT identity FROM session WHERE id = 1").fetchone()[0] != encoded:
                raise ValueError("Thư mục đã có nhãn cho phiên bản đầu vào khác. Hãy dùng thư mục mới.")

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as connection:
            connection.row_factory = sqlite3.Row
            with connection:
                yield connection

    def progress(self, connection):
        rows = connection.execute("""
            SELECT group_id, decision, COUNT(asset_id) AS count
            FROM decisions LEFT JOIN labels USING (group_id)
            GROUP BY group_id, decision
        """)
        return {row["group_id"]: {"decision": row["decision"], "count": row["count"]} for row in rows}

    def overview(self):
        with self.connect() as connection:
            return {
                "reviewer": self.display_name,
                "session_key": f"{self.reviewer}-{self.identity['queries_sha256']}",
                "snapshot": SNAPSHOT,
                "groups": list(self.groups.values()),
                "assets": list(self.assets.values()),
                "progress": self.progress(connection),
            }

    def group_state(self, group_id):
        if group_id not in self.groups:
            raise ValueError("Không tìm thấy nhóm query.")
        with self.connect() as connection:
            connection.execute("BEGIN")
            labels = connection.execute("SELECT * FROM labels WHERE group_id = ?", (group_id,))
            return {"labels": {row["asset_id"]: dict(row) for row in labels}, "progress": self.progress(connection)}

    def decide_group(self, group_id, decision):
        if group_id not in self.groups or decision not in ("equivalent", "revise"):
            raise ValueError("Lựa chọn đối chiếu câu hỏi không hợp lệ.")
        with self.connect() as connection:
            connection.execute("""
                INSERT INTO decisions (group_id, decision) VALUES (?, ?)
                ON CONFLICT(group_id) DO UPDATE SET decision = excluded.decision
            """, (group_id, decision))
            return {"progress": self.progress(connection)}

    def judge(self, group_id, asset_id, relevance, extra_note, previous_time):
        if group_id not in self.groups or asset_id not in self.assets:
            raise ValueError("Cặp query và asset không hợp lệ.")
        if relevance is not None and (type(relevance) is not int or relevance not in range(3)):
            raise ValueError("Điểm phải là 0, 1 hoặc 2.")
        if not isinstance(extra_note, str) or len(extra_note) > 400:
            raise ValueError("Ghi chú bổ sung tối đa 400 ký tự.")
        pair = (group_id, asset_id)
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            consent = connection.execute("SELECT decision FROM decisions WHERE group_id = ?", (group_id,)).fetchone()
            if not consent or consent["decision"] != "equivalent":
                raise LabelConflict("Hãy xác nhận hai câu cùng ý trước khi chấm.")
            prior = connection.execute("""
                SELECT annotated_at_utc FROM labels WHERE group_id = ? AND asset_id = ?
            """, pair).fetchone()
            if previous_time != (prior["annotated_at_utc"] if prior else None):
                raise LabelConflict("Mục này vừa được sửa ở cửa sổ khác. Đã tải lại điểm đã lưu.")
            if relevance is None:
                connection.execute("DELETE FROM labels WHERE group_id = ? AND asset_id = ?", pair)
            else:
                note = NOTES[relevance]
                if extra_note.strip():
                    note += " " + extra_note.strip()
                timestamp = datetime.now(timezone.utc).isoformat(timespec="microseconds")
                connection.execute("""
                    INSERT INTO labels VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(group_id, asset_id) DO UPDATE SET
                        relevance = excluded.relevance,
                        evidence_note = excluded.evidence_note,
                        annotated_at_utc = excluded.annotated_at_utc
                """, (*pair, relevance, note, timestamp))
            saved = connection.execute("SELECT * FROM labels WHERE group_id = ? AND asset_id = ?", pair).fetchone()
            return {"label": dict(saved) if saved else None, "progress": self.progress(connection)}

    def preview(self, asset_id):
        item = self.previews.get(asset_id)
        if not item:
            raise FileNotFoundError("Không tìm thấy ảnh.")
        filename = item["preview_path"]
        media_type = mimetypes.guess_type(filename)[0]
        if media_type not in {"image/jpeg", "image/png", "image/webp"}:
            raise ValueError("Định dạng preview không được hỗ trợ.")
        with ZipFile(self.bundle) as archive:
            content = archive.read(f"{SNAPSHOT}/{filename}")
        if sha256(content).hexdigest() != item["sha256"]:
            raise ValueError("Checksum preview sai. Hãy mở lại gói #199 đúng bản.")
        return content, media_type

    def export(self):
        text = StringIO(newline="")
        writer = csv.DictWriter(text, LABEL_FIELDS, lineterminator="\n")
        writer.writeheader()
        with self.connect() as connection:
            connection.execute("BEGIN")
            progress = self.progress(connection)
            rows = connection.execute("""
                SELECT * FROM labels JOIN decisions USING (group_id)
                WHERE decision = 'equivalent' ORDER BY group_id, asset_id
            """)
            count = 0
            for row in rows:
                count += 1
                for query_id in self.groups[row["group_id"]]["query_ids"]:
                    writer.writerow({
                        "query_id": query_id, "asset_id": row["asset_id"],
                        "annotator": self.annotator, "relevance": row["relevance"],
                        "evidence_note": row["evidence_note"], "annotated_at_utc": row["annotated_at_utc"],
                    })
        csv_bytes = text.getvalue().encode("utf-8-sig")
        receipt = {
            **self.identity, "exported_at_utc": datetime.now(timezone.utc).isoformat(),
            "intent_asset_pairs": count, "query_asset_rows": count * 2,
            "total_intent_asset_pairs": len(self.groups) * len(self.assets),
            "progress": progress, "csv_sha256": sha256(csv_bytes).hexdigest(),
        }
        result = BytesIO()
        with ZipFile(result, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr(f"labels_{self.reviewer}.csv", csv_bytes)
            archive.writestr(f"receipt_{self.reviewer}.json", json.dumps(receipt, ensure_ascii=False, indent=2))
        return result.getvalue()

    def save_export(self):
        directory = self.path.parent / "exports"
        directory.mkdir(exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        filename = f"issue205-labels-{self.reviewer}-{stamp}.zip"
        path = directory / filename
        content = self.export()
        staging = path.with_suffix(".tmp")
        with staging.open("xb") as stream:
            stream.write(content)
        staging.rename(path)
        return {"filename": filename, "path": str(path), "download": f"/export/{filename}"}

    def saved_export(self, filename):
        if not re.fullmatch(rf"issue205-labels-{self.reviewer}-[0-9]{{8}}T[0-9]{{12}}Z\.zip", filename):
            raise FileNotFoundError("Không tìm thấy bản xuất.")
        return (self.path.parent / "exports" / filename).read_bytes()


class LabelHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # The browser shows errors and receipts; keep the local console quiet while labeling.
        pass

    def send_bytes(self, content, media_type, *, status=200, attachment=None, cache=False):
        self.send_response(status)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "private, max-age=3600" if cache else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        if attachment:
            self.send_header("Content-Disposition", f'attachment; filename="{attachment}"')
        self.end_headers()
        try:
            self.wfile.write(content)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def send_json(self, value, status=200):
        self.send_bytes(json.dumps(value, ensure_ascii=False).encode("utf-8"),
                        "application/json; charset=utf-8", status=status)

    def local_request(self):
        host = f"127.0.0.1:{self.server.server_port}"
        return self.headers.get("Host") == host

    def do_GET(self):
        if not self.local_request():
            self.send_json({"error": "Mở công cụ bằng địa chỉ loopback từ launcher."}, 403)
            return
        route = urlsplit(self.path)
        session = self.server.session
        try:
            if route.path in STATIC_FILES:
                filename, media_type = STATIC_FILES[route.path]
                self.send_bytes((UI / filename).read_bytes(), media_type)
            elif route.path == "/api/session":
                self.send_json(session.overview())
            elif route.path == "/api/group":
                self.send_json(session.group_state(parse_qs(route.query).get("id", [""])[0]))
            elif route.path.startswith("/preview/"):
                content, media_type = session.preview(route.path.removeprefix("/preview/"))
                self.send_bytes(content, media_type, cache=True)
            elif route.path.startswith("/export/"):
                filename = route.path.removeprefix("/export/")
                self.send_bytes(session.saved_export(filename), "application/zip", attachment=filename)
            else:
                self.send_json({"error": "Không tìm thấy trang."}, 404)
        except FileNotFoundError:
            self.send_json({"error": "Không tìm thấy ảnh hoặc tệp tại máy này."}, 404)
        except ValueError as error:
            self.send_json({"error": str(error)}, 400)
        except (OSError, sqlite3.Error):
            self.send_json({"error": "Không đọc được dữ liệu đang lưu trên máy."}, 500)

    def do_POST(self):
        if not self.local_request() or self.headers.get("Origin") != f"http://127.0.0.1:{self.server.server_port}":
            self.send_json({"error": "Chỉ nhận thao tác từ trang chấm nhãn đang mở."}, 403)
            return
        session = self.server.session
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 8192 or self.headers.get_content_type() != "application/json":
                raise ValueError("Yêu cầu chấm không hợp lệ.")
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict):
                raise ValueError("Yêu cầu chấm không hợp lệ.")
            if self.path == "/api/export":
                self.send_json(session.save_export())
            elif self.path == "/api/decision":
                self.send_json(session.decide_group(payload.get("group"), payload.get("decision")))
            elif self.path == "/api/judgment":
                self.send_json(session.judge(
                    payload.get("group"), payload.get("asset"), payload["score"],
                    payload.get("note", ""), payload.get("previous_time"),
                ))
            else:
                self.send_json({"error": "Không tìm thấy thao tác."}, 404)
        except LabelConflict as error:
            self.send_json({"error": str(error)}, 409)
        except (TypeError, KeyError, ValueError):
            self.send_json({"error": "Không lưu được. Kiểm tra lại lựa chọn hoặc ghi chú."}, 400)
        except (OSError, sqlite3.Error):
            self.send_json({"error": "Không ghi được vào thư mục tiến độ. Hãy thử lại."}, 500)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--reviewer", required=True, choices=REVIEWERS)
    parser.add_argument("--port", type=int)
    parser.add_argument("--open", action="store_true", help="Open the annotation workspace in the browser")
    args = parser.parse_args()
    session = LabelSession(args.bundle, args.work_dir, args.reviewer)
    port = args.port if args.port is not None else REVIEWERS[args.reviewer][2]
    with ThreadingHTTPServer(("127.0.0.1", port), LabelHandler) as server:
        server.session = session
        url = f"http://127.0.0.1:{server.server_port}/"
        print(url, flush=True)
        if args.open:
            webbrowser.open(url)
        server.serve_forever()


if __name__ == "__main__":
    main()
