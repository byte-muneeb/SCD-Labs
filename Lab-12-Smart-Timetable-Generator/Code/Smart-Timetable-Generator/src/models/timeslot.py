"""Time slot model and minute-based interval overlap utilities."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

DAYS: tuple[str, ...] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
DAY_ORDER: dict[str, int] = {day: idx for idx, day in enumerate(DAYS)}


def minutes_to_label(minutes: int) -> str:
    """Format minutes-from-midnight as 12-hour HH:MM text without AM/PM."""
    total = int(minutes) % 1440
    hour24, minute = divmod(total, 60)
    hour12 = hour24 % 12
    if hour12 == 0:
        hour12 = 12
    return f"{hour12:02d}:{minute:02d}"


@dataclass(frozen=True)
class TimeSlot:
    """Immutable weekly time interval expressed in minutes from midnight."""

    slot_id: str
    day: str
    start_minutes: int
    end_minutes: int
    is_lab_block: bool = False

    def __post_init__(self) -> None:
        if self.day not in DAYS:
            raise ValueError(f"Invalid day {self.day!r}; expected one of {DAYS}")
        if not (0 <= self.start_minutes < self.end_minutes <= 1440):
            raise ValueError(
                f"Invalid minute interval [{self.start_minutes}, {self.end_minutes}); "
                "must satisfy 0 <= start_minutes < end_minutes <= 1440"
            )

    @property
    def duration_minutes(self) -> int:
        """Return slot length in minutes."""
        return self.end_minutes - self.start_minutes

    def overlaps(self, other: TimeSlot) -> bool:
        """Return True iff both slots are on the same day with intersecting intervals."""
        return (
            self.day == other.day
            and self.start_minutes < other.end_minutes
            and other.start_minutes < self.end_minutes
        )

    def format_label(self) -> str:
        """Return human-readable start - end label using UIT 12-hour clock format."""
        return f"{minutes_to_label(self.start_minutes)} - {minutes_to_label(self.end_minutes)}"

    def to_dict(self) -> dict[str, Any]:
        """Serialize the time slot to a JSON-compatible dictionary."""
        return {
            "slot_id": self.slot_id,
            "day": self.day,
            "start_minutes": self.start_minutes,
            "end_minutes": self.end_minutes,
            "is_lab_block": self.is_lab_block,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TimeSlot:
        """Deserialize a TimeSlot from a dictionary, ignoring unknown keys."""
        return cls(
            slot_id=str(data["slot_id"]),
            day=str(data["day"]),
            start_minutes=int(data["start_minutes"]),
            end_minutes=int(data["end_minutes"]),
            is_lab_block=bool(data.get("is_lab_block", False)),
        )
