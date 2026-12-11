"""Unit tests for the Campus Navigation graph and A* search algorithm."""

import math
import unittest

from modules.navigation import (
    CampusGraph,
    astar_search,
    euclidean_heuristic,
    find_route,
    load_campus_graph,
)


class TestAStarSmallGraphs(unittest.TestCase):
    """Test A* optimality and edge cases on small controlled graphs."""

    def _build_known_optimal_graph(self) -> CampusGraph:
        """
        Small graph where the direct-looking path A -> B -> D (cost 10 + 10 = 20)
        is more expensive than A -> C -> D (cost 4 + 5 = 9).
        """
        g = CampusGraph(meters_per_pixel=1.0)
        g.add_node("A", "Start A", 0, 0)
        g.add_node("B", "Upper B", 5, 1)
        g.add_node("C", "Lower C", 2, -2)
        g.add_node("D", "Goal D", 8, 0)
        g.add_node("Z", "Isolated Z", 50, 50)

        g.add_edge("A", "B", 10.0)
        g.add_edge("B", "D", 10.0)
        g.add_edge("A", "C", 4.0)
        g.add_edge("C", "D", 5.0)
        return g

    def test_known_optimal_path_and_cost(self) -> None:
        graph = self._build_known_optimal_graph()
        result = astar_search(graph, "A", "D")

        self.assertTrue(result["found"])
        self.assertEqual(result["algorithm"], "A*")
        self.assertEqual(result["path"], ["A", "C", "D"])
        self.assertEqual(result["total_distance"], 9.0)
        self.assertIsNone(result["error"])
        self.assertIn("A", result["explored_nodes"])
        self.assertIn("D", result["explored_nodes"])

    def test_unreachable_destination(self) -> None:
        graph = self._build_known_optimal_graph()
        result = astar_search(graph, "A", "Z")

        self.assertFalse(result["found"])
        self.assertEqual(result["algorithm"], "A*")
        self.assertEqual(result["path"], [])
        self.assertEqual(result["route"], [])
        self.assertIsNone(result["total_distance"])
        self.assertIsNotNone(result["error"])
        self.assertIn("No route found", result["error"])

    def test_invalid_start_location(self) -> None:
        graph = self._build_known_optimal_graph()
        result = astar_search(graph, "UNKNOWN_START", "D")

        self.assertFalse(result["found"])
        self.assertEqual(result["algorithm"], "A*")
        self.assertIsNotNone(result["error"])
        self.assertIn("Invalid starting location", result["error"])

    def test_invalid_destination_location(self) -> None:
        graph = self._build_known_optimal_graph()
        result = astar_search(graph, "A", "UNKNOWN_GOAL")

        self.assertFalse(result["found"])
        self.assertEqual(result["algorithm"], "A*")
        self.assertIsNotNone(result["error"])
        self.assertIn("Invalid destination", result["error"])

    def test_identical_start_and_destination(self) -> None:
        graph = self._build_known_optimal_graph()
        result = astar_search(graph, "A", "A")

        self.assertTrue(result["found"])
        self.assertEqual(result["algorithm"], "A*")
        self.assertEqual(result["path"], ["A"])
        self.assertEqual(result["total_distance"], 0.0)
        self.assertEqual(result["explored_nodes"], ["A"])
        self.assertIsNone(result["error"])

    def test_negative_edge_weight_rejected(self) -> None:
        graph = CampusGraph()
        graph.add_node("A", "A", 0, 0)
        graph.add_node("B", "B", 3, 4)
        with self.assertRaises(ValueError):
            graph.add_edge("A", "B", -5.0)


class TestCampusMapNavigation(unittest.TestCase):
    """Test A* navigation on the actual Smart Campus map dataset."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.graph = load_campus_graph()

    def test_heuristic_admissibility_across_all_edges(self) -> None:
        """Every edge weight must be >= scaled Euclidean distance so h(n) never overestimates."""
        for node_id, neighbors in self.graph.adjacency.items():
            node_u = self.graph.get_node(node_id)
            for neighbor_id, weight in neighbors:
                node_v = self.graph.get_node(neighbor_id)
                euclid = euclidean_heuristic(
                    node_u, node_v, self.graph.meters_per_pixel
                )
                self.assertGreaterEqual(
                    weight + 1e-9,
                    euclid,
                    f"Edge ({node_id}, {neighbor_id}) weight {weight} < Euclidean {euclid:.2f}",
                )

    def test_valid_campus_route_follows_edges_and_matches_sum(self) -> None:
        result = find_route("science_center", "lowell_house")

        self.assertTrue(result["found"])
        self.assertEqual(result["algorithm"], "A*")
        self.assertIsNone(result["error"])

        path = result["path"]
        self.assertEqual(path[0], "science_center")
        self.assertEqual(path[-1], "lowell_house")
        self.assertGreater(len(path), 2)

        # Verify every step is an existing edge and sum matches total_distance
        edge_sum = 0.0
        for u, v in zip(path, path[1:]):
            weight = self.graph.get_edge_weight(u, v)
            self.assertIsNotNone(weight, f"Missing edge in route: {u} -> {v}")
            edge_sum += weight

        self.assertAlmostEqual(result["total_distance"], round(edge_sum, 2), places=2)

    def test_long_cross_campus_route(self) -> None:
        result = find_route("seas_engineering", "weld_boathouse")

        self.assertTrue(result["found"])
        path = result["path"]
        edge_sum = sum(
            self.graph.get_edge_weight(u, v) for u, v in zip(path, path[1:])
        )
        self.assertAlmostEqual(result["total_distance"], round(edge_sum, 2), places=2)

    def test_all_selectable_buildings_are_connected(self) -> None:
        locations = self.graph.get_selectable_locations()
        self.assertGreaterEqual(len(locations), 25)
        origin = locations[0]["id"]
        for loc in locations[1:]:
            res = astar_search(self.graph, origin, loc["id"])
            self.assertTrue(
                res["found"],
                f"Expected {loc['id']} to be reachable from {origin}",
            )


if __name__ == "__main__":
    unittest.main()
