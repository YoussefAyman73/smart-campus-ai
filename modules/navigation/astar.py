"""A* search algorithm implementation for Smart Campus Navigation."""

from __future__ import annotations

import heapq
import math
from pathlib import Path
from typing import Any

from .graph import CampusGraph, DEFAULT_MAP_PATH, load_campus_graph

ALGORITHM_NAME = "A*"

_GRAPH_CACHE: dict[Path, CampusGraph] = {}


def euclidean_heuristic(
    node_a: dict[str, Any],
    node_b: dict[str, Any],
    meters_per_pixel: float = 1.0,
) -> float:
    """Compute the admissible Euclidean distance heuristic h(n) in graph distance units."""
    dx = node_a["x"] - node_b["x"]
    dy = node_a["y"] - node_b["y"]
    return math.hypot(dx, dy) * meters_per_pixel


def _build_error_result(
    message: str,
    start_id: str | None = None,
    goal_id: str | None = None,
    explored_nodes: list[str] | None = None,
) -> dict[str, Any]:
    explored = list(explored_nodes or [])
    return {
        "found": False,
        "algorithm": ALGORITHM_NAME,
        "start_id": start_id,
        "destination_id": goal_id,
        "path": [],
        "route": [],
        "segments": [],
        "total_distance": None,
        "distance_unit": "meters",
        "explored_nodes": explored,
        "explored_count": len(explored),
        "error": message,
    }


def _reconstruct_path(came_from: dict[str, str], current_id: str) -> list[str]:
    path = [current_id]
    while current_id in came_from:
        current_id = came_from[current_id]
        path.append(current_id)
    path.reverse()
    return path


def astar_search(graph: CampusGraph, start_id: str, goal_id: str) -> dict[str, Any]:
    """
    Find the optimal shortest path from start_id to goal_id using A* search.

    Uses f(n) = g(n) + h(n), where:
      - g(n) is the accumulated actual path cost from start_id to n.
      - h(n) is the admissible Euclidean distance from n to goal_id.
    """
    if not isinstance(start_id, str) or not graph.has_node(start_id):
        return _build_error_result(
            f"Invalid starting location: '{start_id}'.",
            start_id=start_id,
            goal_id=goal_id,
        )

    if not isinstance(goal_id, str) or not graph.has_node(goal_id):
        return _build_error_result(
            f"Invalid destination: '{goal_id}'.",
            start_id=start_id,
            goal_id=goal_id,
        )

    distance_unit = graph.metadata.get("distance_unit", "meters")

    if start_id == goal_id:
        node = dict(graph.get_node(start_id))
        return {
            "found": True,
            "algorithm": ALGORITHM_NAME,
            "start_id": start_id,
            "destination_id": goal_id,
            "path": [start_id],
            "route": [node],
            "segments": [],
            "total_distance": 0.0,
            "distance_unit": distance_unit,
            "explored_nodes": [start_id],
            "explored_count": 1,
            "error": None,
        }

    goal_node = graph.get_node(goal_id)
    start_node = graph.get_node(start_id)
    initial_h = euclidean_heuristic(start_node, goal_node, graph.meters_per_pixel)

    # Priority queue entries: (f_score, insertion_order, g_score, node_id)
    open_heap: list[tuple[float, int, float, str]] = []
    counter = 0
    heapq.heappush(open_heap, (initial_h, counter, 0.0, start_id))

    g_scores: dict[str, float] = {start_id: 0.0}
    came_from: dict[str, str] = {}
    closed_set: set[str] = set()
    explored_nodes: list[str] = []

    while open_heap:
        _, _, current_g, current_id = heapq.heappop(open_heap)

        if current_id in closed_set:
            continue

        closed_set.add(current_id)
        explored_nodes.append(current_id)

        if current_id == goal_id:
            path_ids = _reconstruct_path(came_from, goal_id)
            route_nodes = [dict(graph.get_node(nid)) for nid in path_ids]
            segments = []
            for u, v in zip(path_ids, path_ids[1:]):
                weight = graph.get_edge_weight(u, v)
                segments.append({
                    "from": u,
                    "to": v,
                    "weight": round(float(weight), 2) if weight is not None else 0.0,
                })

            return {
                "found": True,
                "algorithm": ALGORITHM_NAME,
                "start_id": start_id,
                "destination_id": goal_id,
                "path": path_ids,
                "route": route_nodes,
                "segments": segments,
                "total_distance": round(current_g, 2),
                "distance_unit": distance_unit,
                "explored_nodes": explored_nodes,
                "explored_count": len(explored_nodes),
                "error": None,
            }

        for neighbor_id, edge_weight in graph.neighbors(current_id):
            if neighbor_id in closed_set:
                continue

            tentative_g = current_g + edge_weight
            if tentative_g < g_scores.get(neighbor_id, math.inf):
                came_from[neighbor_id] = current_id
                g_scores[neighbor_id] = tentative_g
                h_score = euclidean_heuristic(
                    graph.get_node(neighbor_id),
                    goal_node,
                    graph.meters_per_pixel,
                )
                f_score = tentative_g + h_score
                counter += 1
                heapq.heappush(open_heap, (f_score, counter, tentative_g, neighbor_id))

    start_name = start_node["name"]
    goal_name = goal_node["name"]
    return _build_error_result(
        f"No route found between '{start_name}' and '{goal_name}'.",
        start_id=start_id,
        goal_id=goal_id,
        explored_nodes=explored_nodes,
    )


def find_route(
    start_id: str,
    destination_id: str,
    map_path: str | Path | None = None,
) -> dict[str, Any]:
    """
    Public integration entry point for Campus Navigation.

    Accepts a starting location ID and destination ID, loads the campus graph,
    runs A* search, and returns a JSON-serializable result dictionary.
    """
    resolved_path = Path(map_path or DEFAULT_MAP_PATH).resolve()
    graph = _GRAPH_CACHE.get(resolved_path)
    if graph is None:
        graph = load_campus_graph(resolved_path)
        _GRAPH_CACHE[resolved_path] = graph
    return astar_search(graph, start_id, destination_id)
