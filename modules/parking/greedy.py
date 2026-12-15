"""Greedy search and optimization algorithm for Smart Campus Parking."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .loader import (
    DEFAULT_PARKING_PATH,
    ParkingLotManager,
    get_parking_manager,
    summarize_lot_spots,
)

ALGORITHM_NAME = "Greedy Optimization"

VALID_SPOT_TYPES: tuple[str, ...] = ("any", "standard", "ev", "accessible", "faculty")
ANY_SPOT_ASSIGNMENT_ORDER: tuple[str, ...] = ("standard", "ev", "accessible", "faculty")

# Objective weights: cost = w_distance * (walking_distance_m / 1000.0) + w_occupancy * occupancy_rate
PREFERENCE_WEIGHTS: dict[str, tuple[float, float]] = {
    "balanced": (0.65, 0.35),
    "nearest": (0.90, 0.10),
    "max_availability": (0.20, 0.80),
}
VALID_PREFERENCES: tuple[str, ...] = tuple(PREFERENCE_WEIGHTS.keys())
DISTANCE_SCALE_METERS = 1000.0


def _build_error_result(
    message: str,
    destination_id: str | None = None,
    destination_name: str | None = None,
    spot_type: str = "any",
    preference: str = "balanced",
    evaluated_lots_count: int = 0,
    ineligible_lots: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "found": False,
        "algorithm": ALGORITHM_NAME,
        "destination_id": destination_id,
        "destination_name": destination_name,
        "spot_type": spot_type,
        "preference": preference,
        "reserved": False,
        "recommended_lot": None,
        "assigned_spot": None,
        "available_spots": 0,
        "cost": None,
        "score": None,
        "score_breakdown": None,
        "ranked_alternatives": [],
        "evaluated_lots_count": evaluated_lots_count,
        "eligible_lots_count": 0,
        "ineligible_lots": list(ineligible_lots or []),
        "error": message,
    }


def _select_candidate_spot(
    spots: list[dict[str, Any]],
    spot_type: str,
) -> tuple[dict[str, Any] | None, int]:
    """
    Pick the best unoccupied spot matching spot_type and count matching available spots.

    When spot_type is 'any', standard spots are prioritized before specialty spots
    (EV, accessible, faculty) so specialty spots remain free for drivers who need them.
    """
    if spot_type != "any":
        matching = [
            spot for spot in spots
            if not spot["occupied"] and spot["type"] == spot_type
        ]
        return (matching[0] if matching else None), len(matching)

    available = [spot for spot in spots if not spot["occupied"]]
    if not available:
        return None, 0

    priority = {stype: idx for idx, stype in enumerate(ANY_SPOT_ASSIGNMENT_ORDER)}
    best = min(
        available,
        key=lambda spot: (priority.get(spot["type"], len(priority)), spot["id"]),
    )
    return best, len(available)


def compute_lot_cost(
    walking_distance: float,
    occupancy_rate: float,
    preference: str = "balanced",
) -> dict[str, Any]:
    """
    Evaluate the greedy objective function for a single parking lot.

    Lower cost is better; score maps cost onto an intuitive 0-100 scale (higher is better).
    """
    if preference not in PREFERENCE_WEIGHTS:
        raise ValueError(
            f"Invalid preference '{preference}'. Choose from: {', '.join(VALID_PREFERENCES)}."
        )

    w_distance, w_occupancy = PREFERENCE_WEIGHTS[preference]
    distance_component = w_distance * (float(walking_distance) / DISTANCE_SCALE_METERS)
    occupancy_component = w_occupancy * float(occupancy_rate)
    total_cost = distance_component + occupancy_component
    score = max(0.0, (1.0 - total_cost) * 100.0)

    return {
        "cost": round(total_cost, 4),
        "score": round(score, 2),
        "breakdown": {
            "walking_distance_m": round(float(walking_distance), 2),
            "distance_component": round(distance_component, 4),
            "occupancy_rate": round(float(occupancy_rate), 4),
            "occupancy_component": round(occupancy_component, 4),
            "weights": {
                "distance": w_distance,
                "occupancy": w_occupancy,
            },
        },
    }


def _format_lot_entry(
    lot: dict[str, Any],
    walking_distance: float,
    matching_available: int,
    distance_unit: str,
) -> dict[str, Any]:
    stats = summarize_lot_spots(lot["spots"])
    return {
        "id": lot["id"],
        "name": lot["name"],
        "zone": lot.get("zone", "Campus"),
        "nearest_node_id": lot.get("nearest_node_id"),
        "nearest_building_name": lot.get("nearest_building_name"),
        "covered": bool(lot.get("covered", False)),
        "hourly_rate": float(lot.get("hourly_rate", 0.0)),
        "walking_distance": round(float(walking_distance), 2),
        "distance_unit": distance_unit,
        "total_spots": stats["total_spots"],
        "occupied_spots": stats["occupied_spots"],
        "available_spots": stats["available_spots"],
        "matching_available_spots": matching_available,
        "occupancy_rate": stats["occupancy_rate"],
        "spot_types": stats["spot_types"],
    }


def greedy_select_parking(
    manager: ParkingLotManager,
    destination_id: str,
    spot_type: str = "any",
    preference: str = "balanced",
    reserve: bool = False,
) -> dict[str, Any]:
    """
    Select the optimal available parking lot and spot for a destination using Greedy Optimization.

    Steps:
      1. Validate destination, spot_type, and preference inputs.
      2. Filter out full lots and lots without an available matching spot.
      3. Score each eligible lot via compute_lot_cost and greedily select the minimum-cost lot.
      4. Optionally reserve the assigned spot in memory and return ranked alternatives.
    """
    normalized_type = str(spot_type or "any").strip().lower()
    normalized_pref = str(preference or "balanced").strip().lower()

    if not isinstance(destination_id, str) or not destination_id.strip():
        return _build_error_result(
            "Please provide a valid campus destination.",
            destination_id=destination_id,
            spot_type=normalized_type,
            preference=normalized_pref,
        )

    dest_key = destination_id.strip()
    if not manager.has_destination(dest_key):
        return _build_error_result(
            f"Unknown campus destination: '{destination_id}'.",
            destination_id=destination_id,
            spot_type=normalized_type,
            preference=normalized_pref,
        )

    if normalized_type not in VALID_SPOT_TYPES:
        return _build_error_result(
            f"Invalid spot type '{spot_type}'. Valid types: {', '.join(VALID_SPOT_TYPES)}.",
            destination_id=dest_key,
            destination_name=manager.get_destination(dest_key)["name"],
            spot_type=normalized_type,
            preference=normalized_pref,
        )

    if normalized_pref not in VALID_PREFERENCES:
        return _build_error_result(
            f"Invalid optimization preference '{preference}'. Valid options: {', '.join(VALID_PREFERENCES)}.",
            destination_id=dest_key,
            destination_name=manager.get_destination(dest_key)["name"],
            spot_type=normalized_type,
            preference=normalized_pref,
        )

    dest_info = manager.get_destination(dest_key)
    distance_unit = manager.metadata.get("distance_unit", "meters")

    with manager.lock:
        lots = manager.snapshot_lots()
        eligible: list[dict[str, Any]] = []
        ineligible: list[dict[str, Any]] = []

        for lot in lots:
            stats = summarize_lot_spots(lot["spots"])
            walking_distance = lot["walking_distances"].get(dest_key)

            if walking_distance is None:
                ineligible.append({
                    "id": lot["id"],
                    "name": lot["name"],
                    "reason": f"No walking route configured to {dest_info['name']}.",
                })
                continue

            if stats["available_spots"] == 0:
                ineligible.append({
                    "id": lot["id"],
                    "name": lot["name"],
                    "reason": "Lot is completely full (0 spots available).",
                })
                continue

            candidate_spot, matching_count = _select_candidate_spot(lot["spots"], normalized_type)
            if candidate_spot is None or matching_count == 0:
                ineligible.append({
                    "id": lot["id"],
                    "name": lot["name"],
                    "reason": f"No available '{normalized_type}' spots.",
                })
                continue

            eval_result = compute_lot_cost(
                walking_distance=walking_distance,
                occupancy_rate=stats["occupancy_rate"],
                preference=normalized_pref,
            )

            eligible.append({
                "lot": lot,
                "walking_distance": walking_distance,
                "candidate_spot": candidate_spot,
                "matching_count": matching_count,
                "cost": eval_result["cost"],
                "score": eval_result["score"],
                "breakdown": eval_result["breakdown"],
            })

        if not eligible:
            spot_label = "parking" if normalized_type == "any" else f"{normalized_type} parking"
            return _build_error_result(
                f"All campus parking lots are currently full or have no available {spot_label} spots.",
                destination_id=dest_key,
                destination_name=dest_info["name"],
                spot_type=normalized_type,
                preference=normalized_pref,
                evaluated_lots_count=len(lots),
                ineligible_lots=ineligible,
            )

        # Greedy selection: choose the eligible lot with minimum objective cost
        eligible.sort(
            key=lambda item: (
                item["cost"],
                -item["matching_count"],
                item["walking_distance"],
                item["lot"]["id"],
            )
        )

        best = eligible[0]
        best_lot = best["lot"]
        best_spot = best["candidate_spot"]
        is_reserved = False

        if reserve:
            reservation = manager.reserve_spot(best_lot["id"], best_spot["id"])
            if reservation["success"]:
                is_reserved = True
                best_lot = manager.get_lot(best_lot["id"]) or best_lot
                _, best_matching_after = _select_candidate_spot(best_lot["spots"], normalized_type)
            else:
                best_matching_after = best["matching_count"]
        else:
            best_matching_after = best["matching_count"]

        recommended_entry = _format_lot_entry(
            lot=best_lot,
            walking_distance=best["walking_distance"],
            matching_available=best_matching_after,
            distance_unit=distance_unit,
        )

        alternatives: list[dict[str, Any]] = []
        for rank, item in enumerate(eligible[1:], start=2):
            alt_entry = _format_lot_entry(
                lot=item["lot"],
                walking_distance=item["walking_distance"],
                matching_available=item["matching_count"],
                distance_unit=distance_unit,
            )
            alt_entry.update({
                "rank": rank,
                "candidate_spot_id": item["candidate_spot"]["id"],
                "candidate_spot_type": item["candidate_spot"]["type"],
                "cost": item["cost"],
                "score": item["score"],
                "score_breakdown": item["breakdown"],
            })
            alternatives.append(alt_entry)

        return {
            "found": True,
            "algorithm": ALGORITHM_NAME,
            "destination_id": dest_key,
            "destination_name": dest_info["name"],
            "spot_type": normalized_type,
            "preference": normalized_pref,
            "reserved": is_reserved,
            "recommended_lot": recommended_entry,
            "assigned_spot": {
                "id": best_spot["id"],
                "type": best_spot["type"],
                "lot_id": best_lot["id"],
                "lot_name": best_lot["name"],
                "reserved": is_reserved,
            },
            "available_spots": best_matching_after,
            "cost": best["cost"],
            "score": best["score"],
            "score_breakdown": best["breakdown"],
            "ranked_alternatives": alternatives,
            "evaluated_lots_count": len(lots),
            "eligible_lots_count": len(eligible),
            "ineligible_lots": ineligible,
            "error": None,
        }


def find_best_parking(
    destination_id: str,
    spot_type: str = "any",
    preference: str = "balanced",
    reserve: bool = False,
    parking_path: str | Path | None = None,
) -> dict[str, Any]:
    """
    Public integration entry point for Smart Parking.

    Loads/reuses the in-memory ParkingLotManager, runs Greedy Optimization,
    and returns a JSON-serializable recommendation dictionary.
    """
    manager = get_parking_manager(parking_path or DEFAULT_PARKING_PATH)
    return greedy_select_parking(
        manager=manager,
        destination_id=destination_id,
        spot_type=spot_type,
        preference=preference,
        reserve=reserve,
    )
