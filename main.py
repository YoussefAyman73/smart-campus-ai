"""Smart Campus AI - Main Application Server & Module Integration Entry Point."""

from __future__ import annotations

import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from modules.navigation import find_route, load_campus_graph

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"


def get_navigation_route(start_id: str, destination_id: str) -> dict[str, Any]:
    """Backend integration helper that delegates to the Navigation A* module."""
    return find_route(start_id, destination_id)


class SmartCampusRequestHandler(BaseHTTPRequestHandler):
    """HTTP handler serving the shared frontend and module JSON APIs."""

    server_version = "SmartCampusAI/1.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Keep terminal output clean during demos
        return

    def _send_json(self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _serve_static_file(self, rel_path: str) -> None:
        clean_path = rel_path.lstrip("/") or "index.html"
        target = (FRONTEND_DIR / clean_path).resolve()

        # Prevent directory traversal outside frontend/
        if FRONTEND_DIR not in target.parents and target != FRONTEND_DIR:
            self.send_error(HTTPStatus.FORBIDDEN, "Access denied")
            return

        if not target.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return

        content_type, _ = mimetypes.guess_type(str(target))
        if content_type is None:
            content_type = "application/octet-stream"

        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)

        if parsed.path == "/api/locations":
            graph = load_campus_graph()
            self._send_json({
                "metadata": graph.metadata,
                "locations": graph.get_selectable_locations(),
                "nodes": list(graph.nodes.values()),
            })
            return

        if parsed.path == "/api/navigate":
            params = parse_qs(parsed.query)
            start_id = params.get("start", [""])[0]
            destination_id = params.get("destination", [""])[0]
            result = get_navigation_route(start_id, destination_id)
            status = HTTPStatus.OK if result["found"] else HTTPStatus.BAD_REQUEST
            self._send_json(result, status=status)
            return

        self._serve_static_file(parsed.path)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)

        if parsed.path == "/api/navigate":
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
                raw_body = self.rfile.read(content_length)
                payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
            except (ValueError, json.JSONDecodeError):
                self._send_json(
                    {"found": False, "error": "Invalid JSON request body."},
                    status=HTTPStatus.BAD_REQUEST,
                )
                return

            start_id = payload.get("start", "")
            destination_id = payload.get("destination", "")
            result = get_navigation_route(start_id, destination_id)
            status = HTTPStatus.OK if result["found"] else HTTPStatus.BAD_REQUEST
            self._send_json(result, status=status)
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Endpoint not found")


def run_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Start the Smart Campus AI web server."""
    server = ThreadingHTTPServer((host, port), SmartCampusRequestHandler)
    print(f"Smart Campus AI running at http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Smart Campus AI server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
