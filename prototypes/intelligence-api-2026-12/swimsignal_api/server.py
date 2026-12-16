"""Run the intelligence API prototype on this machine only.

    python3 -m swimsignal_api.server            # from prototypes/intelligence-api-2026-12/
    python3 -m swimsignal_api.server --port 8813 --data ../../tests/fixtures/smoke/data \\
        --history fixtures/issued-sample.jsonl

It binds to 127.0.0.1 and refuses any other address, so nothing is published. It reads files and writes none.
Open http://127.0.0.1:8813/docs/ for the developer documentation, /openapi.json for the specification.
"""

from __future__ import annotations

import argparse
import ipaddress
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from . import access, adapter
from .app import App, dumps

HERE = Path(__file__).resolve().parent.parent
DEFAULT_DATA = adapter.REPO / "tests" / "fixtures" / "smoke" / "data"
DEFAULT_HISTORY = HERE / "fixtures" / "issued-sample.jsonl"
STATIC = {"/openapi.json": HERE / "openapi.json"}


def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        server_version = "swimsignal-api-prototype"

        def _send(self, status, ctype, body: bytes, head=False, extra=None):
            self.send_response(status)
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Type", f"{ctype}; charset=utf-8" if ctype.startswith(("application", "text")) else ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Robots-Tag", "noindex")
            self.end_headers()
            if not head:
                self.wfile.write(body)

        def do_GET(self, head=False):
            u = urlsplit(self.path)
            if u.path in ("/", "/docs"):
                self.send_response(302)
                self.send_header("Location", "/docs/")
                self.end_headers()
                return
            if u.path in STATIC or u.path.startswith(("/docs/", "/examples/")):
                f = STATIC.get(u.path) or (HERE / ("docs-site" if u.path.startswith("/docs/") else "examples")
                                           / u.path.split("/", 2)[2] if u.path.count("/") >= 2 else None)
                if u.path.endswith("/docs/"):
                    f = HERE / "docs-site" / "index.html"
                if f is None or not f.resolve().is_relative_to(HERE) or not f.is_file():
                    return self._send(404, "text/plain", b"not found", head)
                ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
                return self._send(200, ctype, f.read_bytes(), head)
            status, ctype, body, extra = app.respond("GET", u.path, u.query, dict(self.headers.items()),
                                                     client=self.client_address[0])
            self._send(status, ctype, dumps(body), head, extra)

        def do_HEAD(self):
            self.do_GET(head=True)

        def _refuse(self):
            self._send(405, "application/problem+json",
                       dumps({"title": "Method not allowed", "status": 405, "detail": "The API is read-only."}))

        do_POST = do_PUT = do_PATCH = do_DELETE = _refuse

        def log_message(self, fmt, *args):
            pass

    return Handler


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8813)
    ap.add_argument("--data", type=Path, default=DEFAULT_DATA, help="a site build's data/ folder")
    ap.add_argument("--history", type=Path, default=DEFAULT_HISTORY,
                    help="issued-forecast history: a .jsonl file or a folder of issued-YYYY-MM.parquet files")
    ap.add_argument("--clock", choices=("snapshot", "wall"), default="snapshot",
                    help="ages measured from the data's own generated_at (snapshot) or from now (wall)")
    a = ap.parse_args(argv)
    if not ipaddress.ip_address(a.host).is_loopback:
        raise SystemExit("This prototype only binds to a loopback address; nothing is published.")
    app = App(adapter.Store(a.data, a.history if a.history and a.history.exists() else None), clock=a.clock,
              limiter=access.Limiter())
    srv = ThreadingHTTPServer((a.host, a.port), make_handler(app))
    print(f"SwimSignal intelligence API prototype on http://{a.host}:{a.port}/docs/  (Ctrl-C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
