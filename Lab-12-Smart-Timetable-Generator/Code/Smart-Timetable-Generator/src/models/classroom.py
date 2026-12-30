"""Polymorphic Classroom hierarchy: abstract Classroom, LectureRoom, LabRoom."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from src.models.entities import Course, StudentSection


@dataclass
class Classroom(ABC):
    """Abstract base class for physical teaching spaces."""

    room_id: str
    room_number: str
    capacity: int = 1

    def __post_init__(self) -> None:
        if not str(self.room_id).strip():
            raise ValueError("room_id must be non-empty")
        if not str(self.room_number).strip():
            raise ValueError("room_number must be non-empty")
        if self.capacity <= 0:
            raise ValueError(f"Classroom capacity must be > 0, got {self.capacity}")

    @property
    @abstractmethod
    def room_type(self) -> str:
        """Discriminator label ('Lecture' or 'Lab')."""

    @abstractmethod
    def can_host(self, course: Course, section: StudentSection) -> bool:
        """Return True iff this room satisfies course type and section capacity."""

    def meets_capacity(self, student_count: int) -> bool:
        """Return True iff room capacity is at least student_count."""
        return self.capacity >= student_count

    def to_dict(self) -> dict[str, Any]:
        """Serialize common classroom fields."""
        return {
            "room_id": self.room_id,
            "room_number": self.room_number,
            "capacity": self.capacity,
            "room_type": self.room_type,
        }

    @staticmethod
    def from_dict(data: dict[str, Any]) -> Classroom:
        """Deserialize a LectureRoom or LabRoom based on the 'room_type' discriminator."""
        room_type = data.get("room_type")
        if room_type == "Lecture":
            return LectureRoom.from_dict(data)
        if room_type == "Lab":
            return LabRoom.from_dict(data)
        raise ValueError(f"Unknown classroom room_type: {room_type!r}")


@dataclass
class LectureRoom(Classroom):
    """Standard theory lecture classroom."""

    has_projector: bool = True

    @property
    def room_type(self) -> str:
        """Return 'Lecture'."""
        return "Lecture"

    def can_host(self, course: Course, section: StudentSection) -> bool:
        """Lecture rooms host non-lab courses when seating capacity is sufficient."""
        return (not course.requires_lab) and self.meets_capacity(section.student_count)

    def to_dict(self) -> dict[str, Any]:
        """Serialize lecture room fields including discriminator."""
        payload = super().to_dict()
        payload["has_projector"] = self.has_projector
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LectureRoom:
        """Deserialize a LectureRoom from a dictionary, ignoring unknown keys."""
        return cls(
            room_id=str(data["room_id"]),
            room_number=str(data["room_number"]),
            capacity=int(data.get("capacity", 1)),
            has_projector=bool(data.get("has_projector", True)),
        )


@dataclass
class LabRoom(Classroom):
    """Computing or engineering laboratory, optionally dual-use for theory."""

    workstation_count: int = 0
    lab_category: str = "CS"
    allow_theory: bool = False

    @property
    def room_type(self) -> str:
        """Return 'Lab'."""
        return "Lab"

    def can_host(self, course: Course, section: StudentSection) -> bool:
        """Lab rooms host lab courses, or theory courses when allow_theory is True."""
        return (course.requires_lab or self.allow_theory) and self.meets_capacity(
            section.student_count
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize lab room fields including discriminator."""
        payload = super().to_dict()
        payload["workstation_count"] = self.workstation_count
        payload["lab_category"] = self.lab_category
        payload["allow_theory"] = self.allow_theory
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LabRoom:
        """Deserialize a LabRoom from a dictionary, ignoring unknown keys."""
        return cls(
            room_id=str(data["room_id"]),
            room_number=str(data["room_number"]),
            capacity=int(data.get("capacity", 1)),
            workstation_count=int(data.get("workstation_count", 0)),
            lab_category=str(data.get("lab_category", "CS")),
            allow_theory=bool(data.get("allow_theory", False)),
        )
