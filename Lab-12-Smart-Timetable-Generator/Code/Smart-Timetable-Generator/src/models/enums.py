"""Domain enumerations for timetable status and validation conflict types."""

from __future__ import annotations

from enum import Enum


class TimetableStatus(str, Enum):
    """Lifecycle status of a timetable."""

    DRAFT = "DRAFT"
    VALID = "VALID"
    INVALID = "INVALID"
    APPROVED = "APPROVED"


class ConflictType(str, Enum):
    """Deterministic hard-constraint conflict categories."""

    INSTRUCTOR_OVERLAP = "INSTRUCTOR_OVERLAP"
    ROOM_OVERLAP = "ROOM_OVERLAP"
    SECTION_OVERLAP = "SECTION_OVERLAP"
    INSTRUCTOR_UNAVAILABLE = "INSTRUCTOR_UNAVAILABLE"
    ROOM_CAPACITY = "ROOM_CAPACITY"
    ROOM_TYPE_MISMATCH = "ROOM_TYPE_MISMATCH"
    SLOT_TYPE_MISMATCH = "SLOT_TYPE_MISMATCH"
    INVALID_REFERENCE = "INVALID_REFERENCE"
