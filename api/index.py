"""Vercel Python serverless function entrypoint for Smart Campus AI."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from main import SmartCampusRequestHandler  # noqa: E402


class handler(SmartCampusRequestHandler):  # noqa: N801
    """Vercel-compatible BaseHTTPRequestHandler delegating to SmartCampusRequestHandler."""

    def _normalize_vercel_path(self) -> None:
        if self.path == "/api/index.py" or self.path == "/api/index":
            self.path = "/"
        elif self.path.startswith("/frontend/"):
            self.path = self.path[len("/frontend"):]

    def do_GET(self) -> None:  # noqa: N802
        self._normalize_vercel_path()
        super().do_GET()

    def do_POST(self) -> None:  # noqa: N802
        self._normalize_vercel_path()
        super().do_POST()
