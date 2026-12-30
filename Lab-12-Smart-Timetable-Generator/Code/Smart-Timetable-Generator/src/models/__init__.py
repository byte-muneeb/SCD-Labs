"""Pure Python domain models for the UIT Smart University Timetable Generator."""

from __future__ import annotations

from src.models.classroom import Classroom, LabRoom, LectureRoom
from src.models.entities import (
    AvailabilityWindow,
    Course,
    Department,
    Instructor,
    IntegrityError,
    StudentSection,
)
from src.models.enums import ConflictType, TimetableStatus
from src.models.timeslot import DAY_ORDER, DAYS, TimeSlot, minutes_to_label
from src.models.timetable import (
    VALID_AUDIT_SOURCES,
    ScheduleEntry,
    SchoolDataset,
    Timetable,
    ValidationConflict,
)

__all__ = [
    "AvailabilityWindow",
    "Classroom",
    "ConflictType",
    "Course",
    "DAY_ORDER",
    "DAYS",
    "Department",
    "Instructor",
    "IntegrityError",
    "LabRoom",
    "LectureRoom",
    "ScheduleEntry",
    "SchoolDataset",
    "StudentSection",
    "TimeSlot",
    "Timetable",
    "TimetableStatus",
    "VALID_AUDIT_SOURCES",
    "ValidationConflict",
    "minutes_to_label",
]
