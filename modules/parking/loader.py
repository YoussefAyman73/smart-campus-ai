"""Data loading and in-memory lot state management for Smart Parking."""

from __future__ import annotations

import copy
import json
import threading
from pathlib import Path
from typing import Any

DEFAULT_PARKING_PATH = Path(__file__).resolve().parents[2] / "data" / "parking.json"
SPOT_TYPES: tuple[str, ...] = ("standard", "ev", "accessible", "faculty")

_MANAGER_LOCK = threading.RLock()
_MANAGER_CACHE: dict[Path, "ParkingLotManager"] = {}


def summarize_lot_spots(spots: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute aggregate occupancy counts and per-type breakdown for a lot's spots."""
    by_type: dict[str, dict[str, int]] = {
        spot_type: {"total": 0, "occupied": 0, "available": 0}
        for spot_type in SPOT_TYPES
    }
    total = 0
    occupied = 0

    for spot in spots:
        stype = str(spot["type"]).lower()
        if stype not in by_type:
            by_type[stype] = {"total": 0, "occupied": 0, "available": 0}
        is_occupied = bool(spot.get("occupied", False))
        total += 1
        by_type[stype]["total"] += 1
        if is_occupied:
            occupied += 1
            by_type[stype]["occupied"] += 1
        else:
            by_type[stype]["available"] += 1

    available = total - occupied
    occupancy_rate = round(occupied / total, 4) if total > 0 else 1.0
    return {
        "total_spots": total,
        "occupied_spots": occupied,
        "available_spots": available,
        "occupancy_rate": occupancy_rate,
        "spot_types": by_type,
    }


def _build_lot_summary(lot: dict[str, Any]) -> dict[str, Any]:
    """Return a JSON-serializable summary view of a parking lot without mutating internal state."""
    stats = summarize_lot_spots(lot["spots"])
    return {
        "id": lot["id"],
        "name": lot["name"],
        "zone": lot.get("zone", "Campus"),
        "nearest_node_id": lot.get("nearest_node_id"),
        "nearest_building_name": lot.get("nearest_building_name"),
        "covered": bool(lot.get("covered", False)),
        "hourly_rate": float(lot.get("hourly_rate", 0.0)),
        "total_spots": stats["total_spots"],
        "occupied_spots": stats["occupied_spots"],
        "available_spots": stats["available_spots"],
        "occupancy_rate": stats["occupancy_rate"],
        "spot_types": stats["spot_types"],
    }


class ParkingLotManager:
    """Thread-safe repository and in-memory demo simulator for campus parking lots."""

    def __init__(
        self,
        lots: list[dict[str, Any]],
        destinations: list[dict[str, Any]] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self.metadata: dict[str, Any] = copy.deepcopy(metadata or {})

        normalized_lots = self._normalize_lots(lots)
        self._initial_lots = copy.deepcopy(normalized_lots)
        self._lots: dict[str, dict[str, Any]] = {
            lot["id"]: copy.deepcopy(lot) for lot in normalized_lots
        }
        self._lot_order: list[str] = [lot["id"] for lot in normalized_lots]

        resolved_destinations = self._normalize_destinations(destinations, normalized_lots)
        self._destinations: dict[str, dict[str, Any]] = {
            dest["id"]: dict(dest) for dest in resolved_destinations
        }
        self._destination_order: list[str] = [dest["id"] for dest in resolved_destinations]

    @staticmethod
    def _normalize_lots(lots: list[dict[str, Any]]) -> list[dict[str, Any]]:
        normalized: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for raw_lot in lots:
            lot_id = str(raw_lot["id"]).strip()
            if not lot_id or lot_id in seen_ids:
                raise ValueError(f"Duplicate or empty parking lot id: '{lot_id}'.")
            seen_ids.add(lot_id)

            spots: list[dict[str, Any]] = []
            seen_spots: set[str] = set()
            for raw_spot in raw_lot.get("spots", []):
                spot_id = str(raw_spot["id"]).strip()
                if not spot_id or spot_id in seen_spots:
                    raise ValueError(f"Duplicate or empty spot id '{spot_id}' in lot '{lot_id}'.")
                seen_spots.add(spot_id)
                spots.append({
                    "id": spot_id,
                    "type": str(raw_spot["type"]).strip().lower(),
                    "occupied": bool(raw_spot.get("occupied", False)),
                })

            distances = {
                str(dest_id): float(dist)
                for dest_id, dist in raw_lot.get("walking_distances", {}).items()
            }
            for dest_id, dist in distances.items():
                if dist < 0:
                    raise ValueError(
                        f"Negative walking distance ({dist}) for lot '{lot_id}' -> '{dest_id}'."
                    )

            normalized.append({
                "id": lot_id,
                "name": str(raw_lot["name"]),
                "zone": str(raw_lot.get("zone", "Campus")),
                "nearest_node_id": raw_lot.get("nearest_node_id"),
                "nearest_building_name": raw_lot.get("nearest_building_name"),
                "covered": bool(raw_lot.get("covered", False)),
                "hourly_rate": float(raw_lot.get("hourly_rate", 0.0)),
                "walking_distances": distances,
                "spots": spots,
            })
        return normalized

    @staticmethod
    def _normalize_destinations(
        destinations: list[dict[str, Any]] | None,
        lots: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        if destinations is not None:
            items = [
                {
                    "id": str(d["id"]),
                    "name": str(d.get("name", d["id"])),
                    "category": str(d.get("category", "General")),
                }
                for d in destinations
            ]
        else:
            seen: set[str] = set()
            items = []
            for lot in lots:
                for dest_id in lot["walking_distances"]:
                    if dest_id not in seen:
                        seen.add(dest_id)
                        items.append({"id": dest_id, "name": dest_id, "category": "General"})
        items.sort(key=lambda item: item["name"].lower())
        return items

    @property
    def lock(self) -> threading.RLock:
        """Return the internal re-entrant lock for atomic compound operations."""
        return self._lock

    def get_destinations(self) -> list[dict[str, Any]]:
        """Return selectable campus destinations sorted alphabetically by name."""
        with self._lock:
            return [dict(self._destinations[did]) for did in self._destination_order]

    def has_destination(self, destination_id: str) -> bool:
        """Return True if destination_id is a recognized campus destination."""
        with self._lock:
            return isinstance(destination_id, str) and destination_id in self._destinations

    def get_destination(self, destination_id: str) -> dict[str, Any] | None:
        """Return destination metadata dictionary or None if unknown."""
        with self._lock:
            dest = self._destinations.get(destination_id)
            return dict(dest) if dest is not None else None

    def get_lots_summary(self) -> list[dict[str, Any]]:
        """Return summary statistics for every parking lot in display order."""
        with self._lock:
            return [_build_lot_summary(self._lots[lid]) for lid in self._lot_order]

    def get_lot(self, lot_id: str) -> dict[str, Any] | None:
        """Return a deep copy of a single lot record, or None if not found."""
        with self._lock:
            lot = self._lots.get(lot_id)
            return copy.deepcopy(lot) if lot is not None else None

    def snapshot_lots(self) -> list[dict[str, Any]]:
        """Return deep-copied lot records in order for pure read-only optimization."""
        with self._lock:
            return [copy.deepcopy(self._lots[lid]) for lid in self._lot_order]

    def reserve_spot(self, lot_id: str, spot_id: str) -> dict[str, Any]:
        """Mark a specific unoccupied spot as occupied."""
        with self._lock:
            lot = self._lots.get(lot_id)
            if lot is None:
                return {"success": False, "error": f"Unknown parking lot: '{lot_id}'."}

            for spot in lot["spots"]:
                if spot["id"] == spot_id:
                    if spot["occupied"]:
                        return {
                            "success": False,
                            "error": f"Spot '{spot_id}' in '{lot['name']}' is already occupied.",
                        }
                    spot["occupied"] = True
                    return {
                        "success": True,
                        "action": "reserve",
                        "lot": _build_lot_summary(lot),
                        "spot": dict(spot),
                        "error": None,
                    }

            return {
                "success": False,
                "error": f"Spot '{spot_id}' not found in '{lot['name']}'.",
            }

    def toggle_spot(
        self,
        lot_id: str,
        action: str = "occupy",
        spot_type: str = "any",
        spot_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Simulate occupancy changes in a lot for interactive demos.

        Supported actions:
          - 'occupy': occupy one available spot (optionally filtered by spot_type).
          - 'release': release one occupied spot (optionally filtered by spot_type).
          - 'toggle': flip a specific spot_id, or occupy/release one spot.
          - 'fill': mark all spots (or matching spot_type) in the lot as occupied.
          - 'clear': mark all spots (or matching spot_type) in the lot as available.
        """
        normalized_action = str(action).strip().lower()
        normalized_type = str(spot_type or "any").strip().lower()

        with self._lock:
            lot = self._lots.get(lot_id)
            if lot is None:
                return {"success": False, "error": f"Unknown parking lot: '{lot_id}'."}

            if spot_id is not None:
                target = next((s for s in lot["spots"] if s["id"] == spot_id), None)
                if target is None:
                    return {
                        "success": False,
                        "error": f"Spot '{spot_id}' not found in '{lot['name']}'.",
                    }
                if normalized_action == "toggle":
                    target["occupied"] = not target["occupied"]
                elif normalized_action == "occupy":
                    target["occupied"] = True
                elif normalized_action == "release":
                    target["occupied"] = False
                else:
                    return {"success": False, "error": f"Unsupported action: '{action}'."}

                return {
                    "success": True,
                    "action": normalized_action,
                    "lot": _build_lot_summary(lot),
                    "spot": dict(target),
                    "error": None,
                }

            matching = [
                spot for spot in lot["spots"]
                if normalized_type == "any" or spot["type"] == normalized_type
            ]
            if not matching:
                return {
                    "success": False,
                    "error": f"No '{normalized_type}' spots exist in '{lot['name']}'.",
                }

            if normalized_action == "occupy":
                candidate = next((s for s in matching if not s["occupied"]), None)
                if candidate is None:
                    return {
                        "success": False,
                        "error": f"All matching spots in '{lot['name']}' are already occupied.",
                    }
                candidate["occupied"] = True
                changed_spot: dict[str, Any] | None = dict(candidate)
            elif normalized_action == "release":
                candidate = next((s for s in reversed(matching) if s["occupied"]), None)
                if candidate is None:
                    return {
                        "success": False,
                        "error": f"All matching spots in '{lot['name']}' are already available.",
                    }
                candidate["occupied"] = False
                changed_spot = dict(candidate)
            elif normalized_action == "fill":
                for spot in matching:
                    spot["occupied"] = True
                changed_spot = None
            elif normalized_action == "clear":
                for spot in matching:
                    spot["occupied"] = False
                changed_spot = None
            else:
                return {"success": False, "error": f"Unsupported action: '{action}'."}

            return {
                "success": True,
                "action": normalized_action,
                "lot": _build_lot_summary(lot),
                "spot": changed_spot,
                "error": None,
            }

    def reset(self) -> list[dict[str, Any]]:
        """Restore all lots to their initial loaded occupancy state."""
        with self._lock:
            self._lots = {
                lot["id"]: copy.deepcopy(lot) for lot in self._initial_lots
            }
            return self.get_lots_summary()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ParkingLotManager":
        """Construct a ParkingLotManager from a parsed JSON dictionary."""
        return cls(
            lots=data.get("lots", []),
            destinations=data.get("destinations"),
            metadata=data.get("metadata", {}),
        )

    @classmethod
    def from_json_file(cls, path: str | Path = DEFAULT_PARKING_PATH) -> "ParkingLotManager":
        """Load a ParkingLotManager from a JSON file."""
        file_path = Path(path)
        with file_path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        return cls.from_dict(data)


def load_parking_data(parking_path: str | Path | None = None) -> ParkingLotManager:
    """Load a fresh ParkingLotManager instance from JSON."""
    return ParkingLotManager.from_json_file(parking_path or DEFAULT_PARKING_PATH)


def get_parking_manager(parking_path: str | Path | None = None) -> ParkingLotManager:
    """Return the shared in-memory ParkingLotManager instance for a parking dataset path."""
    resolved = Path(parking_path or DEFAULT_PARKING_PATH).resolve()
    with _MANAGER_LOCK:
        manager = _MANAGER_CACHE.get(resolved)
        if manager is None:
            manager = load_parking_data(resolved)
            _MANAGER_CACHE[resolved] = manager
        return manager


def reset_parking_manager(parking_path: str | Path | None = None) -> ParkingLotManager:
    """Reset the shared in-memory ParkingLotManager instance back to initial occupancy."""
    manager = get_parking_manager(parking_path)
    manager.reset()
    return manager
