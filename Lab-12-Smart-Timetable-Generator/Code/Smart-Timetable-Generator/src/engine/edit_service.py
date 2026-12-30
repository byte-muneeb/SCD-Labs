"""Qt-free manual timetable editing service backed by ConflictValidator."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from src.engine.validator import ConflictValidator
from src.models.timetable import (
    ScheduleEntry,
    SchoolDataset,
    Timetable,
    ValidationConflict,
)


@dataclass
class EditResult:
    """Result of a manual timetable entry edit attempt."""

    success: bool
    conflicts: list[ValidationConflict]
    message: str


class TimetableEditService:
    """Validates and applies manual edits to timetable entries."""

    def __init__(self, validator: ConflictValidator | None = None) -> None:
        self.validator = validator or ConflictValidator()

    def apply_manual_edit(
        self,
        tt: Timetable,
        entry_id: str,
        ds: SchoolDataset,
        *,
        slot_id: str | None = None,
        room_id: str | None = None,
        instructor_id: str | None = None,
        is_locked: bool | None = None,
    ) -> EditResult:
        """Validate and apply field updates to a single entry, leaving tt untouched on conflict."""
        existing = tt.get_entry(entry_id)
        if existing is None:
            return EditResult(
                success=False,
                conflicts=[],
                message=f"Entry '{entry_id}' not found.",
            )

        changes: dict[str, Any] = {}
        if slot_id is not None:
            changes["slot_id"] = slot_id
        if room_id is not None:
            changes["room_id"] = room_id
        if instructor_id is not None:
            changes["instructor_id"] = instructor_id
        if is_locked is not None:
            changes["is_locked"] = bool(is_locked)

        updated = existing.clone_with(**changes)
        conflicts = self.validator.validate_proposed_change(tt, updated, ds)
        if conflicts:
            return EditResult(
                success=False,
                conflicts=conflicts,
                message="; ".join(c.format_report() for c in conflicts),
            )

        tt.update_entry(entry_id, updated)

        slot = ds.get_slot(updated.slot_id)
        room = ds.get_room(updated.room_id)
        inst = ds.get_instructor(updated.instructor_id)
        slot_label = f"{slot.day} {slot.format_label()}" if slot is not None else updated.slot_id
        room_label = room.room_number if room is not None else updated.room_id
        inst_label = inst.display_name() if inst is not None else updated.instructor_id

        summary = (
            f"Updated {entry_id} ({updated.course_code}): "
            f"{slot_label} | {room_label} | {inst_label}"
        )
        tt.add_audit("MANUAL", "EDIT_ENTRY", summary)
        return EditResult(success=True, conflicts=[], message=summary)

    def apply_manual_add(
        self,
        tt: Timetable,
        entry: ScheduleEntry,
        ds: SchoolDataset,
    ) -> EditResult:
        """Validate and add a brand-new ScheduleEntry, leaving tt untouched on conflict."""
        if tt.get_entry(entry.entry_id) is not None:
            return EditResult(
                success=False,
                conflicts=[],
                message=f"Entry ID '{entry.entry_id}' already exists.",
            )
        conflicts = self.validator.validate_proposed_change(tt, entry, ds)
        if conflicts:
            return EditResult(
                success=False,
                conflicts=conflicts,
                message="; ".join(c.format_report() for c in conflicts),
            )
        tt.add_entry(entry)
        slot = ds.get_slot(entry.slot_id)
        room = ds.get_room(entry.room_id)
        inst = ds.get_instructor(entry.instructor_id)
        slot_label = f"{slot.day} {slot.format_label()}" if slot is not None else entry.slot_id
        room_label = room.room_number if room is not None else entry.room_id
        inst_label = inst.display_name() if inst is not None else entry.instructor_id
        summary = (
            f"Added {entry.entry_id} ({entry.course_code}): "
            f"{slot_label} | {room_label} | {inst_label}"
        )
        tt.add_audit("MANUAL", "ADD_ENTRY", summary)
        return EditResult(success=True, conflicts=[], message=summary)

    def apply_manual_remove(self, tt: Timetable, entry_id: str) -> EditResult:
        """Remove an existing ScheduleEntry and record a MANUAL audit event."""
        existing = tt.get_entry(entry_id)
        if existing is None:
            return EditResult(
                success=False,
                conflicts=[],
                message=f"Entry '{entry_id}' not found.",
            )
        tt.remove_entry(entry_id)
        summary = f"Removed {entry_id} ({existing.course_code}) from schedule."
        tt.add_audit("MANUAL", "REMOVE_ENTRY", summary)
        return EditResult(success=True, conflicts=[], message=summary)
