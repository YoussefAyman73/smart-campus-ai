"""Classroom Scheduling module using CSP and Backtracking Search."""

from .backtracking import ALGORITHM_NAME, backtracking_schedule, solve_schedule
from .loader import (
    DEFAULT_CLASSROOMS_PATH,
    SchedulingStore,
    get_scheduling_store,
    load_scheduling_data,
    normalize_classroom,
    normalize_course,
    reset_scheduling_store,
)

__all__ = [
    "ALGORITHM_NAME",
    "DEFAULT_CLASSROOMS_PATH",
    "SchedulingStore",
    "backtracking_schedule",
    "get_scheduling_store",
    "load_scheduling_data",
    "normalize_classroom",
    "normalize_course",
    "reset_scheduling_store",
    "solve_schedule",
]
