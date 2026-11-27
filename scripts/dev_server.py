"""Local development server that mirrors the Vercel layout.

    python scripts/dev_server.py        # http://localhost:8000

Serves ``public/`` as static files and routes ``/api/validate`` and
``/api/checks`` to the same functions the Vercel handlers call.
"""

import json
import os
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from lea_validator.api import handle_validate, list_checks  # noqa: E402


class DevHandler(SimpleHTTPRequestHandler):
    def _json(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.startswith("/api/checks"):
            return self._json(*list_checks())
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/validate"):
            length = int(self.headers.get("Content-Length") or 0)
            return self._json(*handle_validate(self.rfile.read(length)))
        self._json(404, {"error": "Not found"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    handler = partial(DevHandler, directory=os.path.join(ROOT, "public"))
    print(f"Serving on http://localhost:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever()
