"""Data models for AI timetable edit proposals and diff previews."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from src.models.timetable import (
    ScheduleEntry,
    SchoolDataset,
    Timetable,
    ValidationConflict,
)


def _format_entry_label(entry: ScheduleEntry, ds: SchoolDataset) -> str:
    """Format a schedule entry as 'Day HH:MM - HH:MM | Room | Instructor (SC)'."""
    slot = ds.get_slot(entry.slot_id)
    room = ds.get_room(entry.room_id)
    inst = ds.get_instructor(entry.instructor_id)

    slot_text = (
        f"{slot.day} {slot.format_label()}"
        if slot is not None
        else f"Unknown slot ({entry.slot_id})"
    )
    room_text = (
        room.room_number if room is not None else f"Unknown room ({entry.room_id})"
    )
    inst_text = (
        inst.display_name()
        if inst is not None
        else f"Unknown instructor ({entry.instructor_id})"
    )
    return f"{slot_text} | {room_text} | {inst_text}"


@dataclass
class AIProposal:
    """Structured timetable change proposal returned by an AI provider."""

    natural_query: str
    rationale: str
    proposed_changes: list[ScheduleEntry]
    source: str = "RULE_BASED"
    error: str | None = None
    proposal_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    checked_conflicts: list[ValidationConflict] = field(default_factory=list)
    is_validated: bool = False
    user_confirmed: bool = False
    structured_command: str = ""
    is_advisory: bool = False

    def can_apply(self) -> bool:
        """Return True iff the proposal is validated, conflict-free, confirmed, and non-empty."""
        return bool(
            self.is_validated
            and not self.checked_conflicts
            and self.user_confirmed
            and self.proposed_changes
        )

    def diff_rows(
        self, tt: Timetable, ds: SchoolDataset
    ) -> list[tuple[str, str, str]]:
        """Return (course_code, current_label, proposed_label) tuples for UI diff display."""
        rows: list[tuple[str, str, str]] = []
        for proposed in self.proposed_changes:
            current = tt.get_entry(proposed.entry_id)
            current_label = (
                "(New Entry)"
                if current is None
                else _format_entry_label(current, ds)
            )
            proposed_label = _format_entry_label(proposed, ds)
            rows.append((proposed.course_code, current_label, proposed_label))
        return rows
