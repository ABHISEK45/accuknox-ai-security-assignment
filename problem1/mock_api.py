"""A tiny local REST API so the scripts can be run and tested offline.

Endpoints:
    GET /books     -> list of books   (title, author, publication_year)
    GET /students  -> list of students (id, name, score)

Run:  python problem1/mock_api.py            (serves on http://127.0.0.1:8000)
"""

from __future__ import annotations

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"
ROUTES = {"/books": "books.json", "/students": "students.json"}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802 (name required by BaseHTTPRequestHandler)
        path = self.path.split("?", 1)[0]
        if path not in ROUTES:
            self._send(404, {"error": "not found"})
            return
        data = json.loads((DATA_DIR / ROUTES[path]).read_text(encoding="utf-8"))
        self._send(200, data)

    def _send(self, status: int, payload) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # keep the console quiet
        pass


def start_in_background(port: int = 0) -> tuple[ThreadingHTTPServer, str]:
    """Start the server on a free port; returns (server, base_url). Used by tests."""
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Mock API on http://127.0.0.1:{args.port}  (Ctrl+C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
