"""Data loading and in-memory state management for Classroom Scheduling."""

from __future__ import annotations

import copy
import json
import threading
from pathlib import Path
from typing import Any

DEFAULT_CLASSROOMS_PATH = Path(__file__).resolve().parents[2] / "data" / "classrooms.json"

_STORE_LOCK = threading.RLock()
_STORE_CACHE: dict[Path, "SchedulingStore"] = {}


def normalize_course(raw_course: dict[str, Any], valid_slot_ids: set[str] | None = None) -> dict[str, Any]:
    """Validate and normalize a course dictionary."""
    if not isinstance(raw_course, dict):
        raise ValueError("Course entry must be an object.")

    code = str(raw_course.get("code", "")).strip().upper()
    title = str(raw_course.get("title", "")).strip()
    instructor = str(raw_course.get("instructor", "")).strip()
    if not code:
        raise ValueError("Course code is required.")
    if not title:
        raise ValueError(f"Course title is required for '{code}'.")
    if not instructor:
        raise ValueError(f"Instructor is required for '{code}'.")

    raw_enrollment = raw_course.get("enrollment")
    try:
        enrollment = int(raw_enrollment)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Enrollment for '{code}' must be an integer.") from exc
    if enrollment <= 0:
        raise ValueError(f"Enrollment for '{code}' must be positive.")

    required_type_raw = raw_course.get("required_type")
    required_type = str(required_type_raw).strip().lower() if required_type_raw else ""
    if required_type in ("any", "none", ""):
        required_type_val: str | None = None
    else:
        required_type_val = required_type

    raw_equipment = raw_course.get("required_equipment") or []
    if not isinstance(raw_equipment, list):
        raise ValueError(f"required_equipment for '{code}' must be a list.")
    required_equipment = [str(eq).strip().lower() for eq in raw_equipment if str(eq).strip()]

    raw_slots = raw_course.get("preferred_slots")
    if raw_slots is None:
        raw_slots = raw_course.get("available_slots") or []
    if not isinstance(raw_slots, list):
        raise ValueError(f"preferred_slots for '{code}' must be a list.")
    preferred_slots = [str(sid).strip() for sid in raw_slots if str(sid).strip()]

    if valid_slot_ids is not None:
        unknown = [sid for sid in preferred_slots if sid not in valid_slot_ids]
        if unknown:
            raise ValueError(
                f"Unknown time slot(s) for '{code}': {', '.join(unknown)}."
            )

    return {
        "code": code,
        "title": title,
        "instructor": instructor,
        "enrollment": enrollment,
        "required_type": required_type_val,
        "required_equipment": required_equipment,
        "preferred_slots": preferred_slots,
    }


def normalize_classroom(raw_room: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize a classroom dictionary."""
    if not isinstance(raw_room, dict):
        raise ValueError("Classroom entry must be an object.")

    room_id = str(raw_room.get("id", "")).strip()
    if not room_id:
        raise ValueError("Classroom id is required.")

    try:
        capacity = int(raw_room.get("capacity", 0))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Capacity for classroom '{room_id}' must be an integer.") from exc
    if capacity <= 0:
        raise ValueError(f"Capacity for classroom '{room_id}' must be positive.")

    equipment = [
        str(eq).strip().lower()
        for eq in (raw_room.get("equipment") or [])
        if str(eq).strip()
    ]
    available_slots = [
        str(sid).strip()
        for sid in (raw_room.get("available_slots") or [])
        if str(sid).strip()
    ]

    return {
        "id": room_id,
        "name": str(raw_room.get("name", room_id)),
        "building": str(raw_room.get("building", "Campus")),
        "capacity": capacity,
        "type": str(raw_room.get("type", "lecture_hall")).strip().lower(),
        "equipment": equipment,
        "available_slots": available_slots,
    }


class SchedulingStore:
    """Thread-safe repository and dynamic scenario editor for Classroom Scheduling."""

    def __init__(
        self,
        time_slots: list[dict[str, Any]],
        classrooms: list[dict[str, Any]],
        courses: list[dict[str, Any]],
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self.metadata: dict[str, Any] = copy.deepcopy(metadata or {})

        self._time_slots: list[dict[str, Any]] = [
            {
                "id": str(slot["id"]).strip(),
                "label": str(slot.get("label", slot["id"])),
                "day_group": str(slot.get("day_group", "")),
                "time": str(slot.get("time", "")),
            }
            for slot in time_slots
        ]
        slot_ids = {slot["id"] for slot in self._time_slots}

        normalized_rooms: list[dict[str, Any]] = []
        seen_rooms: set[str] = set()
        for raw_room in classrooms:
            room = normalize_classroom(raw_room)
            if room["id"] in seen_rooms:
                raise ValueError(f"Duplicate classroom id: '{room['id']}'.")
            seen_rooms.add(room["id"])
            normalized_rooms.append(room)

        normalized_courses: list[dict[str, Any]] = []
        seen_courses: set[str] = set()
        for raw_course in courses:
            course = normalize_course(raw_course, slot_ids if slot_ids else None)
            if course["code"] in seen_courses:
                raise ValueError(f"Duplicate course code: '{course['code']}'.")
            seen_courses.add(course["code"])
            normalized_courses.append(course)

        self._initial_rooms = copy.deepcopy(normalized_rooms)
        self._initial_courses = copy.deepcopy(normalized_courses)
        self._classrooms = copy.deepcopy(normalized_rooms)
        self._courses = copy.deepcopy(normalized_courses)

    def get_data_summary(self) -> dict[str, Any]:
        """Return a JSON-serializable snapshot of time slots, classrooms, and courses."""
        with self._lock:
            return {
                "metadata": copy.deepcopy(self.metadata),
                "time_slots": copy.deepcopy(self._time_slots),
                "classrooms": copy.deepcopy(self._classrooms),
                "courses": copy.deepcopy(self._courses),
            }

    def add_or_update_course(self, raw_course: dict[str, Any]) -> dict[str, Any]:
        """Add a new course or replace an existing course with the same code."""
        with self._lock:
            slot_ids = {slot["id"] for slot in self._time_slots}
            course = normalize_course(raw_course, slot_ids if slot_ids else None)
            for idx, existing in enumerate(self._courses):
                if existing["code"] == course["code"]:
                    self._courses[idx] = course
                    return {"success": True, "action": "updated", "course": copy.deepcopy(course)}
            self._courses.append(course)
            return {"success": True, "action": "added", "course": copy.deepcopy(course)}

    def remove_course(self, course_code: str) -> dict[str, Any]:
        """Remove a course by code from the scheduling store."""
        target = str(course_code or "").strip().upper()
        with self._lock:
            for idx, existing in enumerate(self._courses):
                if existing["code"] == target:
                    removed = self._courses.pop(idx)
                    return {"success": True, "action": "removed", "course": removed}
            return {"success": False, "error": f"Unknown course code: '{course_code}'."}

    def reset(self) -> dict[str, Any]:
        """Restore classrooms and courses to their initial JSON snapshot."""
        with self._lock:
            self._classrooms = copy.deepcopy(self._initial_rooms)
            self._courses = copy.deepcopy(self._initial_courses)
            return self.get_data_summary()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SchedulingStore":
        """Construct a SchedulingStore from a parsed JSON dictionary."""
        return cls(
            time_slots=data.get("time_slots", []),
            classrooms=data.get("classrooms", []),
            courses=data.get("courses", []),
            metadata=data.get("metadata", {}),
        )

    @classmethod
    def from_json_file(cls, path: str | Path = DEFAULT_CLASSROOMS_PATH) -> "SchedulingStore":
        """Load a SchedulingStore from a JSON file."""
        file_path = Path(path)
        with file_path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        return cls.from_dict(data)


def load_scheduling_data(data_path: str | Path | None = None) -> SchedulingStore:
    """Load a fresh SchedulingStore instance from JSON."""
    return SchedulingStore.from_json_file(data_path or DEFAULT_CLASSROOMS_PATH)


def get_scheduling_store(data_path: str | Path | None = None) -> SchedulingStore:
    """Return the shared in-memory SchedulingStore instance for a dataset path."""
    resolved = Path(data_path or DEFAULT_CLASSROOMS_PATH).resolve()
    with _STORE_LOCK:
        store = _STORE_CACHE.get(resolved)
        if store is None:
            store = load_scheduling_data(resolved)
            _STORE_CACHE[resolved] = store
        return store


def reset_scheduling_store(data_path: str | Path | None = None) -> SchedulingStore:
    """Reset the shared in-memory SchedulingStore back to its initial dataset."""
    store = get_scheduling_store(data_path)
    store.reset()
    return store
