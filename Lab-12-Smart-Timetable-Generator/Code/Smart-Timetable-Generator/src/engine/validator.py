"""Deterministic hard-constraint conflict validation engine."""

from __future__ import annotations

from collections import defaultdict

from src.models.classroom import LabRoom
from src.models.enums import ConflictType
from src.models.timeslot import DAYS, TimeSlot
from src.models.timetable import ScheduleEntry, SchoolDataset, Timetable, ValidationConflict


class ConflictValidator:
    """Authoritative deterministic validator for timetable hard constraints."""

    def validate_timetable(
        self, tt: Timetable, ds: SchoolDataset
    ) -> list[ValidationConflict]:
        """Run all per-entry and pairwise overlap checks on a full timetable."""
        conflicts: list[ValidationConflict] = []
        ordered_entries = sorted(tt.entries, key=lambda entry: entry.entry_id)

        seen_ids: set[str] = set()
        reported_duplicate_ids: set[str] = set()
        for entry in ordered_entries:
            if entry.entry_id in seen_ids:
                if entry.entry_id not in reported_duplicate_ids:
                    reported_duplicate_ids.add(entry.entry_id)
                    conflicts.append(
                        ValidationConflict(
                            conflict_type=ConflictType.INVALID_REFERENCE,
                            message=f"Duplicate entry_id '{entry.entry_id}' found in timetable.",
                            involved_entry_ids=[entry.entry_id],
                        )
                    )
            else:
                seen_ids.add(entry.entry_id)
            conflicts.extend(self.check_entry_references(entry, ds))
            conflicts.extend(self.check_instructor_availability(entry, ds))
            conflicts.extend(self.check_room_suitability(entry, ds))

        conflicts.extend(self.check_interval_overlaps(ordered_entries, ds))
        return conflicts

    def validate_changes(
        self,
        tt: Timetable,
        changed_entries: list[ScheduleEntry],
        ds: SchoolDataset,
    ) -> list[ValidationConflict]:
        """Validate proposed entry additions/updates on a cloned timetable."""
        if not changed_entries:
            return []

        cloned = tt.clone()
        changed_ids: set[str] = set()
        for entry in changed_entries:
            changed_ids.add(entry.entry_id)
            if cloned.get_entry(entry.entry_id) is not None:
                cloned.update_entry(entry.entry_id, entry)
            else:
                cloned.add_entry(entry)

        all_conflicts = self.validate_timetable(cloned, ds)
        return [
            conflict
            for conflict in all_conflicts
            if any(eid in changed_ids for eid in conflict.involved_entry_ids)
        ]

    def validate_proposed_change(
        self, tt: Timetable, entry: ScheduleEntry, ds: SchoolDataset
    ) -> list[ValidationConflict]:
        """Validate a single proposed entry change against the existing timetable."""
        return self.validate_changes(tt, [entry], ds)

    def check_entry_references(
        self, entry: ScheduleEntry, ds: SchoolDataset
    ) -> list[ValidationConflict]:
        """Verify foreign-key references and slot-duration type compatibility."""
        conflicts: list[ValidationConflict] = []

        course = ds.get_course(entry.course_code)
        if course is None:
            conflicts.append(
                ValidationConflict(
                    conflict_type=ConflictType.INVALID_REFERENCE,
                    message=(
                        f"Invalid reference: entry '{entry.entry_id}' references "
                        f"unknown course '{entry.course_code}'."
                    ),
                    involved_entry_ids=[entry.entry_id],
                )
            )
        else:
            section = ds.get_section(course.section_id)
            if section is None:
                conflicts.append(
                    ValidationConflict(
                        conflict_type=ConflictType.INVALID_REFERENCE,
                        message=(
                            f"Invalid reference: course '{course.course_code}' in entry "
                            f"'{entry.entry_id}' references unknown section "
                            f"'{course.section_id}'."
                        ),
                        involved_entry_ids=[entry.entry_id],
                    )
                )

        instructor = ds.get_instructor(entry.instructor_id)
        if instructor is None:
            conflicts.append(
                ValidationConflict(
                    conflict_type=ConflictType.INVALID_REFERENCE,
                    message=(
                        f"Invalid reference: entry '{entry.entry_id}' references "
                        f"unknown instructor '{entry.instructor_id}'."
                    ),
                    involved_entry_ids=[entry.entry_id],
                )
            )

        room = ds.get_room(entry.room_id)
        if room is None:
            conflicts.append(
                ValidationConflict(
                    conflict_type=ConflictType.INVALID_REFERENCE,
                    message=(
                        f"Invalid reference: entry '{entry.entry_id}' references "
                        f"unknown room '{entry.room_id}'."
                    ),
                    involved_entry_ids=[entry.entry_id],
                )
            )

        slot = ds.get_slot(entry.slot_id)
        if slot is None:
            conflicts.append(
                ValidationConflict(
                    conflict_type=ConflictType.INVALID_REFERENCE,
                    message=(
                        f"Invalid reference: entry '{entry.entry_id}' references "
                        f"unknown time slot '{entry.slot_id}'."
                    ),
                    involved_entry_ids=[entry.entry_id],
                )
            )

        if course is not None and slot is not None:
            if course.session_duration_slots > 1 and not slot.is_lab_block:
                conflicts.append(
                    ValidationConflict(
                        conflict_type=ConflictType.SLOT_TYPE_MISMATCH,
                        message=(
                            f"Slot type mismatch: {course.course_code} requires a multi-slot "
                            f"lab block (session_duration_slots={course.session_duration_slots}), "
                            f"but was placed in standard slot {slot.slot_id} "
                            f"({slot.day} {slot.format_label()})."
                        ),
                        involved_entry_ids=[entry.entry_id],
                    )
                )
            elif course.session_duration_slots == 1 and slot.is_lab_block:
                conflicts.append(
                    ValidationConflict(
                        conflict_type=ConflictType.SLOT_TYPE_MISMATCH,
                        message=(
                            f"Slot type mismatch: {course.course_code} requires a standard "
                            f"single-period slot, but was placed in lab block {slot.slot_id} "
                            f"({slot.day} {slot.format_label()})."
                        ),
                        involved_entry_ids=[entry.entry_id],
                    )
                )

        return conflicts

    def check_instructor_availability(
        self, entry: ScheduleEntry, ds: SchoolDataset
    ) -> list[ValidationConflict]:
        """Verify the assigned instructor is available during the entry's time slot."""
        instructor = ds.get_instructor(entry.instructor_id)
        slot = ds.get_slot(entry.slot_id)
        if instructor is None or slot is None:
            return []

        if instructor.is_available(slot):
            return []

        course = ds.get_course(entry.course_code)
        course_label = course.course_code if course is not None else entry.course_code
        return [
            ValidationConflict(
                conflict_type=ConflictType.INSTRUCTOR_UNAVAILABLE,
                message=(
                    f"Instructor unavailable: {instructor.display_name()} is not available "
                    f"for {course_label} on {slot.day} {slot.format_label()}."
                ),
                involved_entry_ids=[entry.entry_id],
            )
        ]

    def check_room_suitability(
        self, entry: ScheduleEntry, ds: SchoolDataset
    ) -> list[ValidationConflict]:
        """Verify room seating capacity and Lecture/Lab room type compatibility."""
        course = ds.get_course(entry.course_code)
        room = ds.get_room(entry.room_id)
        if course is None or room is None:
            return []
        section = ds.get_section(course.section_id)
        if section is None:
            return []

        conflicts: list[ValidationConflict] = []
        if not room.meets_capacity(section.student_count):
            conflicts.append(
                ValidationConflict(
                    conflict_type=ConflictType.ROOM_CAPACITY,
                    message=(
                        f"Room capacity exceeded: {room.room_number} (capacity {room.capacity}) "
                        f"is too small for {section.display_name()} "
                        f"({section.student_count} students) in {course.course_code}."
                    ),
                    involved_entry_ids=[entry.entry_id],
                )
            )

        is_lab_room = isinstance(room, LabRoom)
        if course.requires_lab and not is_lab_room:
            conflicts.append(
                ValidationConflict(
                    conflict_type=ConflictType.ROOM_TYPE_MISMATCH,
                    message=(
                        f"Room type mismatch: practical course {course.course_code} requires "
                        f"a Lab room, cannot be scheduled in {room.room_type} room "
                        f"{room.room_number}."
                    ),
                    involved_entry_ids=[entry.entry_id],
                )
            )
        elif not course.requires_lab and is_lab_room and not room.allow_theory:
            conflicts.append(
                ValidationConflict(
                    conflict_type=ConflictType.ROOM_TYPE_MISMATCH,
                    message=(
                        f"Room type mismatch: theory course {course.course_code} cannot be "
                        f"scheduled in lab room {room.room_number} (allow_theory is False)."
                    ),
                    involved_entry_ids=[entry.entry_id],
                )
            )

        return conflicts

    def check_interval_overlaps(
        self, entries: list[ScheduleEntry], ds: SchoolDataset
    ) -> list[ValidationConflict]:
        """Detect same-day minute-interval overlaps for instructors, rooms, and sections."""
        by_day: dict[str, list[tuple[TimeSlot, ScheduleEntry]]] = defaultdict(list)
        for entry in entries:
            slot = ds.get_slot(entry.slot_id)
            if slot is not None:
                by_day[slot.day].append((slot, entry))

        conflicts: list[ValidationConflict] = []
        for day in DAYS:
            day_items = by_day.get(day)
            if not day_items or len(day_items) < 2:
                continue

            day_items.sort(
                key=lambda item: (
                    item[0].start_minutes,
                    item[0].end_minutes,
                    item[1].entry_id,
                )
            )

            count = len(day_items)
            for i in range(count):
                slot_a, entry_a = day_items[i]
                for j in range(i + 1, count):
                    slot_b, entry_b = day_items[j]
                    # Sorted by start_minutes: once slot_b starts at/after slot_a ends,
                    # no later entry on this day can overlap slot_a.
                    if slot_b.start_minutes >= slot_a.end_minutes:
                        break
                    if not slot_a.overlaps(slot_b):
                        continue

                    involved = [entry_a.entry_id, entry_b.entry_id]
                    time_a = f"{slot_a.day} {slot_a.format_label()}"
                    time_b = f"{slot_b.day} {slot_b.format_label()}"

                    if entry_a.instructor_id and entry_a.instructor_id == entry_b.instructor_id:
                        inst = ds.get_instructor(entry_a.instructor_id)
                        inst_label = (
                            inst.display_name() if inst is not None else entry_a.instructor_id
                        )
                        conflicts.append(
                            ValidationConflict(
                                conflict_type=ConflictType.INSTRUCTOR_OVERLAP,
                                message=(
                                    f"Instructor overlap: {inst_label} is scheduled for "
                                    f"{entry_a.course_code} ({time_a}) and "
                                    f"{entry_b.course_code} ({time_b})."
                                ),
                                involved_entry_ids=involved,
                            )
                        )

                    if entry_a.room_id and entry_a.room_id == entry_b.room_id:
                        room = ds.get_room(entry_a.room_id)
                        room_label = room.room_number if room is not None else entry_a.room_id
                        conflicts.append(
                            ValidationConflict(
                                conflict_type=ConflictType.ROOM_OVERLAP,
                                message=(
                                    f"Room overlap: {room_label} is double-booked for "
                                    f"{entry_a.course_code} ({time_a}) and "
                                    f"{entry_b.course_code} ({time_b})."
                                ),
                                involved_entry_ids=involved,
                            )
                        )

                    sec_a = entry_a.section_code(ds)
                    sec_b = entry_b.section_code(ds)
                    if sec_a and sec_a == sec_b:
                        sec = ds.get_section(sec_a)
                        sec_label = sec.display_name() if sec is not None else sec_a
                        conflicts.append(
                            ValidationConflict(
                                conflict_type=ConflictType.SECTION_OVERLAP,
                                message=(
                                    f"Section overlap: {sec_label} has "
                                    f"{entry_a.course_code} ({time_a}) and "
                                    f"{entry_b.course_code} ({time_b})."
                                ),
                                involved_entry_ids=involved,
                            )
                        )

        return conflicts
