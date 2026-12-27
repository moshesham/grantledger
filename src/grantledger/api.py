"""HTTP API + search UI. Stdlib server by default; FastAPI if installed.

    grantledger serve --db grantledger.db --port 8000
    GET /                 search UI
    GET /api/stats
    GET /api/search?q=baltimore&funders_only=1&state=MD&sort=grants_paid
"""
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
from .store import Store
from .search import search

WEB_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "web")

def make_handler(db_path):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass
        def _json(self, obj):
            body = json.dumps(obj).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def do_GET(self):
            u = urlparse(self.path)
            qs = {k: v[0] for k, v in parse_qs(u.query).items()}
            store = Store(db_path)
            if u.path == "/api/stats":
                return self._json(store.stats())
            if u.path == "/api/search":
                min_amt = qs.get("min_amount")
                return self._json(search(
                    store, q=qs.get("q", ""),
                    funders_only=qs.get("funders_only", "1") == "1",
                    state=qs.get("state") or None,
                    min_amount_cents=int(float(min_amt) * 100) if min_amt else None,
                    sort=qs.get("sort", "grants_paid")))
            if u.path in ("/", "/index.html"):
                page = os.path.join(WEB_DIR, "index.html")
                if os.path.exists(page):
                    body = open(page, "rb").read()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    return self.wfile.write(body)
            self.send_response(404); self.end_headers()
    return Handler

def serve(db_path="grantledger.db", port=8000):
    server = HTTPServer(("127.0.0.1", port), make_handler(db_path))
    print(f"GrantLedger on http://127.0.0.1:{port}")
    server.serve_forever()
