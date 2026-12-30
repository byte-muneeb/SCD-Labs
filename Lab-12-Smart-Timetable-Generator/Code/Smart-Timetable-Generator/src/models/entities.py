"""Core academic domain entities: Department, Instructor, AvailabilityWindow, StudentSection, Course."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.models.timeslot import DAYS, TimeSlot


class IntegrityError(ValueError):
    """Raised when an operation would violate referential integrity."""


@dataclass
class Department:
    """Academic department offering courses and employing instructors."""

    dept_code: str
    name: str

    def __post_init__(self) -> None:
        if not str(self.dept_code).strip():
            raise ValueError("dept_code must be non-empty")
        if not str(self.name).strip():
            raise ValueError("Department name must be non-empty")

    def to_dict(self) -> dict[str, Any]:
        """Serialize the department to a dictionary."""
        return {
            "dept_code": self.dept_code,
            "name": self.name,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Department:
        """Deserialize a Department from a dictionary, ignoring unknown keys."""
        return cls(
            dept_code=str(data["dept_code"]),
            name=str(data["name"]),
        )


@dataclass
class AvailabilityWindow:
    """Weekly availability interval for an instructor."""

    day: str
    start_minutes: int
    end_minutes: int

    def __post_init__(self) -> None:
        if self.day not in DAYS:
            raise ValueError(f"Invalid day {self.day!r}; expected one of {DAYS}")
        if not (0 <= self.start_minutes < self.end_minutes <= 1440):
            raise ValueError(
                f"Invalid availability interval [{self.start_minutes}, {self.end_minutes}); "
                "must satisfy 0 <= start_minutes < end_minutes <= 1440"
            )

    def covers(self, slot: TimeSlot) -> bool:
        """Return True iff this window completely contains the given time slot."""
        return (
            self.day == slot.day
            and self.start_minutes <= slot.start_minutes
            and slot.end_minutes <= self.end_minutes
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize the availability window to a dictionary."""
        return {
            "day": self.day,
            "start_minutes": self.start_minutes,
            "end_minutes": self.end_minutes,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AvailabilityWindow:
        """Deserialize an AvailabilityWindow from a dictionary, ignoring unknown keys."""
        return cls(
            day=str(data["day"]),
            start_minutes=int(data["start_minutes"]),
            end_minutes=int(data["end_minutes"]),
        )


@dataclass
class Instructor:
    """Faculty member with course qualifications and weekly availability."""

    instructor_id: str
    full_name: str
    short_code: str
    dept_code: str
    qualified_courses: list[str] = field(default_factory=list)
    availability: list[AvailabilityWindow] = field(default_factory=list)

    def is_available(self, slot: TimeSlot) -> bool:
        """Return True iff at least one availability window covers the given slot."""
        return any(window.covers(slot) for window in self.availability)

    def is_qualified_for(self, course_code: str) -> bool:
        """Return True iff the instructor is qualified to teach the course code."""
        return course_code in self.qualified_courses

    def display_name(self) -> str:
        """Format instructor name with short code, e.g. 'Usman Waheed (UW.)'."""
        return f"{self.full_name} ({self.short_code})"

    def to_dict(self) -> dict[str, Any]:
        """Serialize the instructor to a dictionary."""
        return {
            "instructor_id": self.instructor_id,
            "full_name": self.full_name,
            "short_code": self.short_code,
            "dept_code": self.dept_code,
            "qualified_courses": list(self.qualified_courses),
            "availability": [window.to_dict() for window in self.availability],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Instructor:
        """Deserialize an Instructor from a dictionary, ignoring unknown keys."""
        raw_windows = data.get("availability") or []
        availability = [
            w if isinstance(w, AvailabilityWindow) else AvailabilityWindow.from_dict(w)
            for w in raw_windows
        ]
        qualified = [str(c) for c in (data.get("qualified_courses") or [])]
        return cls(
            instructor_id=str(data["instructor_id"]),
            full_name=str(data["full_name"]),
            short_code=str(data["short_code"]),
            dept_code=str(data["dept_code"]),
            qualified_courses=qualified,
            availability=availability,
        )


@dataclass
class StudentSection:
    """Student cohort / section enrolled in a program and semester."""

    section_id: str
    program: str
    semester: str
    section_name: str
    batch_code: str = ""
    student_count: int = 1

    def __post_init__(self) -> None:
        if self.student_count <= 0:
            raise ValueError(f"student_count must be > 0, got {self.student_count}")

    def display_name(self) -> str:
        """Format section header matching UIT timetable sheets."""
        return f"{self.semester} - {self.program} - {self.section_name}"

    def to_dict(self) -> dict[str, Any]:
        """Serialize the student section to a dictionary."""
        return {
            "section_id": self.section_id,
            "program": self.program,
            "semester": self.semester,
            "section_name": self.section_name,
            "batch_code": self.batch_code,
            "student_count": self.student_count,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> StudentSection:
        """Deserialize a StudentSection from a dictionary, ignoring unknown keys."""
        return cls(
            section_id=str(data["section_id"]),
            program=str(data["program"]),
            semester=str(data["semester"]),
            section_name=str(data["section_name"]),
            batch_code=str(data.get("batch_code", "")),
            student_count=int(data.get("student_count", 1)),
        )


@dataclass
class Course:
    """Course offering assigned to a department, instructor, and student section."""

    course_code: str
    title: str
    dept_code: str
    theory_credits: int = 3
    lab_credits: int = 0
    weekly_sessions: int = 1
    session_duration_slots: int = 1
    requires_lab: bool = False
    assigned_instructor_id: str = ""
    section_id: str = ""
    offering_code: str = ""

    def __post_init__(self) -> None:
        if self.theory_credits < 0:
            raise ValueError(f"theory_credits must be >= 0, got {self.theory_credits}")
        if self.lab_credits < 0:
            raise ValueError(f"lab_credits must be >= 0, got {self.lab_credits}")
        if self.theory_credits + self.lab_credits <= 0:
            raise ValueError("theory_credits + lab_credits must be > 0")
        if self.weekly_sessions < 1:
            raise ValueError(f"weekly_sessions must be >= 1, got {self.weekly_sessions}")
        if self.session_duration_slots < 1:
            raise ValueError(
                f"session_duration_slots must be >= 1, got {self.session_duration_slots}"
            )

    def credit_label(self) -> str:
        """Format theory + lab credit hours, e.g. '3 + 0'."""
        return f"{self.theory_credits} + {self.lab_credits}"

    @property
    def is_practical(self) -> bool:
        """Return True iff this course offering is a practical/lab course."""
        return self.requires_lab

    def kind_label(self) -> str:
        """Return 'Practical' for lab courses or 'Lecture' for theory courses."""
        return "Practical" if self.requires_lab else "Lecture"

    def to_dict(self) -> dict[str, Any]:
        """Serialize the course offering to a dictionary."""
        return {
            "course_code": self.course_code,
            "title": self.title,
            "dept_code": self.dept_code,
            "theory_credits": self.theory_credits,
            "lab_credits": self.lab_credits,
            "weekly_sessions": self.weekly_sessions,
            "session_duration_slots": self.session_duration_slots,
            "requires_lab": self.requires_lab,
            "assigned_instructor_id": self.assigned_instructor_id,
            "section_id": self.section_id,
            "offering_code": self.offering_code,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Course:
        """Deserialize a Course from a dictionary, ignoring unknown keys."""
        return cls(
            course_code=str(data["course_code"]),
            title=str(data["title"]),
            dept_code=str(data["dept_code"]),
            theory_credits=int(data.get("theory_credits", 3)),
            lab_credits=int(data.get("lab_credits", 0)),
            weekly_sessions=int(data.get("weekly_sessions", 1)),
            session_duration_slots=int(data.get("session_duration_slots", 1)),
            requires_lab=bool(data.get("requires_lab", False)),
            assigned_instructor_id=str(data.get("assigned_instructor_id", "")),
            section_id=str(data.get("section_id", "")),
            offering_code=str(data.get("offering_code", "")),
        )
