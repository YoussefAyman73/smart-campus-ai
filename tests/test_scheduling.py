"""Unit tests for the Classroom Scheduling CSP Backtracking solver and loader."""

import json
import unittest

from modules.scheduling import (
    ALGORITHM_NAME,
    SchedulingStore,
    backtracking_schedule,
    load_scheduling_data,
    reset_scheduling_store,
    solve_schedule,
)


def _sample_slots() -> list[dict]:
    return [
        {"id": "S1", "label": "Mon 09:00"},
        {"id": "S2", "label": "Mon 11:00"},
    ]


def _sample_rooms() -> list[dict]:
    return [
        {
            "id": "R_SMALL",
            "name": "Small Room",
            "building": "Science Center",
            "capacity": 30,
            "type": "seminar",
            "equipment": ["projector"],
            "available_slots": ["S1", "S2"],
        },
        {
            "id": "R_LARGE",
            "name": "Large Hall",
            "building": "Memorial Hall",
            "capacity": 100,
            "type": "lecture_hall",
            "equipment": ["projector", "recording"],
            "available_slots": ["S1", "S2"],
        },
    ]


class TestSchedulingCSPControlled(unittest.TestCase):
    """Test CSP Backtracking constraints and backtracking behavior on controlled cases."""

    def _assert_all_constraints_satisfied(
        self,
        result: dict,
        courses: list[dict],
        rooms: list[dict],
    ) -> None:
        self.assertTrue(result["success"])
        self.assertEqual(result["algorithm"], ALGORITHM_NAME)
        self.assertIsNone(result["error"])
        self.assertEqual(len(result["assignments"]), len(courses))

        room_map = {r["id"]: r for r in rooms}
        course_map = {c["code"]: c for c in courses}
        used_room_slots: set[tuple[str, str]] = set()
        used_instructor_slots: set[tuple[str, str]] = set()

        for item in result["assignments"]:
            course = course_map[item["course_code"]]
            room = room_map[item["room_id"]]
            slot_id = item["slot_id"]

            # 1. Capacity constraint
            self.assertGreaterEqual(room["capacity"], course["enrollment"])
            # 2. Room availability & no double-booking
            self.assertIn(slot_id, room["available_slots"])
            self.assertNotIn((room["id"], slot_id), used_room_slots)
            used_room_slots.add((room["id"], slot_id))
            # 3. Instructor no double-booking
            self.assertNotIn((course["instructor"], slot_id), used_instructor_slots)
            used_instructor_slots.add((course["instructor"], slot_id))
            # 4. Type & equipment
            if course.get("required_type"):
                self.assertEqual(room["type"], course["required_type"])
            for eq in course.get("required_equipment", []):
                self.assertIn(eq, room["equipment"])

    def test_valid_schedule_resolves_instructor_and_room_conflicts(self) -> None:
        rooms = [
            {
                "id": "R1",
                "name": "Lab 1",
                "building": "SEAS",
                "capacity": 40,
                "type": "computer_lab",
                "equipment": ["workstations", "gpu"],
                "available_slots": ["S1", "S2"],
            },
            {
                "id": "R2",
                "name": "Lab 2",
                "building": "SEAS",
                "capacity": 40,
                "type": "computer_lab",
                "equipment": ["workstations"],
                "available_slots": ["S1", "S2"],
            },
        ]
        courses = [
            {
                "code": "C1",
                "title": "Course 1",
                "instructor": "Prof A",
                "enrollment": 30,
                "required_type": "computer_lab",
                "required_equipment": ["workstations"],
                "preferred_slots": ["S1", "S2"],
            },
            {
                "code": "C2",
                "title": "Course 2",
                "instructor": "Prof A",
                "enrollment": 30,
                "required_type": "computer_lab",
                "required_equipment": ["workstations", "gpu"],
                "preferred_slots": ["S1", "S2"],
            },
            {
                "code": "C3",
                "title": "Course 3",
                "instructor": "Prof B",
                "enrollment": 35,
                "required_type": "computer_lab",
                "required_equipment": ["workstations"],
                "preferred_slots": ["S1"],
            },
        ]

        result = backtracking_schedule(courses, rooms, _sample_slots())
        self._assert_all_constraints_satisfied(result, courses, rooms)
        json.dumps(result)

    def test_unsatisfiable_capacity_exceeded(self) -> None:
        rooms = _sample_rooms()
        courses = [
            {
                "code": "CS999",
                "title": "Mega Lecture",
                "instructor": "Prof X",
                "enrollment": 250,
                "required_type": "lecture_hall",
                "preferred_slots": ["S1"],
            }
        ]

        result = backtracking_schedule(courses, rooms, _sample_slots())
        self.assertFalse(result["success"])
        self.assertEqual(result["algorithm"], ALGORITHM_NAME)
        self.assertEqual(result["assignments"], [])
        self.assertEqual(len(result["unscheduled"]), 1)
        self.assertIn("250", result["error"])

    def test_unsatisfiable_missing_equipment(self) -> None:
        rooms = _sample_rooms()
        courses = [
            {
                "code": "LAB1",
                "title": "GPU Cluster Lab",
                "instructor": "Prof X",
                "enrollment": 20,
                "required_type": "seminar",
                "required_equipment": ["gpu"],
                "preferred_slots": ["S1"],
            }
        ]

        result = backtracking_schedule(courses, rooms, _sample_slots())
        self.assertFalse(result["success"])
        self.assertIn("equipment", result["error"].lower())

    def test_unsatisfiable_instructor_time_conflict(self) -> None:
        rooms = _sample_rooms()
        courses = [
            {
                "code": "C1",
                "title": "Course 1",
                "instructor": "Dr. Same",
                "enrollment": 20,
                "preferred_slots": ["S1"],
            },
            {
                "code": "C2",
                "title": "Course 2",
                "instructor": "Dr. Same",
                "enrollment": 20,
                "preferred_slots": ["S1"],
            },
        ]

        result = backtracking_schedule(courses, rooms, _sample_slots())
        self.assertFalse(result["success"])
        self.assertEqual(result["assignments"], [])
        self.assertIsNotNone(result["error"])
        self.assertGreaterEqual(result["stats"]["nodes_explored"], 1)

    def test_unsatisfiable_room_pigeonhole_conflict(self) -> None:
        rooms = [_sample_rooms()[0]]  # 1 room with 2 slots
        courses = [
            {"code": "C1", "title": "One", "instructor": "I1", "enrollment": 10},
            {"code": "C2", "title": "Two", "instructor": "I2", "enrollment": 10},
            {"code": "C3", "title": "Three", "instructor": "I3", "enrollment": 10},
        ]
        result = backtracking_schedule(courses, rooms, _sample_slots())
        self.assertFalse(result["success"])
        self.assertIn("Unable to schedule", result["error"])

    def test_empty_course_list_succeeds(self) -> None:
        result = backtracking_schedule([], _sample_rooms(), _sample_slots())
        self.assertTrue(result["success"])
        self.assertEqual(result["assignments"], [])
        self.assertEqual(result["unscheduled"], [])
        self.assertEqual(result["stats"]["total_courses"], 0)
        self.assertIsNone(result["error"])

    def test_invalid_inputs_return_clear_errors(self) -> None:
        non_list = backtracking_schedule("not_a_list", _sample_rooms())  # type: ignore[arg-type]
        self.assertFalse(non_list["success"])
        self.assertIn("lists", non_list["error"])

        bad_enroll = backtracking_schedule(
            [{"code": "C1", "title": "Bad", "instructor": "I1", "enrollment": -5}],
            _sample_rooms(),
            _sample_slots(),
        )
        self.assertFalse(bad_enroll["success"])
        self.assertIn("positive", bad_enroll["error"])

        dup_course = backtracking_schedule(
            [
                {"code": "C1", "title": "A", "instructor": "I1", "enrollment": 10},
                {"code": "C1", "title": "B", "instructor": "I2", "enrollment": 10},
            ],
            _sample_rooms(),
            _sample_slots(),
        )
        self.assertFalse(dup_course["success"])
        self.assertIn("Duplicate course code", dup_course["error"])


class TestCampusSchedulingDataset(unittest.TestCase):
    """Test CSP Backtracking against the real data/classrooms.json dataset."""

    def setUp(self) -> None:
        reset_scheduling_store()

    def test_default_campus_dataset_solves_cleanly(self) -> None:
        store = load_scheduling_data()
        data = store.get_data_summary()
        result = solve_schedule()

        self.assertTrue(result["success"], f"Expected default dataset to solve, got: {result['error']}")
        self.assertEqual(result["algorithm"], ALGORITHM_NAME)
        self.assertEqual(len(result["assignments"]), len(data["courses"]))

        room_map = {r["id"]: r for r in data["classrooms"]}
        course_map = {c["code"]: c for c in data["courses"]}
        room_slots: set[tuple[str, str]] = set()
        instructor_slots: set[tuple[str, str]] = set()

        for item in result["assignments"]:
            room = room_map[item["room_id"]]
            course = course_map[item["course_code"]]
            self.assertGreaterEqual(room["capacity"], course["enrollment"])
            self.assertNotIn((item["room_id"], item["slot_id"]), room_slots)
            self.assertNotIn((item["instructor"], item["slot_id"]), instructor_slots)
            room_slots.add((item["room_id"], item["slot_id"]))
            instructor_slots.add((item["instructor"], item["slot_id"]))

    def test_dynamic_course_addition_and_reset(self) -> None:
        store = reset_scheduling_store()

        # Add an impossible course (enrollment 500) and confirm solve_schedule fails cleanly
        add_res = store.add_or_update_course({
            "code": "CS500",
            "title": "Overflow Lecture",
            "instructor": "Prof. Test",
            "enrollment": 500,
            "required_type": "lecture_hall",
            "preferred_slots": ["MON_09"],
        })
        self.assertTrue(add_res["success"])

        failed = solve_schedule()
        self.assertFalse(failed["success"])
        self.assertIn("500", failed["error"])

        # Reset restores valid default schedule
        reset_scheduling_store()
        recovered = solve_schedule()
        self.assertTrue(recovered["success"])


if __name__ == "__main__":
    unittest.main()
