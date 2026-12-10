#!/usr/bin/env python3
"""Run:  python3 server.py [--port 8000] [--db devsync.db] [--reset]
Pure standard library - no packages to install."""
import argparse
import json
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

from devsync import api, db
from devsync.feedback import purge_expired_comments
from devsync.seed import seed

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


def make_handler(db_path):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, payload=None, ctype="application/json; charset=utf-8"):
            body = b"" if payload is None else (payload if isinstance(payload, bytes)
                                                else json.dumps(payload, ensure_ascii=False).encode("utf-8"))
            self.send_response(status)
            if status != 204:
                self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _api(self, method):
            parts = urlsplit(self.path)
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n) if n else None
            status, obj = api.handle(db_path, method, parts.path, dict(parse_qsl(parts.query)),
                                     dict(self.headers), body)
            self._send(status, obj)

        def _static(self):
            path = urlsplit(self.path).path
            rel = "index.html" if path in ("/", "") else path.lstrip("/")
            full = os.path.normpath(os.path.join(STATIC, rel))
            if not full.startswith(STATIC) or not os.path.isfile(full):
                return self._send(404, {"error": "not found"})
            with open(full, "rb") as f:
                self._send(200, f.read(), mimetypes.guess_type(full)[0] or "application/octet-stream")

        def do_GET(self):
            self._api("GET") if self.path.startswith("/api/") else self._static()

        def do_POST(self): self._api("POST")
        def do_PUT(self): self._api("PUT")
        def do_DELETE(self): self._api("DELETE")

        def log_message(self, fmt, *args):
            sys.stderr.write("%s %s\n" % (self.command, self.path))
    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--db", default="devsync.db")
    ap.add_argument("--reset", action="store_true", help="delete the database and re-seed demo data")
    a = ap.parse_args()
    if a.reset and os.path.exists(a.db):
        os.remove(a.db)
    fresh = not os.path.exists(a.db)
    db.init(a.db)
    conn = db.connect(a.db)
    if fresh:
        seed(conn)
    purge_expired_comments(conn)  # 12-month retention
    conn.commit()
    conn.close()
    print("DevSync running on http://127.0.0.1:%d" % a.port)
    ThreadingHTTPServer(("0.0.0.0", a.port), make_handler(a.db)).serve_forever()


if __name__ == "__main__":
    main()
