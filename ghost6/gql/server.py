"""Minimal stdlib HTTP server for the Ghost6 GraphQL API (no new web framework dependency).

    GHOST6_GRAPHQL_TOKENS_FILE=/etc/ghost6/tokens.json python -m ghost6 serve --port 8080

POST /graphql  {"query": ..., "variables": ...} or a JSON list (batch). Bearer token required.
GET  /healthz  liveness (no data)
GET  /schema.graphql  the SDL (public: it contains no data)

Bind to localhost by default. Put it behind TLS (Render terminates TLS) before exposing it.
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ghost6.gql.api import execute_request, sdl

MAX_BODY = 1_000_000


class Handler(BaseHTTPRequestHandler):
    server_version = "ghost6-graphql/1"

    def _send(self, code, payload, ctype="application/json"):
        body = payload if isinstance(payload, bytes) else json.dumps(payload, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        if self.path == "/healthz":
            return self._send(200, {"ok": True})
        if self.path == "/schema.graphql":
            return self._send(200, sdl().encode(), "text/plain; charset=utf-8")
        return self._send(404, {"errors": [{"message": "not found", "extensions": {"code": "NOT_FOUND"}}]})

    def do_POST(self):  # noqa: N802
        if self.path != "/graphql":
            return self._send(404, {"errors": [{"message": "not found", "extensions": {"code": "NOT_FOUND"}}]})
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > MAX_BODY:
            return self._send(413, {"errors": [{"message": "body missing or too large", "extensions": {"code": "BAD_USER_INPUT"}}]})
        try:
            payload = json.loads(self.rfile.read(n))
        except json.JSONDecodeError:
            return self._send(400, {"errors": [{"message": "invalid JSON", "extensions": {"code": "BAD_USER_INPUT"}}]})
        res = execute_request(payload, authorization=self.headers.get("Authorization"))
        first = res[0] if isinstance(res, list) and res else res
        code = 200
        if isinstance(first, dict) and first.get("errors") and "data" not in first:
            c = first["errors"][0]["extensions"]["code"]
            code = {"UNAUTHENTICATED": 401, "FORBIDDEN": 403, "RATE_LIMITED": 429}.get(c, 400)
        return self._send(code, res)

    def log_message(self, fmt, *args):  # no request bodies or headers in logs
        pass


def serve(host="127.0.0.1", port=8080):
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.serve_forever()
    return httpd
