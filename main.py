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
from modules.parking import find_best_parking, get_parking_manager, reset_parking_manager
from modules.scheduling import get_scheduling_store, reset_scheduling_store, solve_schedule

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"


def get_navigation_route(start_id: str, destination_id: str) -> dict[str, Any]:
    """Backend integration helper that delegates to the Navigation A* module."""
    return find_route(start_id, destination_id)


def get_parking_recommendation(
    destination_id: str,
    spot_type: str = "any",
    preference: str = "balanced",
    reserve: bool = False,
) -> dict[str, Any]:
    """Backend integration helper that delegates to the Smart Parking Greedy module."""
    return find_best_parking(
        destination_id=destination_id,
        spot_type=spot_type,
        preference=preference,
        reserve=reserve,
    )


def get_classroom_schedule(
    courses: list[dict[str, Any]] | None = None,
    classrooms: list[dict[str, Any]] | None = None,
    time_slots: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Backend integration helper that delegates to the Classroom Scheduling CSP module."""
    return solve_schedule(
        courses=courses,
        classrooms=classrooms,
        time_slots=time_slots,
    )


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

    def _read_json_body(self) -> dict[str, Any] | None:
        """Read and decode a JSON object request body, returning None on malformed input."""
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(content_length)
            payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
        except (ValueError, json.JSONDecodeError):
            self._send_json(
                {"found": False, "error": "Invalid JSON request body."},
                status=HTTPStatus.BAD_REQUEST,
            )
            return None

        if not isinstance(payload, dict):
            self._send_json(
                {"found": False, "error": "JSON request body must be an object."},
                status=HTTPStatus.BAD_REQUEST,
            )
            return None

        return payload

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

        if parsed.path == "/api/parking/lots":
            manager = get_parking_manager()
            self._send_json({
                "metadata": manager.metadata,
                "destinations": manager.get_destinations(),
                "lots": manager.get_lots_summary(),
            })
            return

        if parsed.path == "/api/scheduling/data":
            store = get_scheduling_store()
            self._send_json(store.get_data_summary())
            return

        self._serve_static_file(parsed.path)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)

        if parsed.path == "/api/navigate":
            payload = self._read_json_body()
            if payload is None:
                return

            start_id = payload.get("start", "")
            destination_id = payload.get("destination", "")
            result = get_navigation_route(start_id, destination_id)
            status = HTTPStatus.OK if result["found"] else HTTPStatus.BAD_REQUEST
            self._send_json(result, status=status)
            return

        if parsed.path == "/api/parking/find":
            payload = self._read_json_body()
            if payload is None:
                return

            destination_id = payload.get("destination", payload.get("destination_id", ""))
            spot_type = payload.get("spot_type", "any")
            preference = payload.get("preference", "balanced")
            reserve = bool(payload.get("reserve", False))

            result = get_parking_recommendation(
                destination_id=destination_id,
                spot_type=spot_type,
                preference=preference,
                reserve=reserve,
            )
            is_input_error = not result["found"] and result["evaluated_lots_count"] == 0
            status = HTTPStatus.BAD_REQUEST if is_input_error else HTTPStatus.OK
            self._send_json(result, status=status)
            return

        if parsed.path == "/api/parking/toggle":
            payload = self._read_json_body()
            if payload is None:
                return

            manager = get_parking_manager()
            lot_id = str(payload.get("lot_id", "")).strip()
            action = str(payload.get("action", "occupy")).strip().lower()
            spot_type = str(payload.get("spot_type", "any")).strip().lower()
            spot_id = payload.get("spot_id")

            if action == "reserve" and spot_id:
                result = manager.reserve_spot(lot_id, str(spot_id))
            else:
                result = manager.toggle_spot(
                    lot_id=lot_id,
                    action=action,
                    spot_type=spot_type,
                    spot_id=str(spot_id) if spot_id is not None else None,
                )

            result["lots"] = manager.get_lots_summary()
            status = HTTPStatus.OK if result.get("success") else HTTPStatus.BAD_REQUEST
            self._send_json(result, status=status)
            return

        if parsed.path == "/api/parking/reset":
            manager = reset_parking_manager()
            self._send_json({
                "success": True,
                "lots": manager.get_lots_summary(),
            })
            return

        if parsed.path == "/api/scheduling/solve":
            payload = self._read_json_body()
            if payload is None:
                return

            result = get_classroom_schedule(
                courses=payload.get("courses"),
                classrooms=payload.get("classrooms"),
                time_slots=payload.get("time_slots"),
            )
            self._send_json(result, status=HTTPStatus.OK)
            return

        if parsed.path == "/api/scheduling/courses":
            payload = self._read_json_body()
            if payload is None:
                return

            store = get_scheduling_store()
            action = str(payload.get("action", "add")).strip().lower()
            try:
                if action == "delete":
                    res = store.remove_course(str(payload.get("code", "")))
                elif action in ("add", "update"):
                    course_obj = payload.get("course", payload)
                    res = store.add_or_update_course(course_obj)
                else:
                    res = {"success": False, "error": f"Unsupported action: '{action}'."}
            except ValueError as exc:
                res = {"success": False, "error": str(exc)}

            res["data"] = store.get_data_summary()
            status = HTTPStatus.OK if res.get("success") else HTTPStatus.BAD_REQUEST
            self._send_json(res, status=status)
            return

        if parsed.path == "/api/scheduling/reset":
            store = reset_scheduling_store()
            self._send_json({
                "success": True,
                "data": store.get_data_summary(),
            })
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
