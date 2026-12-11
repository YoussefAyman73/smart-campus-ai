"""Weighted graph representation for the Smart Campus road network."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULT_MAP_PATH = Path(__file__).resolve().parents[2] / "data" / "campus_map.json"


class CampusGraph:
    """Weighted undirected/directed graph using an adjacency-list representation."""

    def __init__(self, meters_per_pixel: float = 1.0, metadata: dict[str, Any] | None = None) -> None:
        if meters_per_pixel <= 0:
            raise ValueError("meters_per_pixel must be positive.")
        self.meters_per_pixel = float(meters_per_pixel)
        self.metadata: dict[str, Any] = dict(metadata or {})
        self.nodes: dict[str, dict[str, Any]] = {}
        self.adjacency: dict[str, list[tuple[str, float]]] = {}

    def add_node(
        self,
        node_id: str,
        name: str,
        x: float,
        y: float,
        node_type: str = "building",
        category: str = "General",
    ) -> None:
        """Add a node (intersection, gate, or building) to the graph."""
        if not node_id or not isinstance(node_id, str):
            raise ValueError("node_id must be a non-empty string.")
        self.nodes[node_id] = {
            "id": node_id,
            "name": name,
            "x": float(x),
            "y": float(y),
            "type": node_type,
            "category": category,
        }
        self.adjacency.setdefault(node_id, [])

    def add_edge(
        self,
        from_id: str,
        to_id: str,
        weight: float,
        bidirectional: bool = True,
    ) -> None:
        """Add a non-negative weighted edge between two existing nodes."""
        if from_id not in self.nodes:
            raise KeyError(f"Unknown source node: {from_id}")
        if to_id not in self.nodes:
            raise KeyError(f"Unknown target node: {to_id}")
        if weight < 0:
            raise ValueError(f"Edge weight must be non-negative, got {weight}.")

        weight_val = float(weight)
        self._append_neighbor(from_id, to_id, weight_val)
        if bidirectional and from_id != to_id:
            self._append_neighbor(to_id, from_id, weight_val)

    def _append_neighbor(self, u: str, v: str, weight: float) -> None:
        neighbors = self.adjacency[u]
        for idx, (existing_v, _) in enumerate(neighbors):
            if existing_v == v:
                neighbors[idx] = (v, weight)
                return
        neighbors.append((v, weight))

    def has_node(self, node_id: str) -> bool:
        """Return True if node_id exists in the graph."""
        return node_id in self.nodes

    def get_node(self, node_id: str) -> dict[str, Any]:
        """Return the node dictionary for node_id."""
        if node_id not in self.nodes:
            raise KeyError(f"Unknown node: {node_id}")
        return self.nodes[node_id]

    def neighbors(self, node_id: str) -> list[tuple[str, float]]:
        """Return list of (neighbor_id, weight) pairs for node_id."""
        if node_id not in self.adjacency:
            raise KeyError(f"Unknown node: {node_id}")
        return list(self.adjacency[node_id])

    def get_edge_weight(self, from_id: str, to_id: str) -> float | None:
        """Return the weight of the edge (from_id, to_id), or None if not connected."""
        if from_id not in self.adjacency:
            return None
        for neighbor_id, weight in self.adjacency[from_id]:
            if neighbor_id == to_id:
                return weight
        return None

    def get_selectable_locations(self) -> list[dict[str, Any]]:
        """Return building/landmark nodes sorted alphabetically by name for UI selection."""
        locations = [
            dict(node)
            for node in self.nodes.values()
            if node.get("type") != "intersection"
        ]
        locations.sort(key=lambda item: item["name"].lower())
        return locations

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CampusGraph":
        """Construct a CampusGraph from a parsed JSON dictionary."""
        metadata = data.get("metadata", {})
        scale = float(metadata.get("meters_per_pixel", 1.0))
        graph = cls(meters_per_pixel=scale, metadata=metadata)

        for node in data.get("nodes", []):
            graph.add_node(
                node_id=node["id"],
                name=node["name"],
                x=node["x"],
                y=node["y"],
                node_type=node.get("type", "building"),
                category=node.get("category", "General"),
            )

        for edge in data.get("edges", []):
            graph.add_edge(
                from_id=edge["from"],
                to_id=edge["to"],
                weight=edge["weight"],
                bidirectional=edge.get("bidirectional", True),
            )

        return graph

    @classmethod
    def from_json_file(cls, path: str | Path = DEFAULT_MAP_PATH) -> "CampusGraph":
        """Load a CampusGraph from a JSON file."""
        file_path = Path(path)
        with file_path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        return cls.from_dict(data)


def load_campus_graph(map_path: str | Path | None = None) -> CampusGraph:
    """Convenience loader for the campus map JSON."""
    return CampusGraph.from_json_file(map_path or DEFAULT_MAP_PATH)
