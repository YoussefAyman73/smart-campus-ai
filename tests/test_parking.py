"""Unit tests for the Smart Parking data loader and Greedy Optimization algorithm."""

import json
import unittest

from modules.navigation import load_campus_graph
from modules.parking import (
    ALGORITHM_NAME,
    ParkingLotManager,
    find_best_parking,
    greedy_select_parking,
    load_parking_data,
    reset_parking_manager,
)


def _make_spot(spot_id: str, spot_type: str = "standard", occupied: bool = False) -> dict:
    return {"id": spot_id, "type": spot_type, "occupied": occupied}


class TestGreedyParkingControlled(unittest.TestCase):
    """Test Greedy Optimization behavior on controlled synthetic datasets."""

    def _build_test_manager(self) -> ParkingLotManager:
        data = {
            "metadata": {"distance_unit": "meters"},
            "destinations": [
                {"id": "science_center", "name": "Science Center", "category": "Academic"},
                {"id": "library", "name": "Widener Library", "category": "Library"},
            ],
            "lots": [
                {
                    "id": "lot_close_busy",
                    "name": "Close Busy Lot",
                    "zone": "North",
                    "walking_distances": {"science_center": 80, "library": 300},
                    "spots": [
                        _make_spot("CB-1", "standard", True),
                        _make_spot("CB-2", "standard", True),
                        _make_spot("CB-3", "standard", True),
                        _make_spot("CB-4", "standard", False),
                        _make_spot("CB-5", "ev", True),
                    ],
                },
                {
                    "id": "lot_mid_open",
                    "name": "Mid Open Lot",
                    "zone": "Central",
                    "walking_distances": {"science_center": 160, "library": 150},
                    "spots": [
                        _make_spot("MO-1", "standard", True),
                        _make_spot("MO-2", "standard", False),
                        _make_spot("MO-3", "standard", False),
                        _make_spot("MO-4", "ev", False),
                        _make_spot("MO-5", "accessible", False),
                    ],
                },
                {
                    "id": "lot_far_empty",
                    "name": "Far Empty Lot",
                    "zone": "South",
                    "walking_distances": {"science_center": 500, "library": 450},
                    "spots": [
                        _make_spot("FE-1", "standard", False),
                        _make_spot("FE-2", "standard", False),
                        _make_spot("FE-3", "standard", False),
                        _make_spot("FE-4", "faculty", False),
                    ],
                },
            ],
        }
        return ParkingLotManager.from_dict(data)

    def test_optimal_greedy_selection_respects_preferences(self) -> None:
        manager = self._build_test_manager()

        # Under "nearest", 80m beats 160m and 500m even though lot_close_busy is 80% occupied
        nearest_res = greedy_select_parking(manager, "science_center", preference="nearest")
        self.assertTrue(nearest_res["found"])
        self.assertEqual(nearest_res["algorithm"], ALGORITHM_NAME)
        self.assertEqual(nearest_res["recommended_lot"]["id"], "lot_close_busy")
        self.assertEqual(nearest_res["assigned_spot"]["id"], "CB-4")
        self.assertEqual(len(nearest_res["ranked_alternatives"]), 2)
        # Ensure JSON serializable
        json.dumps(nearest_res)

        # Under "balanced", mid_open (160m, 20% occupied) beats close_busy (80m, 80% occupied)
        balanced_res = greedy_select_parking(manager, "science_center", preference="balanced")
        self.assertTrue(balanced_res["found"])
        self.assertEqual(balanced_res["recommended_lot"]["id"], "lot_mid_open")
        self.assertEqual(balanced_res["assigned_spot"]["id"], "MO-2")

        # Under "max_availability", far_empty (0% occupied, 500m) beats mid_open (20% occupied, 160m)
        avail_res = greedy_select_parking(manager, "science_center", preference="max_availability")
        self.assertTrue(avail_res["found"])
        self.assertEqual(avail_res["recommended_lot"]["id"], "lot_far_empty")
        self.assertEqual(avail_res["assigned_spot"]["id"], "FE-1")

    def test_fallback_to_next_best_lot_when_closest_fills_up(self) -> None:
        manager = self._build_test_manager()

        # Reserve the only remaining spot in lot_close_busy under "nearest"
        first = greedy_select_parking(
            manager, "science_center", preference="nearest", reserve=True
        )
        self.assertTrue(first["found"])
        self.assertTrue(first["reserved"])
        self.assertEqual(first["recommended_lot"]["id"], "lot_close_busy")
        self.assertEqual(first["assigned_spot"]["id"], "CB-4")
        self.assertEqual(first["available_spots"], 0)

        # Next search must automatically fall back to lot_mid_open
        second = greedy_select_parking(
            manager, "science_center", preference="nearest", reserve=False
        )
        self.assertTrue(second["found"])
        self.assertEqual(second["recommended_lot"]["id"], "lot_mid_open")
        self.assertEqual(second["assigned_spot"]["id"], "MO-2")
        self.assertEqual(len(second["ineligible_lots"]), 1)
        self.assertEqual(second["ineligible_lots"][0]["id"], "lot_close_busy")

    def test_spot_type_filtering_and_no_matching_spot_error(self) -> None:
        manager = self._build_test_manager()

        # Only lot_mid_open has an available EV spot
        ev_res = greedy_select_parking(manager, "science_center", spot_type="ev")
        self.assertTrue(ev_res["found"])
        self.assertEqual(ev_res["recommended_lot"]["id"], "lot_mid_open")
        self.assertEqual(ev_res["assigned_spot"]["id"], "MO-4")
        self.assertEqual(ev_res["assigned_spot"]["type"], "ev")

        # Occupy that EV spot and verify a clear failure message is returned
        toggle_res = manager.toggle_spot("lot_mid_open", action="occupy", spot_type="ev")
        self.assertTrue(toggle_res["success"])

        no_ev = greedy_select_parking(manager, "science_center", spot_type="ev")
        self.assertFalse(no_ev["found"])
        self.assertIsNone(no_ev["recommended_lot"])
        self.assertIsNone(no_ev["assigned_spot"])
        self.assertEqual(no_ev["available_spots"], 0)
        self.assertIsNotNone(no_ev["error"])
        self.assertIn("ev", no_ev["error"].lower())

    def test_all_lots_full_returns_clear_failure(self) -> None:
        manager = self._build_test_manager()
        for lot in manager.get_lots_summary():
            res = manager.toggle_spot(lot["id"], action="fill")
            self.assertTrue(res["success"])

        result = greedy_select_parking(manager, "science_center")
        self.assertFalse(result["found"])
        self.assertEqual(result["algorithm"], ALGORITHM_NAME)
        self.assertEqual(result["eligible_lots_count"], 0)
        self.assertEqual(len(result["ineligible_lots"]), 3)
        self.assertIsNotNone(result["error"])
        self.assertIn("full", result["error"].lower())

    def test_invalid_inputs_handled_cleanly(self) -> None:
        manager = self._build_test_manager()

        bad_dest = greedy_select_parking(manager, "nonexistent_building")
        self.assertFalse(bad_dest["found"])
        self.assertIn("Unknown campus destination", bad_dest["error"])

        empty_dest = greedy_select_parking(manager, "")
        self.assertFalse(empty_dest["found"])
        self.assertIn("valid campus destination", empty_dest["error"])

        bad_type = greedy_select_parking(manager, "science_center", spot_type="helicopter")
        self.assertFalse(bad_type["found"])
        self.assertIn("Invalid spot type", bad_type["error"])

        bad_pref = greedy_select_parking(manager, "science_center", preference="random")
        self.assertFalse(bad_pref["found"])
        self.assertIn("Invalid optimization preference", bad_pref["error"])

    def test_toggle_release_and_reset_adapt_recommendation(self) -> None:
        manager = self._build_test_manager()

        # Fill lot_mid_open, so balanced picks lot_far_empty (0.325) over lot_close_busy (0.332)
        manager.toggle_spot("lot_mid_open", action="fill")
        res_after_fill = greedy_select_parking(manager, "science_center", preference="balanced")
        self.assertTrue(res_after_fill["found"])
        self.assertEqual(res_after_fill["recommended_lot"]["id"], "lot_far_empty")

        # Release 2 occupied spots in lot_close_busy (occupancy drops from 80% to 40%),
        # making its balanced cost 0.192, so it overtakes lot_far_empty
        manager.toggle_spot("lot_close_busy", action="release")
        manager.toggle_spot("lot_close_busy", action="release")
        res_after_release = greedy_select_parking(manager, "science_center", preference="balanced")
        self.assertTrue(res_after_release["found"])
        self.assertEqual(res_after_release["recommended_lot"]["id"], "lot_close_busy")

        # Reset restores initial state, so lot_mid_open wins again
        manager.reset()
        res_after_reset = greedy_select_parking(manager, "science_center", preference="balanced")
        self.assertTrue(res_after_reset["found"])
        self.assertEqual(res_after_reset["recommended_lot"]["id"], "lot_mid_open")


class TestCampusParkingDataset(unittest.TestCase):
    """Test Smart Parking integration against the real data/parking.json dataset."""

    def setUp(self) -> None:
        reset_parking_manager()

    def test_dataset_aligns_with_campus_map_buildings(self) -> None:
        manager = load_parking_data()
        graph = load_campus_graph()

        map_building_ids = {loc["id"] for loc in graph.get_selectable_locations()}
        parking_dest_ids = {dest["id"] for dest in manager.get_destinations()}

        self.assertEqual(parking_dest_ids, map_building_ids)
        lots = manager.get_lots_summary()
        self.assertGreaterEqual(len(lots), 5)
        for lot in lots:
            self.assertGreater(lot["total_spots"], 0)
            self.assertGreaterEqual(lot["available_spots"], 0)
            self.assertLessEqual(lot["occupied_spots"], lot["total_spots"])

    def test_find_best_parking_for_campus_buildings(self) -> None:
        sci_res = find_best_parking("science_center", spot_type="any", preference="nearest")
        self.assertTrue(sci_res["found"])
        self.assertEqual(sci_res["recommended_lot"]["id"], "oxford_garage")

        river_res = find_best_parking("lowell_house", spot_type="ev", preference="balanced")
        self.assertTrue(river_res["found"])
        self.assertEqual(river_res["recommended_lot"]["id"], "memorial_river_lot")
        self.assertEqual(river_res["assigned_spot"]["type"], "ev")

        # radcliffe_west_lot has 0 EV spots, so requesting EV near radcliffe must pick another lot
        rad_ev = find_best_parking("radcliffe_institute", spot_type="ev", preference="nearest")
        self.assertTrue(rad_ev["found"])
        self.assertNotEqual(rad_ev["recommended_lot"]["id"], "radcliffe_west_lot")


if __name__ == "__main__":
    unittest.main()
