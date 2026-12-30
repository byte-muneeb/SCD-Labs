"""Soft-constraint scoring utilities shared by Scheduler and AI Assistant."""

from __future__ import annotations

from collections import defaultdict

from src.models.timeslot import TimeSlot
from src.models.timetable import ScheduleEntry, SchoolDataset, Timetable


def _day_gaps(intervals: list[tuple[int, int]]) -> list[int]:
    """Return positive idle minute gaps between consecutive merged intervals on a day."""
    if len(intervals) < 2:
        return []
    ordered = sorted(intervals)
    gaps: list[int] = []
    current_max_end = ordered[0][1]
    for start, end in ordered[1:]:
        if start > current_max_end:
            gaps.append(start - current_max_end)
        if end > current_max_end:
            current_max_end = end
    return gaps


def section_gap_minutes(tt: Timetable, ds: SchoolDataset, section_id: str) -> int:
    """Compute total idle minutes between classes across all days for a section."""
    by_day: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for entry in tt.filter_by_section(section_id, ds):
        slot = ds.get_slot(entry.slot_id)
        if slot is not None:
            by_day[slot.day].append((slot.start_minutes, slot.end_minutes))

    return sum(gap for intervals in by_day.values() for gap in _day_gaps(intervals))


def soft_score(tt: Timetable, ds: SchoolDataset) -> int:
    """Compute the deterministic soft-constraint quality score for a timetable.

    - SC-01: +10 per same-course consecutive pair on the same day (gap <= 10 min)
    - SC-02: +5 per such consecutive pair sharing the same room
    - SC-03: -8 per idle 55-minute gap unit (gap_minutes // 55) in any section's day
    """
    score = 0

    by_course_day: dict[tuple[str, str], list[tuple[TimeSlot, ScheduleEntry]]] = defaultdict(
        list
    )
    section_day_intervals: dict[tuple[str, str], list[tuple[int, int]]] = defaultdict(list)

    for entry in tt.entries:
        slot = ds.get_slot(entry.slot_id)
        if slot is None:
            continue
        by_course_day[(entry.course_code, slot.day)].append((slot, entry))
        section_id = entry.section_code(ds)
        if section_id:
            section_day_intervals[(section_id, slot.day)].append(
                (slot.start_minutes, slot.end_minutes)
            )

    for items in by_course_day.values():
        if len(items) < 2:
            continue
        items.sort(
            key=lambda item: (
                item[0].start_minutes,
                item[0].end_minutes,
                item[1].entry_id,
            )
        )
        for idx in range(len(items) - 1):
            prev_slot, prev_entry = items[idx]
            curr_slot, curr_entry = items[idx + 1]
            gap = curr_slot.start_minutes - prev_slot.end_minutes
            if 0 <= gap <= 10:
                score += 10
                if prev_entry.room_id and prev_entry.room_id == curr_entry.room_id:
                    score += 5

    for intervals in section_day_intervals.values():
        for gap in _day_gaps(intervals):
            score -= 8 * (gap // 55)

    return score
