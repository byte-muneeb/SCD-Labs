"""CSV exporter for UIT University timetables."""

from __future__ import annotations

import csv
from pathlib import Path

from src.export.base import TimetableExporter
from src.models.timeslot import DAY_ORDER, minutes_to_label
from src.models.timetable import ScheduleEntry, SchoolDataset, Timetable

CSV_HEADERS: tuple[str, ...] = (
    "Day",
    "Start",
    "End",
    "Course Code",
    "Course Title",
    "Type",
    "Section",
    "Instructor",
    "Short Code",
    "Room",
    "Offering Tag",
)


class CSVExporter(TimetableExporter):
    """Export timetable schedule entries to a UTF-8-BOM CSV file."""

    def __init__(self, delimiter: str = ",") -> None:
        """Initialize the CSV exporter with the given field delimiter."""
        if not delimiter or len(delimiter) != 1:
            raise ValueError(f"delimiter must be a single character, got {delimiter!r}")
        self.delimiter = delimiter

    def export(
        self,
        tt: Timetable,
        ds: SchoolDataset,
        out_path: Path | str,
        section_id: str = "",
    ) -> Path:
        """Write timetable rows sorted by day and start time to a CSV file."""
        dest = Path(out_path)
        dest.parent.mkdir(parents=True, exist_ok=True)

        entries: list[ScheduleEntry] = (
            tt.filter_by_section(section_id, ds) if section_id else list(tt.entries)
        )

        def _sort_key(entry: ScheduleEntry) -> tuple[int, int, int, str]:
            slot = ds.get_slot(entry.slot_id)
            if slot is None:
                return (99, 9999, 9999, entry.course_code)
            return (
                DAY_ORDER.get(slot.day, 99),
                slot.start_minutes,
                slot.end_minutes,
                entry.course_code,
            )

        sorted_entries = sorted(entries, key=_sort_key)

        with dest.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle, delimiter=self.delimiter)
            writer.writerow(CSV_HEADERS)
            for entry in sorted_entries:
                writer.writerow(self._build_row(entry, ds))

        return dest

    @staticmethod
    def _build_row(entry: ScheduleEntry, ds: SchoolDataset) -> list[str]:
        """Convert a ScheduleEntry into a formatted CSV row."""
        slot = ds.get_slot(entry.slot_id)
        course = ds.get_course(entry.course_code)
        instructor = ds.get_instructor(entry.instructor_id)
        room = ds.get_room(entry.room_id)
        sec_id = entry.section_code(ds)
        section = ds.get_section(sec_id) if sec_id else None

        day = slot.day if slot is not None else ""
        start = minutes_to_label(slot.start_minutes) if slot is not None else ""
        end = minutes_to_label(slot.end_minutes) if slot is not None else ""
        title = course.title if course is not None else ""
        kind = course.kind_label() if course is not None else ""
        section_label = section.display_name() if section is not None else sec_id
        instructor_name = (
            instructor.full_name if instructor is not None else entry.instructor_id
        )
        short_code = instructor.short_code if instructor is not None else ""
        room_label = room.room_number if room is not None else entry.room_id
        offering_tag = entry.offering_tag or (
            course.offering_code if course is not None else ""
        )

        return [
            day,
            start,
            end,
            entry.course_code,
            title,
            kind,
            section_label,
            instructor_name,
            short_code,
            room_label,
            offering_tag,
        ]
