"""CSP Backtracking Search solver for Smart Campus Classroom Scheduling."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .loader import (
    DEFAULT_CLASSROOMS_PATH,
    get_scheduling_store,
    normalize_classroom,
    normalize_course,
)

ALGORITHM_NAME = "CSP Backtracking"


def _build_failure_result(
    message: str,
    unscheduled: list[dict[str, Any]] | None = None,
    total_courses: int = 0,
    nodes_explored: int = 0,
    backtracks: int = 0,
) -> dict[str, Any]:
    return {
        "success": False,
        "algorithm": ALGORITHM_NAME,
        "assignments": [],
        "unscheduled": list(unscheduled or []),
        "stats": {
            "total_courses": total_courses,
            "scheduled_count": 0,
            "nodes_explored": nodes_explored,
            "backtracks": backtracks,
            "heuristics": ["MRV", "Forward Checking", "Capacity-Fit Ordering"],
        },
        "error": message,
    }


def _diagnose_empty_domain(
    course: dict[str, Any],
    rooms: list[dict[str, Any]],
) -> str:
    """Produce a human-readable explanation for why a course has zero legal (room, slot) values."""
    if not rooms:
        return "No classrooms are configured."

    type_matches = [
        room for room in rooms
        if not course["required_type"] or room["type"] == course["required_type"]
    ]
    if not type_matches:
        return (
            f"Course '{course['code']}' requires room type '{course['required_type']}', "
            "which does not exist in the campus classrooms."
        )

    equip_req = set(course["required_equipment"])
    equip_matches = [
        room for room in type_matches
        if equip_req.issubset(set(room["equipment"]))
    ]
    if not equip_matches:
        return (
            f"Course '{course['code']}' requires equipment ({', '.join(sorted(equip_req))}) "
            "that no matching classroom provides."
        )

    cap_matches = [
        room for room in equip_matches
        if room["capacity"] >= course["enrollment"]
    ]
    if not cap_matches:
        max_cap = max(room["capacity"] for room in equip_matches)
        return (
            f"Course '{course['code']}' has enrollment {course['enrollment']}, "
            f"exceeding the largest matching classroom capacity ({max_cap})."
        )

    return (
        f"Course '{course['code']}' has no overlapping available time slots with "
        "any classroom meeting its type, equipment, and capacity requirements."
    )


def _build_initial_domains(
    courses: list[dict[str, Any]],
    rooms: list[dict[str, Any]],
    all_slot_ids: list[str],
) -> tuple[dict[str, list[tuple[str, str]]], dict[str, str]]:
    """
    Build legal (room_id, slot_id) domains for every course enforcing unary hard constraints:
      - room.capacity >= course.enrollment
      - matching room type (if specified)
      - required equipment subset of room equipment
      - overlapping classroom available_slots and course preferred_slots
    """
    domains: dict[str, list[tuple[str, str]]] = {}
    diagnostics: dict[str, str] = {}

    for course in courses:
        code = course["code"]
        allowed_course_slots = course["preferred_slots"] or all_slot_ids
        slot_preference_rank = {sid: idx for idx, sid in enumerate(allowed_course_slots)}
        allowed_slot_set = set(allowed_course_slots)
        equip_req = set(course["required_equipment"])

        candidates: list[tuple[tuple[int, int, str], tuple[str, str]]] = []
        for room in rooms:
            if room["capacity"] < course["enrollment"]:
                continue
            if course["required_type"] and room["type"] != course["required_type"]:
                continue
            if not equip_req.issubset(set(room["equipment"])):
                continue

            overlap_slots = [
                sid for sid in room["available_slots"]
                if sid in allowed_slot_set
            ]
            for sid in overlap_slots:
                # Prefer earlier preferred slot and tighter capacity fit (leave big halls free)
                order_key = (
                    slot_preference_rank.get(sid, len(slot_preference_rank)),
                    room["capacity"] - course["enrollment"],
                    room["id"],
                )
                candidates.append((order_key, (room["id"], sid)))

        candidates.sort(key=lambda item: item[0])
        domains[code] = [pair for _, pair in candidates]
        if not domains[code]:
            diagnostics[code] = _diagnose_empty_domain(course, rooms)

    return domains, diagnostics


def backtracking_schedule(
    courses: list[dict[str, Any]],
    classrooms: list[dict[str, Any]],
    time_slots: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Solve the Classroom Scheduling CSP using Backtracking Search with MRV and Forward Checking.

    Hard constraints enforced:
      1. Classroom capacity >= course enrollment.
      2. No two courses occupy the same classroom in the same time slot.
      3. No instructor teaches two courses in the same time slot.
      4. Required room type and equipment match when specified.
    """
    if not isinstance(courses, list) or not isinstance(classrooms, list):
        return _build_failure_result("Invalid input: courses and classrooms must be lists.")

    slot_list = list(time_slots or [])
    slot_lookup: dict[str, dict[str, Any]] = {}
    slot_order: list[str] = []
    for raw_slot in slot_list:
        if isinstance(raw_slot, dict) and raw_slot.get("id"):
            sid = str(raw_slot["id"]).strip()
            slot_lookup[sid] = {
                "id": sid,
                "label": str(raw_slot.get("label", sid)),
            }
            slot_order.append(sid)

    try:
        normalized_rooms: list[dict[str, Any]] = []
        seen_rooms: set[str] = set()
        for raw_room in classrooms:
            room = normalize_classroom(raw_room)
            if room["id"] in seen_rooms:
                return _build_failure_result(f"Duplicate classroom id: '{room['id']}'.")
            seen_rooms.add(room["id"])
            normalized_rooms.append(room)
            for sid in room["available_slots"]:
                if sid not in slot_lookup:
                    slot_lookup[sid] = {"id": sid, "label": sid}
                    slot_order.append(sid)

        normalized_courses: list[dict[str, Any]] = []
        seen_courses: set[str] = set()
        for raw_course in courses:
            course = normalize_course(raw_course)
            if course["code"] in seen_courses:
                return _build_failure_result(f"Duplicate course code: '{course['code']}'.")
            seen_courses.add(course["code"])
            normalized_courses.append(course)
    except ValueError as exc:
        return _build_failure_result(str(exc))

    if not normalized_courses:
        return {
            "success": True,
            "algorithm": ALGORITHM_NAME,
            "assignments": [],
            "unscheduled": [],
            "stats": {
                "total_courses": 0,
                "scheduled_count": 0,
                "nodes_explored": 0,
                "backtracks": 0,
                "heuristics": ["MRV", "Forward Checking", "Capacity-Fit Ordering"],
            },
            "error": None,
        }

    room_map = {room["id"]: room for room in normalized_rooms}
    course_map = {course["code"]: course for course in normalized_courses}

    domains, empty_diagnostics = _build_initial_domains(
        normalized_courses, normalized_rooms, slot_order
    )
    if empty_diagnostics:
        unscheduled = [
            {
                "course_code": code,
                "course_title": course_map[code]["title"],
                "reason": reason,
            }
            for code, reason in empty_diagnostics.items()
        ]
        first_reason = unscheduled[0]["reason"]
        return _build_failure_result(
            f"No valid schedule exists: {first_reason}",
            unscheduled=unscheduled,
            total_courses=len(normalized_courses),
        )

    # Precompute instructor conflict degree for MRV tie-breaking
    instructor_counts: dict[str, int] = {}
    for course in normalized_courses:
        key = course["instructor"].lower()
        instructor_counts[key] = instructor_counts.get(key, 0) + 1

    stats = {"nodes_explored": 0, "backtracks": 0}
    assignment: dict[str, tuple[str, str]] = {}

    def select_unassigned_variable(current_domains: dict[str, list[tuple[str, str]]]) -> str:
        unassigned = [code for code in course_map if code not in assignment]
        return min(
            unassigned,
            key=lambda code: (
                len(current_domains[code]),
                -instructor_counts.get(course_map[code]["instructor"].lower(), 1),
                -course_map[code]["enrollment"],
                code,
            ),
        )

    def forward_check(
        var_code: str,
        chosen_room: str,
        chosen_slot: str,
        current_domains: dict[str, list[tuple[str, str]]],
    ) -> dict[str, list[tuple[str, str]]] | None:
        chosen_instructor = course_map[var_code]["instructor"].lower()
        next_domains: dict[str, list[tuple[str, str]]] = {}

        for other_code, dom in current_domains.items():
            if other_code == var_code or other_code in assignment:
                continue
            same_instructor = course_map[other_code]["instructor"].lower() == chosen_instructor
            filtered = [
                (r_id, s_id)
                for (r_id, s_id) in dom
                if not (r_id == chosen_room and s_id == chosen_slot)
                and not (same_instructor and s_id == chosen_slot)
            ]
            if not filtered:
                return None
            next_domains[other_code] = filtered

        return next_domains

    def backtrack(current_domains: dict[str, list[tuple[str, str]]]) -> bool:
        if len(assignment) == len(course_map):
            return True

        var_code = select_unassigned_variable(current_domains)
        for room_id, slot_id in current_domains[var_code]:
            stats["nodes_explored"] += 1
            assignment[var_code] = (room_id, slot_id)

            pruned_domains = forward_check(var_code, room_id, slot_id, current_domains)
            if pruned_domains is not None and backtrack(pruned_domains):
                return True

            del assignment[var_code]
            stats["backtracks"] += 1

        return False

    solved = backtrack(domains)
    if not solved:
        unscheduled = [
            {
                "course_code": course["code"],
                "course_title": course["title"],
                "reason": "Conflicting classroom, time-slot, or instructor constraints.",
            }
            for course in normalized_courses
        ]
        return _build_failure_result(
            "Unable to schedule all courses without violating room, time-slot, or instructor constraints.",
            unscheduled=unscheduled,
            total_courses=len(normalized_courses),
            nodes_explored=stats["nodes_explored"],
            backtracks=stats["backtracks"],
        )

    slot_rank = {sid: idx for idx, sid in enumerate(slot_order)}
    assignments_out: list[dict[str, Any]] = []
    for course in normalized_courses:
        code = course["code"]
        room_id, slot_id = assignment[code]
        room = room_map[room_id]
        slot_info = slot_lookup.get(slot_id, {"id": slot_id, "label": slot_id})
        utilization = round((course["enrollment"] / room["capacity"]) * 100.0, 1)
        assignments_out.append({
            "course_code": code,
            "course_title": course["title"],
            "instructor": course["instructor"],
            "enrollment": course["enrollment"],
            "required_type": course["required_type"],
            "required_equipment": course["required_equipment"],
            "room_id": room_id,
            "room_name": room["name"],
            "building": room["building"],
            "room_capacity": room["capacity"],
            "room_type": room["type"],
            "slot_id": slot_id,
            "slot_label": slot_info["label"],
            "utilization_pct": utilization,
        })

    assignments_out.sort(
        key=lambda item: (
            slot_rank.get(item["slot_id"], len(slot_rank)),
            item["room_id"],
            item["course_code"],
        )
    )

    return {
        "success": True,
        "algorithm": ALGORITHM_NAME,
        "assignments": assignments_out,
        "unscheduled": [],
        "stats": {
            "total_courses": len(normalized_courses),
            "scheduled_count": len(assignments_out),
            "nodes_explored": stats["nodes_explored"],
            "backtracks": stats["backtracks"],
            "heuristics": ["MRV", "Forward Checking", "Capacity-Fit Ordering"],
        },
        "error": None,
    }


def solve_schedule(
    courses: list[dict[str, Any]] | None = None,
    classrooms: list[dict[str, Any]] | None = None,
    time_slots: list[dict[str, Any]] | None = None,
    data_path: str | Path | None = None,
) -> dict[str, Any]:
    """
    Public integration entry point for Classroom Scheduling.

    Uses the shared in-memory SchedulingStore for any omitted arguments and runs
    CSP Backtracking Search to return a JSON-serializable schedule result.
    """
    store = get_scheduling_store(data_path or DEFAULT_CLASSROOMS_PATH)
    snapshot = store.get_data_summary()

    resolved_courses = snapshot["courses"] if courses is None else courses
    resolved_rooms = snapshot["classrooms"] if classrooms is None else classrooms
    resolved_slots = snapshot["time_slots"] if time_slots is None else time_slots

    return backtracking_schedule(
        courses=resolved_courses,
        classrooms=resolved_rooms,
        time_slots=resolved_slots,
    )
