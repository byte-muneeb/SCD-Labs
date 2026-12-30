"""Timetable, ScheduleEntry, ValidationConflict, and SchoolDataset aggregate."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Iterable

from src.models.classroom import Classroom
from src.models.entities import (
    Course,
    Department,
    Instructor,
    IntegrityError,
    StudentSection,
)
from src.models.enums import ConflictType, TimetableStatus
from src.models.timeslot import DAYS, TimeSlot

VALID_AUDIT_SOURCES: frozenset[str] = frozenset(
    {"MANUAL", "AI_ASSISTANT", "SCHEDULER", "SYSTEM"}
)


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


@dataclass
class ScheduleEntry:
    """Single scheduled class session binding course, instructor, room, and slot."""

    entry_id: str
    course_code: str
    instructor_id: str
    room_id: str
    slot_id: str
    offering_tag: str = ""
    is_locked: bool = False

    def clone_with(self, **changes: Any) -> ScheduleEntry:
        """Return a copy of this entry with the specified attributes updated."""
        return replace(self, **changes)

    def section_code(self, dataset: SchoolDataset) -> str:
        """Return the section_id derived from this entry's course in the dataset."""
        course = dataset.get_course(self.course_code)
        return course.section_id if course is not None else ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize the schedule entry to a dictionary."""
        return {
            "entry_id": self.entry_id,
            "course_code": self.course_code,
            "instructor_id": self.instructor_id,
            "room_id": self.room_id,
            "slot_id": self.slot_id,
            "offering_tag": self.offering_tag,
            "is_locked": self.is_locked,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ScheduleEntry:
        """Deserialize a ScheduleEntry from a dictionary, ignoring unknown keys."""
        return cls(
            entry_id=str(data["entry_id"]),
            course_code=str(data["course_code"]),
            instructor_id=str(data["instructor_id"]),
            room_id=str(data["room_id"]),
            slot_id=str(data["slot_id"]),
            offering_tag=str(data.get("offering_tag", "")),
            is_locked=bool(data.get("is_locked", False)),
        )


@dataclass
class ValidationConflict:
    """Structured conflict record returned by ConflictValidator."""

    conflict_type: ConflictType
    message: str
    involved_entry_ids: list[str] = field(default_factory=list)
    severity: str = "ERROR"

    def __post_init__(self) -> None:
        if not isinstance(self.conflict_type, ConflictType):
            self.conflict_type = ConflictType(self.conflict_type)

    def format_report(self) -> str:
        """Format conflict as '[CONFLICT_TYPE] message'."""
        return f"[{self.conflict_type.value}] {self.message}"

    def to_dict(self) -> dict[str, Any]:
        """Serialize the validation conflict to a dictionary."""
        return {
            "conflict_type": self.conflict_type.value,
            "message": self.message,
            "involved_entry_ids": list(self.involved_entry_ids),
            "severity": self.severity,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ValidationConflict:
        """Deserialize a ValidationConflict from a dictionary, ignoring unknown keys."""
        return cls(
            conflict_type=ConflictType(data["conflict_type"]),
            message=str(data["message"]),
            involved_entry_ids=[str(eid) for eid in (data.get("involved_entry_ids") or [])],
            severity=str(data.get("severity", "ERROR")),
        )


@dataclass
class Timetable:
    """A full term timetable with entries, lifecycle status, and audit history."""

    timetable_id: str
    term_name: str
    status: TimetableStatus = TimetableStatus.DRAFT
    last_modified: str = field(default_factory=_now_iso)
    entries: list[ScheduleEntry] = field(default_factory=list)
    audit_log: list[dict[str, str]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not isinstance(self.status, TimetableStatus):
            self.status = TimetableStatus(self.status)
        if isinstance(self.last_modified, datetime):
            self.last_modified = self.last_modified.isoformat(timespec="seconds")

    def _touch(self) -> None:
        """Reset status to DRAFT and update last_modified on any entry mutation."""
        self.status = TimetableStatus.DRAFT
        self.last_modified = _now_iso()

    def add_entry(self, entry: ScheduleEntry) -> None:
        """Append a new ScheduleEntry, marking the timetable as DRAFT."""
        if self.get_entry(entry.entry_id) is not None:
            raise ValueError(f"Duplicate entry_id: {entry.entry_id!r}")
        self.entries.append(entry)
        self._touch()

    def update_entry(self, entry_id: str, updated: ScheduleEntry) -> None:
        """Replace an existing entry by entry_id, marking the timetable as DRAFT."""
        for idx, existing in enumerate(self.entries):
            if existing.entry_id == entry_id:
                if updated.entry_id != entry_id and self.get_entry(updated.entry_id) is not None:
                    raise ValueError(f"Duplicate entry_id: {updated.entry_id!r}")
                self.entries[idx] = updated
                self._touch()
                return
        raise KeyError(f"Unknown entry_id: {entry_id!r}")

    def remove_entry(self, entry_id: str) -> ScheduleEntry:
        """Remove an existing entry by entry_id, marking the timetable as DRAFT."""
        for idx, existing in enumerate(self.entries):
            if existing.entry_id == entry_id:
                removed = self.entries.pop(idx)
                self._touch()
                return removed
        raise KeyError(f"Unknown entry_id: {entry_id!r}")

    def get_entry(self, entry_id: str) -> ScheduleEntry | None:
        """Return the ScheduleEntry matching entry_id, or None if missing."""
        for entry in self.entries:
            if entry.entry_id == entry_id:
                return entry
        return None

    def filter_by_section(
        self, section_id: str, ds: SchoolDataset
    ) -> list[ScheduleEntry]:
        """Return entries whose course belongs to section_id."""
        return [e for e in self.entries if e.section_code(ds) == section_id]

    def filter_by_instructor(self, instructor_id: str) -> list[ScheduleEntry]:
        """Return entries taught by instructor_id."""
        return [e for e in self.entries if e.instructor_id == instructor_id]

    def filter_by_room(self, room_id: str) -> list[ScheduleEntry]:
        """Return entries hosted in room_id."""
        return [e for e in self.entries if e.room_id == room_id]

    def add_audit(self, source: str, action: str, summary: str) -> dict[str, str]:
        """Append a structured audit log entry and return it."""
        if source not in VALID_AUDIT_SOURCES:
            raise ValueError(
                f"Invalid audit source {source!r}; expected one of {sorted(VALID_AUDIT_SOURCES)}"
            )
        record = {
            "timestamp": _now_iso(),
            "source": source,
            "action": action,
            "summary": summary,
        }
        self.audit_log.append(record)
        return record

    def clone(self) -> Timetable:
        """Return a deep copy of this timetable."""
        return copy.deepcopy(self)

    def to_dict(self) -> dict[str, Any]:
        """Serialize the timetable matching the timetables.json schema."""
        return {
            "timetable_id": self.timetable_id,
            "term_name": self.term_name,
            "status": (
                self.status.value
                if isinstance(self.status, TimetableStatus)
                else str(self.status)
            ),
            "last_modified": self.last_modified,
            "entries": [entry.to_dict() for entry in self.entries],
            "audit_log": [dict(item) for item in self.audit_log],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Timetable:
        """Deserialize a Timetable from a dictionary, ignoring unknown keys."""
        raw_entries = data.get("entries") or []
        entries = [
            e if isinstance(e, ScheduleEntry) else ScheduleEntry.from_dict(e)
            for e in raw_entries
        ]
        raw_audit = data.get("audit_log") or []
        audit_log = [dict(item) for item in raw_audit]
        status_raw = data.get("status", TimetableStatus.DRAFT.value)
        status = (
            status_raw
            if isinstance(status_raw, TimetableStatus)
            else TimetableStatus(status_raw)
        )
        return cls(
            timetable_id=str(data["timetable_id"]),
            term_name=str(data["term_name"]),
            status=status,
            last_modified=str(data.get("last_modified") or _now_iso()),
            entries=entries,
            audit_log=audit_log,
        )


@dataclass
class SchoolDataset:
    """In-memory aggregate of all university reference collections."""

    departments: dict[str, Department] = field(default_factory=dict)
    instructors: dict[str, Instructor] = field(default_factory=dict)
    classrooms: dict[str, Classroom] = field(default_factory=dict)
    sections: dict[str, StudentSection] = field(default_factory=dict)
    timeslots: dict[str, TimeSlot] = field(default_factory=dict)
    courses: dict[str, Course] = field(default_factory=dict)
    schema_version: str = "1.0"
    updated_at: str = field(default_factory=_now_iso)

    def _touch(self) -> None:
        self.updated_at = _now_iso()

    def get_course(self, course_code: str) -> Course | None:
        """Return Course by code, or None if missing."""
        return self.courses.get(course_code)

    def get_instructor(self, instructor_id: str) -> Instructor | None:
        """Return Instructor by id, or None if missing."""
        return self.instructors.get(instructor_id)

    def get_room(self, room_id: str) -> Classroom | None:
        """Return Classroom by id, or None if missing."""
        return self.classrooms.get(room_id)

    def get_slot(self, slot_id: str) -> TimeSlot | None:
        """Return TimeSlot by id, or None if missing."""
        return self.timeslots.get(slot_id)

    def get_section(self, section_id: str) -> StudentSection | None:
        """Return StudentSection by id, or None if missing."""
        return self.sections.get(section_id)

    def get_department(self, dept_code: str) -> Department | None:
        """Return Department by code, or None if missing."""
        return self.departments.get(dept_code)

    def days(self) -> list[str]:
        """Return ordered days that have at least one configured TimeSlot."""
        present = {slot.day for slot in self.timeslots.values()}
        return [day for day in DAYS if day in present]

    def slots_for_day(self, day: str) -> list[TimeSlot]:
        """Return all TimeSlots on the given day sorted by start then end minutes."""
        return sorted(
            (slot for slot in self.timeslots.values() if slot.day == day),
            key=lambda s: (s.start_minutes, s.end_minutes, s.slot_id),
        )

    def faculty_count(self, dept_code: str) -> int:
        """Count instructors belonging to dept_code."""
        return sum(1 for inst in self.instructors.values() if inst.dept_code == dept_code)

    def course_count(self, dept_code: str) -> int:
        """Count courses offered by dept_code."""
        return sum(1 for course in self.courses.values() if course.dept_code == dept_code)

    def upsert_department(self, dept: Department) -> None:
        """Insert or update a Department."""
        self.departments[dept.dept_code] = dept
        self._touch()

    def upsert_instructor(self, instructor: Instructor) -> None:
        """Insert or update an Instructor."""
        self.instructors[instructor.instructor_id] = instructor
        self._touch()

    def upsert_classroom(self, classroom: Classroom) -> None:
        """Insert or update a Classroom."""
        self.classrooms[classroom.room_id] = classroom
        self._touch()

    def upsert_section(self, section: StudentSection) -> None:
        """Insert or update a StudentSection."""
        self.sections[section.section_id] = section
        self._touch()

    def upsert_timeslot(self, slot: TimeSlot) -> None:
        """Insert or update a TimeSlot."""
        self.timeslots[slot.slot_id] = slot
        self._touch()

    def upsert_course(self, course: Course) -> None:
        """Insert or update a Course."""
        self.courses[course.course_code] = course
        self._touch()

    # Convenience aliases matching get_room / get_slot naming
    upsert_room = upsert_classroom
    upsert_slot = upsert_timeslot
    get_classroom = get_room
    get_timeslot = get_slot

    def remove_department(
        self, dept_code: str, timetables: Iterable[Timetable] = ()
    ) -> Department:
        """Remove a Department if no instructors or courses reference it."""
        _ = timetables
        if dept_code not in self.departments:
            raise KeyError(f"Unknown department: {dept_code!r}")
        for inst in self.instructors.values():
            if inst.dept_code == dept_code:
                raise IntegrityError(
                    f"Cannot remove department '{dept_code}': referenced by instructor "
                    f"'{inst.instructor_id}' ({inst.full_name})."
                )
        for course in self.courses.values():
            if course.dept_code == dept_code:
                raise IntegrityError(
                    f"Cannot remove department '{dept_code}': referenced by course "
                    f"'{course.course_code}' ({course.title})."
                )
        removed = self.departments.pop(dept_code)
        self._touch()
        return removed

    def remove_instructor(
        self, instructor_id: str, timetables: Iterable[Timetable] = ()
    ) -> Instructor:
        """Remove an Instructor if no courses or timetable entries reference them."""
        if instructor_id not in self.instructors:
            raise KeyError(f"Unknown instructor: {instructor_id!r}")
        for course in self.courses.values():
            if course.assigned_instructor_id == instructor_id:
                raise IntegrityError(
                    f"Cannot remove instructor '{instructor_id}': assigned to course "
                    f"'{course.course_code}' ({course.title})."
                )
        for tt in timetables:
            for entry in tt.entries:
                if entry.instructor_id == instructor_id:
                    raise IntegrityError(
                        f"Cannot remove instructor '{instructor_id}': referenced by "
                        f"timetable '{tt.timetable_id}' entry '{entry.entry_id}'."
                    )
        removed = self.instructors.pop(instructor_id)
        self._touch()
        return removed

    def remove_classroom(
        self, room_id: str, timetables: Iterable[Timetable] = ()
    ) -> Classroom:
        """Remove a Classroom if no timetable entries reference it."""
        if room_id not in self.classrooms:
            raise KeyError(f"Unknown classroom: {room_id!r}")
        for tt in timetables:
            for entry in tt.entries:
                if entry.room_id == room_id:
                    raise IntegrityError(
                        f"Cannot remove classroom '{room_id}': referenced by "
                        f"timetable '{tt.timetable_id}' entry '{entry.entry_id}'."
                    )
        removed = self.classrooms.pop(room_id)
        self._touch()
        return removed

    def remove_section(
        self, section_id: str, timetables: Iterable[Timetable] = ()
    ) -> StudentSection:
        """Remove a StudentSection if no courses or timetable entries reference it."""
        if section_id not in self.sections:
            raise KeyError(f"Unknown section: {section_id!r}")
        for course in self.courses.values():
            if course.section_id == section_id:
                raise IntegrityError(
                    f"Cannot remove section '{section_id}': referenced by course "
                    f"'{course.course_code}' ({course.title})."
                )
        for tt in timetables:
            for entry in tt.entries:
                if entry.section_code(self) == section_id:
                    raise IntegrityError(
                        f"Cannot remove section '{section_id}': referenced by "
                        f"timetable '{tt.timetable_id}' entry '{entry.entry_id}'."
                    )
        removed = self.sections.pop(section_id)
        self._touch()
        return removed

    def remove_timeslot(
        self, slot_id: str, timetables: Iterable[Timetable] = ()
    ) -> TimeSlot:
        """Remove a TimeSlot if no timetable entries reference it."""
        if slot_id not in self.timeslots:
            raise KeyError(f"Unknown timeslot: {slot_id!r}")
        for tt in timetables:
            for entry in tt.entries:
                if entry.slot_id == slot_id:
                    raise IntegrityError(
                        f"Cannot remove time slot '{slot_id}': referenced by "
                        f"timetable '{tt.timetable_id}' entry '{entry.entry_id}'."
                    )
        removed = self.timeslots.pop(slot_id)
        self._touch()
        return removed

    def remove_course(
        self, course_code: str, timetables: Iterable[Timetable] = ()
    ) -> Course:
        """Remove a Course if no timetable entries reference it."""
        if course_code not in self.courses:
            raise KeyError(f"Unknown course: {course_code!r}")
        for tt in timetables:
            for entry in tt.entries:
                if entry.course_code == course_code:
                    raise IntegrityError(
                        f"Cannot remove course '{course_code}': referenced by "
                        f"timetable '{tt.timetable_id}' entry '{entry.entry_id}'."
                    )
        removed = self.courses.pop(course_code)
        self._touch()
        return removed

    remove_room = remove_classroom
    remove_slot = remove_timeslot

    def validate_integrity(self) -> list[str]:
        """Check foreign-key references across all dataset collections."""
        errors: list[str] = []
        for inst in self.instructors.values():
            if inst.dept_code not in self.departments:
                errors.append(
                    f"Instructor '{inst.instructor_id}' references unknown department "
                    f"'{inst.dept_code}'."
                )
        for course in self.courses.values():
            if course.dept_code not in self.departments:
                errors.append(
                    f"Course '{course.course_code}' references unknown department "
                    f"'{course.dept_code}'."
                )
            if course.assigned_instructor_id not in self.instructors:
                errors.append(
                    f"Course '{course.course_code}' references unknown instructor "
                    f"'{course.assigned_instructor_id}'."
                )
            if course.section_id not in self.sections:
                errors.append(
                    f"Course '{course.course_code}' references unknown section "
                    f"'{course.section_id}'."
                )
        return errors

    def to_dict(self) -> dict[str, Any]:
        """Serialize all dataset collections to a JSON-compatible dictionary."""
        return {
            "schema_version": self.schema_version,
            "updated_at": self.updated_at,
            "departments": [d.to_dict() for d in self.departments.values()],
            "instructors": [i.to_dict() for i in self.instructors.values()],
            "classrooms": [r.to_dict() for r in self.classrooms.values()],
            "sections": [s.to_dict() for s in self.sections.values()],
            "timeslots": [t.to_dict() for t in self.timeslots.values()],
            "courses": [c.to_dict() for c in self.courses.values()],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SchoolDataset:
        """Deserialize a SchoolDataset from a dictionary, ignoring unknown keys."""
        meta = data.get("metadata") or {}
        schema_version = str(
            data.get("schema_version") or meta.get("schema_version") or "1.0"
        )
        updated_at = str(data.get("updated_at") or meta.get("updated_at") or _now_iso())

        def _items(key: str) -> list[Any]:
            raw = data.get(key) or []
            if isinstance(raw, dict):
                return list(raw.values())
            return list(raw)

        departments: dict[str, Department] = {}
        for item in _items("departments"):
            obj = item if isinstance(item, Department) else Department.from_dict(item)
            departments[obj.dept_code] = obj

        instructors: dict[str, Instructor] = {}
        for item in _items("instructors"):
            obj = item if isinstance(item, Instructor) else Instructor.from_dict(item)
            instructors[obj.instructor_id] = obj

        classrooms: dict[str, Classroom] = {}
        for item in _items("classrooms"):
            obj = item if isinstance(item, Classroom) else Classroom.from_dict(item)
            classrooms[obj.room_id] = obj

        sections: dict[str, StudentSection] = {}
        for item in _items("sections"):
            obj = (
                item if isinstance(item, StudentSection) else StudentSection.from_dict(item)
            )
            sections[obj.section_id] = obj

        timeslots: dict[str, TimeSlot] = {}
        for item in _items("timeslots"):
            obj = item if isinstance(item, TimeSlot) else TimeSlot.from_dict(item)
            timeslots[obj.slot_id] = obj

        courses: dict[str, Course] = {}
        for item in _items("courses"):
            obj = item if isinstance(item, Course) else Course.from_dict(item)
            courses[obj.course_code] = obj

        return cls(
            departments=departments,
            instructors=instructors,
            classrooms=classrooms,
            sections=sections,
            timeslots=timeslots,
            courses=courses,
            schema_version=schema_version,
            updated_at=updated_at,
        )
