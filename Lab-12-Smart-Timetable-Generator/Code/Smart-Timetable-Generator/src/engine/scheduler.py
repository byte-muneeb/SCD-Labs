"""Deterministic backtracking and soft-heuristic timetable scheduler."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from src.engine.scoring import soft_score
from src.engine.validator import ConflictValidator
from src.models.classroom import Classroom
from src.models.entities import Course
from src.models.enums import TimetableStatus
from src.models.timeslot import DAY_ORDER, TimeSlot
from src.models.timetable import ScheduleEntry, SchoolDataset, Timetable, ValidationConflict


@dataclass
class ScheduleResult:
    """Outcome of a timetable generation run."""

    timetable: Timetable
    unscheduled: list[str]
    conflicts: list[ValidationConflict]
    score: int
    steps: int

    @property
    def success(self) -> bool:
        """Return True iff every session was scheduled with zero conflicts."""
        return not self.unscheduled and not self.conflicts


@dataclass(frozen=True)
class _SessionVar:
    course: Course
    session_idx: int
    is_lab: bool
    student_count: int
    domain: tuple[tuple[str, str], ...]


def _intervals_overlap(intervals: list[tuple[int, int]], start: int, end: int) -> bool:
    for existing_start, existing_end in intervals:
        if existing_start < end and start < existing_end:
            return True
    return False


def _is_friday_jummah_break(slot: TimeSlot) -> bool:
    """Return True if slot overlaps Friday Jummah prayer break (12:30-02:25)."""
    return slot.day == "Friday" and slot.start_minutes < 870 and slot.end_minutes > 750


class Scheduler:
    """Deterministic constraint-satisfaction scheduler with soft-score heuristics."""

    def __init__(
        self,
        validator: ConflictValidator | None = None,
        max_backtrack_steps: int = 50000,
    ) -> None:
        self.validator = validator or ConflictValidator()
        self.max_backtrack_steps = max_backtrack_steps

    def generate(
        self,
        ds: SchoolDataset,
        term_name: str = "Fall 2026",
        timetable_id: str | None = None,
    ) -> Timetable:
        """Generate and return a Timetable for the given dataset."""
        return self.generate_with_report(
            ds, term_name=term_name, timetable_id=timetable_id
        ).timetable

    def generate_with_report(
        self,
        ds: SchoolDataset,
        term_name: str = "Fall 2026",
        timetable_id: str | None = None,
    ) -> ScheduleResult:
        """Generate a Timetable and return full diagnostics, score, and conflicts."""
        resolved_id = timetable_id
        if not resolved_id:
            slug = "".join(ch for ch in term_name.upper() if ch.isalnum()) or "GENERATED"
            resolved_id = f"TT-{slug}"

        tt = Timetable(
            timetable_id=resolved_id,
            term_name=term_name,
            status=TimetableStatus.DRAFT,
        )

        slot_map: dict[str, TimeSlot] = dict(ds.timeslots)
        room_map: dict[str, Classroom] = dict(ds.classrooms)

        all_vars: list[_SessionVar] = []
        empty_domain_reasons: list[str] = []

        for course_code in sorted(ds.courses):
            course = ds.courses[course_code]
            instructor = ds.get_instructor(course.assigned_instructor_id)
            section = ds.get_section(course.section_id)
            is_lab = course.requires_lab or course.session_duration_slots > 1
            student_count = section.student_count if section is not None else 0

            domain_pairs: list[tuple[str, str]] = []
            if instructor is not None and section is not None:
                valid_slots = [
                    slot
                    for slot in slot_map.values()
                    if (
                        slot.is_lab_block
                        if course.session_duration_slots > 1
                        else not slot.is_lab_block
                    )
                    and instructor.is_available(slot)
                ]
                valid_rooms = [
                    room
                    for room in room_map.values()
                    if room.can_host(course, section)
                ]
                valid_slots.sort(
                    key=lambda s: (DAY_ORDER[s.day], s.start_minutes, s.end_minutes, s.slot_id)
                )
                valid_rooms.sort(
                    key=lambda r: (
                        (0 if r.room_type == "Lecture" else 1) if not is_lab else 0,
                        r.room_number,
                        r.room_id,
                    )
                )
                domain_pairs = [
                    (slot.slot_id, room.room_id)
                    for slot in valid_slots
                    for room in valid_rooms
                ]

            domain_tuple = tuple(domain_pairs)
            for session_idx in range(1, course.weekly_sessions + 1):
                var = _SessionVar(
                    course=course,
                    session_idx=session_idx,
                    is_lab=is_lab,
                    student_count=student_count,
                    domain=domain_tuple,
                )
                if not domain_tuple:
                    if instructor is None:
                        reason = f"unknown instructor '{course.assigned_instructor_id}'"
                    elif section is None:
                        reason = f"unknown section '{course.section_id}'"
                    else:
                        reason = (
                            "no (slot, room) satisfies instructor availability, "
                            "slot type, and room constraints"
                        )
                    empty_domain_reasons.append(
                        f"{course.course_code} session {session_idx}: {reason}"
                    )
                else:
                    all_vars.append(var)

        all_vars.sort(
            key=lambda v: (
                0 if v.is_lab else 1,
                len(v.domain),
                -v.student_count,
                v.course.course_code,
                v.session_idx,
            )
        )

        inst_busy: dict[tuple[str, str], list[tuple[int, int]]] = defaultdict(list)
        room_busy: dict[tuple[str, str], list[tuple[int, int]]] = defaultdict(list)
        sec_busy: dict[tuple[str, str], list[tuple[int, int]]] = defaultdict(list)
        day_load: dict[str, int] = defaultdict(int)
        placed_by_course: dict[str, list[tuple[TimeSlot, str]]] = defaultdict(list)
        assignments: list[tuple[_SessionVar, str, str] | None] = [None] * len(all_vars)

        steps = 0

        def _ranked_candidates(var: _SessionVar) -> list[tuple[str, str, TimeSlot]]:
            course = var.course
            siblings = placed_by_course.get(course.course_code, ())
            candidates: list[
                tuple[tuple[int, int, int, int, int, int, int, int, str, str, str], str, str, TimeSlot]
            ] = []
            for slot_id, room_id in var.domain:
                slot = slot_map[slot_id]
                span = (slot.start_minutes, slot.end_minutes)
                if _intervals_overlap(
                    inst_busy[(course.assigned_instructor_id, slot.day)], *span
                ):
                    continue
                if _intervals_overlap(room_busy[(room_id, slot.day)], *span):
                    continue
                if _intervals_overlap(sec_busy[(course.section_id, slot.day)], *span):
                    continue

                is_adjacent = any(
                    sib_slot.day == slot.day
                    and (
                        0 <= slot.start_minutes - sib_slot.end_minutes <= 10
                        or 0 <= sib_slot.start_minutes - slot.end_minutes <= 10
                    )
                    for sib_slot, _ in siblings
                )
                same_room = any(sib_room == room_id for _, sib_room in siblings)
                room = room_map[room_id]
                jummah_penalty = 1 if _is_friday_jummah_break(slot) else 0
                room_type_pref = 0 if (var.is_lab or room.room_type == "Lecture") else 1
                sec_day_count = len(sec_busy.get((course.section_id, slot.day), ()))
                compact_day_pref = 0 if (0 < sec_day_count < 6) else 1
                day_balance = day_load[slot.day] // 8
                rank_key = (
                    jummah_penalty,
                    0 if is_adjacent else 1,
                    0 if same_room else 1,
                    room_type_pref,
                    compact_day_pref,
                    day_balance if not is_adjacent else 0,
                    DAY_ORDER[slot.day],
                    slot.start_minutes,
                    room.room_number,
                    slot_id,
                    room_id,
                )
                candidates.append((rank_key, slot_id, room_id, slot))

            candidates.sort(key=lambda item: item[0])
            return [(slot_id, room_id, slot) for _, slot_id, room_id, slot in candidates]

        def _place(idx: int, var: _SessionVar, slot_id: str, room_id: str, slot: TimeSlot) -> None:
            span = (slot.start_minutes, slot.end_minutes)
            inst_busy[(var.course.assigned_instructor_id, slot.day)].append(span)
            room_busy[(room_id, slot.day)].append(span)
            sec_busy[(var.course.section_id, slot.day)].append(span)
            day_load[slot.day] += 1
            placed_by_course[var.course.course_code].append((slot, room_id))
            assignments[idx] = (var, slot_id, room_id)

        def _unplace(idx: int, var: _SessionVar, room_id: str, slot: TimeSlot) -> None:
            inst_busy[(var.course.assigned_instructor_id, slot.day)].pop()
            room_busy[(room_id, slot.day)].pop()
            sec_busy[(var.course.section_id, slot.day)].pop()
            day_load[slot.day] -= 1
            placed_by_course[var.course.course_code].pop()
            assignments[idx] = None

        def _backtrack(idx: int) -> bool:
            nonlocal steps
            if idx == len(all_vars):
                return True
            if steps >= self.max_backtrack_steps:
                return False

            var = all_vars[idx]
            for slot_id, room_id, slot in _ranked_candidates(var):
                if steps >= self.max_backtrack_steps:
                    return False
                steps += 1
                _place(idx, var, slot_id, room_id, slot)
                if _backtrack(idx + 1):
                    return True
                _unplace(idx, var, room_id, slot)
            return False

        solved = _backtrack(0)
        unscheduled: list[str] = list(empty_domain_reasons)

        if not solved:
            inst_busy.clear()
            room_busy.clear()
            sec_busy.clear()
            day_load.clear()
            placed_by_course.clear()
            assignments = [None] * len(all_vars)

            for idx, var in enumerate(all_vars):
                candidates = _ranked_candidates(var)
                if candidates:
                    slot_id, room_id, slot = candidates[0]
                    _place(idx, var, slot_id, room_id, slot)
                else:
                    unscheduled.append(
                        f"{var.course.course_code} session {var.session_idx}: "
                        "no conflict-free (slot, room) available"
                    )

        placed_items = [item for item in assignments if item is not None]
        placed_items.sort(
            key=lambda item: (
                DAY_ORDER[slot_map[item[1]].day],
                slot_map[item[1]].start_minutes,
                item[0].course.section_id,
                item[0].course.course_code,
                item[0].session_idx,
            )
        )

        for index, (var, slot_id, room_id) in enumerate(placed_items, start=1):
            course = var.course
            tt.add_entry(
                ScheduleEntry(
                    entry_id=f"ENT-{index:03d}",
                    course_code=course.course_code,
                    instructor_id=course.assigned_instructor_id,
                    room_id=room_id,
                    slot_id=slot_id,
                    offering_tag=course.offering_code,
                    is_locked=False,
                )
            )

        conflicts = self.validator.validate_timetable(tt, ds)
        score = soft_score(tt, ds)
        tt.add_audit(
            "SCHEDULER",
            "GENERATE",
            f"Generated {len(tt.entries)} entries "
            f"({len(unscheduled)} unscheduled, {len(conflicts)} conflicts)",
        )
        tt.status = (
            TimetableStatus.VALID
            if (not conflicts and not unscheduled)
            else TimetableStatus.INVALID
        )

        return ScheduleResult(
            timetable=tt,
            unscheduled=unscheduled,
            conflicts=conflicts,
            score=score,
            steps=steps,
        )
