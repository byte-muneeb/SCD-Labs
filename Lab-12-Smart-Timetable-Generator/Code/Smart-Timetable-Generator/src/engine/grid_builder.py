"""Qt-free weekly timetable grid and UIT course legend view-model builder."""

from __future__ import annotations

from dataclasses import dataclass, field

from src.models.timeslot import DAY_ORDER, minutes_to_label
from src.models.timetable import ScheduleEntry, SchoolDataset, Timetable

_VALID_FILTER_MODES = frozenset({"SECTION", "INSTRUCTOR", "ROOM", "ALL"})


@dataclass
class GridColumn:
    """Single time-interval column in the weekly timetable grid."""

    start_minutes: int
    end_minutes: int
    label: str
    is_lab_block: bool


@dataclass
class GridCell:
    """Entries and formatted text blocks for one (day, column_index) cell."""

    day: str
    column_index: int
    entries: list[ScheduleEntry] = field(default_factory=list)
    texts: list[str] = field(default_factory=list)


@dataclass
class TimetableGrid:
    """Complete view-model for rendering a UIT-style weekly timetable grid."""

    title: str
    subtitle: str
    columns: list[GridColumn]
    days: list[str]
    cells: dict[tuple[str, int], GridCell]


@dataclass
class LegendRow:
    """Row in the UIT Theory/Practical summary legend table."""

    course_no: str
    course_name: str
    credit_hours: str
    kind: str
    faculty: str
    category: str


def format_cell_text(
    entry: ScheduleEntry, ds: SchoolDataset, include_section: bool = False
) -> str:
    """Format a schedule entry as UIT-style multi-line cell text."""
    course = ds.get_course(entry.course_code)
    inst = ds.get_instructor(entry.instructor_id)
    room = ds.get_room(entry.room_id)

    title_line = (
        f"{course.title} ({course.course_code})" if course is not None else entry.course_code
    )
    inst_line = inst.display_name() if inst is not None else entry.instructor_id
    room_line = room.room_number if room is not None else entry.room_id

    lines = [title_line, inst_line, room_line]

    if include_section:
        section_id = course.section_id if course is not None else ""
        section = ds.get_section(section_id) if section_id else None
        if section is not None:
            lines.append(section.display_name())
        elif section_id:
            lines.append(section_id)

    offering_tag = entry.offering_tag or (course.offering_code if course is not None else "")
    if offering_tag:
        lines.append(offering_tag)

    return "\n".join(lines)


def build_grid(
    tt: Timetable,
    ds: SchoolDataset,
    filter_mode: str = "SECTION",
    filter_id: str = "",
    include_empty_days: bool = True,
) -> TimetableGrid:
    """Build a TimetableGrid view-model filtered by section, instructor, room, or all."""
    mode = (filter_mode or "SECTION").strip().upper()
    if mode not in _VALID_FILTER_MODES:
        raise ValueError(
            f"Invalid filter_mode {filter_mode!r}; expected one of {sorted(_VALID_FILTER_MODES)}"
        )

    if mode == "SECTION":
        filtered_entries = tt.filter_by_section(filter_id, ds)
        section = ds.get_section(filter_id)
        subtitle = section.display_name() if section is not None else filter_id
    elif mode == "INSTRUCTOR":
        filtered_entries = tt.filter_by_instructor(filter_id)
        inst = ds.get_instructor(filter_id)
        inst_label = inst.display_name() if inst is not None else filter_id
        subtitle = f"Instructor: {inst_label}"
    elif mode == "ROOM":
        filtered_entries = tt.filter_by_room(filter_id)
        room = ds.get_room(filter_id)
        room_label = room.room_number if room is not None else filter_id
        subtitle = f"Room: {room_label}"
    else:
        filtered_entries = list(tt.entries)
        subtitle = "All Sections"

    spans: dict[tuple[int, int], bool] = {}
    for slot in ds.timeslots.values():
        key = (slot.start_minutes, slot.end_minutes)
        spans[key] = spans.get(key, False) or slot.is_lab_block

    columns = [
        GridColumn(
            start_minutes=start,
            end_minutes=end,
            label=f"{minutes_to_label(start)} - {minutes_to_label(end)}",
            is_lab_block=spans[(start, end)],
        )
        for start, end in sorted(spans)
    ]
    col_by_span = {(col.start_minutes, col.end_minutes): idx for idx, col in enumerate(columns)}

    if include_empty_days:
        days = ds.days()
    else:
        active_days = {
            slot.day
            for entry in filtered_entries
            if (slot := ds.get_slot(entry.slot_id)) is not None
        }
        days = sorted(active_days, key=lambda day: DAY_ORDER[day])

    cells: dict[tuple[str, int], GridCell] = {
        (day, col_idx): GridCell(day=day, column_index=col_idx)
        for day in days
        for col_idx in range(len(columns))
    }

    include_section = mode != "SECTION"
    ordered_entries = sorted(
        filtered_entries, key=lambda e: (e.course_code, e.entry_id)
    )
    for entry in ordered_entries:
        slot = ds.get_slot(entry.slot_id)
        if slot is None:
            continue
        col_idx = col_by_span.get((slot.start_minutes, slot.end_minutes))
        if col_idx is None:
            continue
        cell = cells.get((slot.day, col_idx))
        if cell is None:
            cell = GridCell(day=slot.day, column_index=col_idx)
            cells[(slot.day, col_idx)] = cell
        cell.entries.append(entry)
        cell.texts.append(format_cell_text(entry, ds, include_section=include_section))

    return TimetableGrid(
        title=f"Time Table: {tt.term_name}",
        subtitle=subtitle,
        columns=columns,
        days=days,
        cells=cells,
    )


def build_legend(
    tt: Timetable, ds: SchoolDataset, section_id: str = ""
) -> list[LegendRow]:
    """Build sorted Theory/Practical summary legend rows for a section or timetable."""
    if section_id:
        courses = [c for c in ds.courses.values() if c.section_id == section_id]
    else:
        seen_codes = {entry.course_code for entry in tt.entries}
        courses = [ds.courses[code] for code in seen_codes if code in ds.courses]

    courses.sort(key=lambda c: (0 if not c.requires_lab else 1, c.course_code))

    rows: list[LegendRow] = []
    for course in courses:
        inst = ds.get_instructor(course.assigned_instructor_id)
        rows.append(
            LegendRow(
                course_no=course.course_code,
                course_name=course.title,
                credit_hours=course.credit_label(),
                kind=course.kind_label(),
                faculty=inst.display_name() if inst is not None else "",
                category="Practical" if course.requires_lab else "Theory",
            )
        )
    return rows
