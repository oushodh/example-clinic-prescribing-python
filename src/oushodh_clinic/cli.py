"""clinic serve: the prescribing page and its three routes."""

import json
import logging
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from oushodh import Oushodh

from . import routes
from .db import connect
from .page import PAGE

DEFAULT_BASE_URL = "https://api.oushodh.dev"


def make_client():
    """The key comes from OUSHODH_API_KEY and stays on the server. The page calls /search here."""
    return Oushodh(base_url=os.environ.get("OUSHODH_BASE_URL") or DEFAULT_BASE_URL, timeout=10.0)


def dispatch(db, client, method, target, body=None):
    """Return (status, body). A str body is HTML, anything else is JSON."""
    url = urlparse(target)
    parts = [unquote(p) for p in url.path.strip("/").split("/")]
    if method == "GET" and parts == [""]:
        return 200, PAGE
    if method == "GET" and parts == ["search"]:
        return routes.search(client, parse_qs(url.query).get("q", [""])[0])
    if method == "POST" and parts == ["prescriptions"]:
        return routes.create_prescription(db, body)
    if method == "GET" and len(parts) == 2 and parts[0] == "prescriptions":
        return routes.get_prescription(db, parts[1])
    return 404, {"error": "not found"}


def make_handler(db_path, client):
    class Handler(BaseHTTPRequestHandler):
        def handle_any(self, method):
            body = None
            if method == "POST":
                try:
                    body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"null")
                except ValueError:
                    body = None
            db = connect(db_path)
            try:
                status, out = dispatch(db, client, method, self.path, body)
            finally:
                db.close()
            html = isinstance(out, str)
            data = (out if html else json.dumps(out)).encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8" if html else "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self.handle_any("GET")

        def do_POST(self):
            self.handle_any("POST")

        def log_message(self, fmt, *args):
            logging.getLogger("clinic").info(fmt, *args)

    return Handler


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] != ["serve"]:
        print("usage: clinic serve", file=sys.stderr)
        return 2
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    port = int(os.environ.get("PORT") or 8080)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(os.environ.get("CLINIC_DB") or "clinic.db", make_client()))
    print(f"Clinic listening on http://127.0.0.1:{port}")
    server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
