"""Vercel Python serverless function entrypoint for Smart Campus AI."""

from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from main import SmartCampusRequestHandler  # noqa: E402


class handler(SmartCampusRequestHandler):  # noqa: N801
    """Vercel-compatible BaseHTTPRequestHandler delegating to SmartCampusRequestHandler."""

    def _normalize_vercel_path(self) -> None:
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query, keep_blank_values=True)

        if "__vercel_path" in params:
            target_path = params.pop("__vercel_path")[0]
            remaining_query = urlencode(params, doseq=True)
            self.path = f"{target_path}?{remaining_query}" if remaining_query else target_path
        elif parsed.path in ("/api/index.py", "/api/index"):
            self.path = "/"
        elif parsed.path.startswith("/frontend/"):
            rest = parsed.path[len("/frontend"):]
            self.path = f"{rest}?{parsed.query}" if parsed.query else rest

    def do_GET(self) -> None:  # noqa: N802
        self._normalize_vercel_path()
        super().do_GET()

    def do_POST(self) -> None:  # noqa: N802
        self._normalize_vercel_path()
        super().do_POST()
