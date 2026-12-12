"""Provider: the user service, in three versions. PROVIDER_VERSION picks the response shape."""

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

SHAPES = {
    "v1": lambda: {"id": 7, "name": "Ada"},
    # v2 "cleans up" the field name: the provider's own tests still pass, billing breaks
    "v2": lambda: {"id": 7, "full_name": "Ada"},
    # v3 adds the new field and keeps the old one until every consumer has moved (expand, then contract)
    "v3": lambda: {"id": 7, "name": "Ada", "full_name": "Ada"},
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        body = json.dumps(SHAPES[os.environ["PROVIDER_VERSION"]]()).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:  # provider-state setup endpoint; this provider needs no setup
        self.send_response(200)
        self.end_headers()

    def log_message(self, *_: object) -> None:
        pass


def serve(port: int) -> HTTPServer:
    return HTTPServer(("127.0.0.1", port), Handler)
