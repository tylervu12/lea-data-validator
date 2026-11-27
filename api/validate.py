"""Vercel serverless function: POST /api/validate.

Thin HTTP wrapper; all logic lives in lea_validator.api so it is unit-tested.
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lea_validator.api import MAX_BODY_BYTES, handle_validate  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def _send(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY_BYTES:
            self._send(413, {"error": "File is larger than 4 MB. Split it by school and validate each part."})
            return
        status, payload = handle_validate(self.rfile.read(length))
        self._send(status, payload)

    def do_GET(self):
        self._send(405, {"error": "Use POST with a JSON body."})
