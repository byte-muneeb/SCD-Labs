"""Pure Python unittest suite for ConflictValidator."""

from __future__ import annotations

import json
import time
import unittest

from src.engine.validator import ConflictValidator
from src.models.classroom import LabRoom, LectureRoom
from src.models.entities import (
    AvailabilityWindow,
    Course,
    Department,
    Instructor,
    StudentSection,
)
from src.models.enums import ConflictType, TimetableStatus
from src.models.timeslot import TimeSlot
from src.models.timetable import ScheduleEntry, SchoolDataset, Timetable
from src.paths import seed_file_path


def _build_fixture_dataset() -> SchoolDataset:
    ds = SchoolDataset()
    ds.upsert_department(Department("CS", "Department of Computer Science"))

    full_week = [
        AvailabilityWindow("Monday", 510, 1080),
        AvailabilityWindow("Tuesday", 510, 1080),
        AvailabilityWindow("Wednesday", 510, 1080),
    ]
    ds.upsert_instructor(
        Instructor(
            instructor_id="INST-1",
            full_name="Usman Waheed",
            short_code="UW.",
            dept_code="CS",
            qualified_courses=["CSE-301", "CSE-301 (P)", "CSE-302"],
            availability=full_week,
        )
    )
    ds.upsert_instructor(
        Instructor(
            instructor_id="INST-2",
            full_name="Fauzia Siddiqui",
            short_code="FS.",
            dept_code="CS",
            qualified_courses=["CSE-303"],
            availability=[AvailabilityWindow("Monday", 510, 745)],
        )
    )

    ds.upsert_classroom(LectureRoom("RM-301", "R-301", capacity=50))
    ds.upsert_classroom(LectureRoom("RM-105", "R-105", capacity=25))
    ds.upsert_classroom(LabRoom("RM-CSLAB", "CS LAB", capacity=50, allow_theory=False))
    ds.upsert_classroom(LabRoom("RM-CLLIB", "CL-LIB", capacity=50, allow_theory=True))

    ds.upsert_section(
        StudentSection(
            section_id="SEC-6A",
            program="Bachelor Of Science Software Engineering (4YR)",
            semester="Semester VI",
            section_name="A",
            batch_code="24SP",
            student_count=45,
        )
    )
    ds.upsert_section(
        StudentSection(
            section_id="SEC-6B",
            program="Bachelor Of Science Software Engineering (4YR)",
            semester="Semester VI",
            section_name="B",
            batch_code="24SP",
            student_count=40,
        )
    )

    ds.upsert_timeslot(TimeSlot("MON-P1", "Monday", 510, 565, is_lab_block=False))
    ds.upsert_timeslot(TimeSlot("MON-P2", "Monday", 570, 625, is_lab_block=False))
    ds.upsert_timeslot(TimeSlot("MON-P7", "Monday", 870, 925, is_lab_block=False))
    ds.upsert_timeslot(TimeSlot("MON-P8", "Monday", 930, 985, is_lab_block=False))
    ds.upsert_timeslot(TimeSlot("MON-LAB", "Monday", 870, 1045, is_lab_block=True))
    ds.upsert_timeslot(TimeSlot("TUE-P1", "Tuesday", 510, 565, is_lab_block=False))

    ds.upsert_course(
        Course(
            course_code="CSE-301",
            title="Software Construction & Development",
            dept_code="CS",
            theory_credits=2,
            lab_credits=0,
            weekly_sessions=2,
            session_duration_slots=1,
            requires_lab=False,
            assigned_instructor_id="INST-1",
            section_id="SEC-6A",
            offering_code="Fall 2026-24SP-BS SE-CSE-301-A",
        )
    )
    ds.upsert_course(
        Course(
            course_code="CSE-301 (P)",
            title="Software Construction & Development",
            dept_code="CS",
            theory_credits=0,
            lab_credits=1,
            weekly_sessions=1,
            session_duration_slots=3,
            requires_lab=True,
            assigned_instructor_id="INST-1",
            section_id="SEC-6A",
            offering_code="Fall 2026-24SP-BS SE-CSE-301 (P)-A",
        )
    )
    ds.upsert_course(
        Course(
            course_code="CSE-302",
            title="Computer Networks",
            dept_code="CS",
            theory_credits=3,
            lab_credits=0,
            weekly_sessions=1,
            session_duration_slots=1,
            requires_lab=False,
            assigned_instructor_id="INST-1",
            section_id="SEC-6B",
            offering_code="Fall 2026-24SP-BS SE-CSE-302-B",
        )
    )
    ds.upsert_course(
        Course(
            course_code="CSE-303",
            title="Operating Systems",
            dept_code="CS",
            theory_credits=3,
            lab_credits=0,
            weekly_sessions=1,
            session_duration_slots=1,
            requires_lab=False,
            assigned_instructor_id="INST-2",
            section_id="SEC-6A",
            offering_code="Fall 2026-24SP-BS SE-CSE-303-A",
        )
    )
    return ds


def _load_seed_bundle() -> tuple[SchoolDataset, dict[str, Timetable]]:
    with seed_file_path().open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    ds = SchoolDataset.from_dict(raw)
    raw_tts = raw.get("timetables") or []
    if isinstance(raw_tts, dict):
        raw_tts = list(raw_tts.values())
    timetables = {tt.timetable_id: tt for tt in (Timetable.from_dict(t) for t in raw_tts)}
    return ds, timetables


class TestConflictValidator(unittest.TestCase):
    """Unit tests for deterministic hard-constraint conflict validation."""

    def setUp(self) -> None:
        self.validator = ConflictValidator()
        self.ds = _build_fixture_dataset()

    def test_instructor_overlap_rejected(self) -> None:
        tt = Timetable(
            timetable_id="TT-TEST",
            term_name="Fall 2026",
            entries=[
                ScheduleEntry("E1", "CSE-301", "INST-1", "RM-301", "MON-P1"),
                ScheduleEntry("E2", "CSE-302", "INST-1", "RM-CLLIB", "MON-P1"),
            ],
        )
        conflicts = self.validator.validate_timetable(tt, self.ds)
        types = [c.conflict_type for c in conflicts]
        self.assertIn(ConflictType.INSTRUCTOR_OVERLAP, types)
        overlap = next(c for c in conflicts if c.conflict_type == ConflictType.INSTRUCTOR_OVERLAP)
        self.assertEqual(set(overlap.involved_entry_ids), {"E1", "E2"})
        self.assertIn("Usman Waheed", overlap.message)

    def test_room_overlap_and_partial_lab_overlap_rejected(self) -> None:
        # Exact room overlap in RM-CLLIB at MON-P1 (different instructors and sections)
        tt_exact = Timetable(
            timetable_id="TT-EXACT",
            term_name="Fall 2026",
            entries=[
                ScheduleEntry("E1", "CSE-303", "INST-2", "RM-CLLIB", "MON-P1"),
                ScheduleEntry("E2", "CSE-302", "INST-1", "RM-CLLIB", "MON-P1"),
            ],
        )
        exact_types = [c.conflict_type for c in self.validator.validate_timetable(tt_exact, self.ds)]
        self.assertEqual(exact_types, [ConflictType.ROOM_OVERLAP])

        # Partial overlap: 02:30-05:25 lab block (MON-LAB) vs 03:30-04:25 lecture (MON-P8)
        tt_partial = Timetable(
            timetable_id="TT-PARTIAL",
            term_name="Fall 2026",
            entries=[
                ScheduleEntry("E1", "CSE-301 (P)", "INST-1", "RM-CLLIB", "MON-LAB"),
                ScheduleEntry("E2", "CSE-302", "INST-1", "RM-CLLIB", "MON-P8"),
            ],
        )
        partial_types = {
            c.conflict_type for c in self.validator.validate_timetable(tt_partial, self.ds)
        }
        self.assertIn(ConflictType.ROOM_OVERLAP, partial_types)
        self.assertIn(ConflictType.INSTRUCTOR_OVERLAP, partial_types)

        # Adjacent non-overlapping slots (08:30-09:25 vs 09:30-10:25) must pass
        tt_adjacent = Timetable(
            timetable_id="TT-ADJ",
            term_name="Fall 2026",
            entries=[
                ScheduleEntry("E1", "CSE-301", "INST-1", "RM-301", "MON-P1"),
                ScheduleEntry("E2", "CSE-302", "INST-1", "RM-301", "MON-P2"),
            ],
        )
        self.assertEqual(self.validator.validate_timetable(tt_adjacent, self.ds), [])

    def test_section_overlap_rejected(self) -> None:
        tt = Timetable(
            timetable_id="TT-SEC",
            term_name="Fall 2026",
            entries=[
                ScheduleEntry("E1", "CSE-301", "INST-1", "RM-301", "MON-P1"),
                ScheduleEntry("E2", "CSE-303", "INST-2", "RM-CLLIB", "MON-P1"),
            ],
        )
        conflicts = self.validator.validate_timetable(tt, self.ds)
        self.assertEqual([c.conflict_type for c in conflicts], [ConflictType.SECTION_OVERLAP])
        self.assertIn("CSE-301", conflicts[0].message)
        self.assertIn("CSE-303", conflicts[0].message)

    def test_room_capacity_and_type_rejected(self) -> None:
        # 1. Insufficient capacity (R-105 has 25 seats vs 45 students)
        tt_cap = Timetable(
            timetable_id="TT-CAP",
            term_name="Fall 2026",
            entries=[ScheduleEntry("E1", "CSE-301", "INST-1", "RM-105", "MON-P1")],
        )
        cap_conflicts = self.validator.validate_timetable(tt_cap, self.ds)
        self.assertEqual([c.conflict_type for c in cap_conflicts], [ConflictType.ROOM_CAPACITY])

        # 2. Lab course in lecture room
        tt_lab_in_lec = Timetable(
            timetable_id="TT-LAB-LEC",
            term_name="Fall 2026",
            entries=[ScheduleEntry("E1", "CSE-301 (P)", "INST-1", "RM-301", "MON-LAB")],
        )
        self.assertEqual(
            [c.conflict_type for c in self.validator.validate_timetable(tt_lab_in_lec, self.ds)],
            [ConflictType.ROOM_TYPE_MISMATCH],
        )

        # 3. Theory course in non-dual-use lab
        tt_theory_in_lab = Timetable(
            timetable_id="TT-TH-LAB",
            term_name="Fall 2026",
            entries=[ScheduleEntry("E1", "CSE-301", "INST-1", "RM-CSLAB", "MON-P1")],
        )
        self.assertEqual(
            [c.conflict_type for c in self.validator.validate_timetable(tt_theory_in_lab, self.ds)],
            [ConflictType.ROOM_TYPE_MISMATCH],
        )

        # 4. Theory course in dual-use lab (RM-CLLIB, allow_theory=True) passes
        tt_dual_ok = Timetable(
            timetable_id="TT-DUAL-OK",
            term_name="Fall 2026",
            entries=[ScheduleEntry("E1", "CSE-301", "INST-1", "RM-CLLIB", "MON-P1")],
        )
        self.assertEqual(self.validator.validate_timetable(tt_dual_ok, self.ds), [])

    def test_instructor_unavailable_and_slot_mismatch_and_invalid_ref(self) -> None:
        # INST-2 only available Monday 08:30-12:25
        tt_unavail = Timetable(
            timetable_id="TT-UNAVAIL",
            term_name="Fall 2026",
            entries=[ScheduleEntry("E1", "CSE-303", "INST-2", "RM-301", "MON-P7")],
        )
        self.assertEqual(
            [c.conflict_type for c in self.validator.validate_timetable(tt_unavail, self.ds)],
            [ConflictType.INSTRUCTOR_UNAVAILABLE],
        )

        # Theory course placed in lab block -> SLOT_TYPE_MISMATCH
        tt_slot_mismatch = Timetable(
            timetable_id="TT-SLOT",
            term_name="Fall 2026",
            entries=[ScheduleEntry("E1", "CSE-301", "INST-1", "RM-301", "MON-LAB")],
        )
        self.assertEqual(
            [c.conflict_type for c in self.validator.validate_timetable(tt_slot_mismatch, self.ds)],
            [ConflictType.SLOT_TYPE_MISMATCH],
        )

        # Unknown room -> INVALID_REFERENCE
        tt_ref = Timetable(
            timetable_id="TT-REF",
            term_name="Fall 2026",
            entries=[ScheduleEntry("E1", "CSE-301", "INST-1", "RM-MISSING", "MON-P1")],
        )
        self.assertEqual(
            [c.conflict_type for c in self.validator.validate_timetable(tt_ref, self.ds)],
            [ConflictType.INVALID_REFERENCE],
        )

    def test_validate_changes_returns_only_conflicts_involving_changed_entries(self) -> None:
        # Pre-existing conflict between E1 and E2; propose adding clean E3
        tt = Timetable(
            timetable_id="TT-DELTA",
            term_name="Fall 2026",
            status=TimetableStatus.DRAFT,
            entries=[
                ScheduleEntry("E1", "CSE-301", "INST-1", "RM-301", "MON-P1"),
                ScheduleEntry("E2", "CSE-302", "INST-1", "RM-CLLIB", "MON-P1"),
            ],
        )
        clean_e3 = ScheduleEntry("E3", "CSE-301", "INST-1", "RM-301", "TUE-P1")
        self.assertEqual(self.validator.validate_proposed_change(tt, clean_e3, self.ds), [])

        bad_e3 = ScheduleEntry("E3", "CSE-303", "INST-2", "RM-301", "MON-P1")
        proposed_conflicts = self.validator.validate_proposed_change(tt, bad_e3, self.ds)
        self.assertTrue(proposed_conflicts)
        self.assertTrue(all("E3" in c.involved_entry_ids for c in proposed_conflicts))

    def test_duplicate_entry_id_detected_and_overlaps_checked(self) -> None:
        tt = Timetable(
            timetable_id="TT-DUP",
            term_name="Fall 2026",
            entries=[
                ScheduleEntry("DUP-1", "CSE-301", "INST-1", "RM-301", "MON-P1"),
                ScheduleEntry("DUP-1", "CSE-302", "INST-1", "RM-CLLIB", "MON-P1"),
            ],
        )
        conflicts = self.validator.validate_timetable(tt, self.ds)
        types = {c.conflict_type for c in conflicts}
        self.assertIn(ConflictType.INVALID_REFERENCE, types)
        self.assertIn(ConflictType.INSTRUCTOR_OVERLAP, types)
        self.assertTrue(
            any("Duplicate entry_id 'DUP-1'" in c.message for c in conflicts)
        )

    def test_validation_performance_under_100ms(self) -> None:
        entries = []
        for idx in range(60):
            slot_id = ("MON-P1", "MON-P2", "MON-P7", "MON-P8", "TUE-P1")[idx % 5]
            entries.append(
                ScheduleEntry(f"E{idx:03d}", "CSE-301", "INST-1", "RM-301", slot_id)
            )
        tt = Timetable("TT-PERF", "Fall 2026", entries=entries)
        start = time.perf_counter()
        conflicts = self.validator.validate_timetable(tt, self.ds)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        self.assertTrue(conflicts)
        self.assertLess(elapsed_ms, 100.0)

    @unittest.skipUnless(seed_file_path().exists(), "uitu_seed_data.json not present yet")
    def test_reference_timetable_is_conflict_free(self) -> None:
        ds, timetables = _load_seed_bundle()
        self.assertIn("TT-FALL2026-REF", timetables)
        ref_tt = timetables["TT-FALL2026-REF"]
        conflicts = self.validator.validate_timetable(ref_tt, ds)
        self.assertEqual(conflicts, [])

    @unittest.skipUnless(seed_file_path().exists(), "uitu_seed_data.json not present yet")
    def test_demo_conflict_timetable_detects_all_types(self) -> None:
        ds, timetables = _load_seed_bundle()
        self.assertIn("TT-DEMO-CONFLICT", timetables)
        demo_tt = timetables["TT-DEMO-CONFLICT"]
        conflicts = self.validator.validate_timetable(demo_tt, ds)
        found_types = {c.conflict_type for c in conflicts}
        expected_types = {
            ConflictType.INSTRUCTOR_OVERLAP,
            ConflictType.ROOM_OVERLAP,
            ConflictType.SECTION_OVERLAP,
            ConflictType.INSTRUCTOR_UNAVAILABLE,
            ConflictType.ROOM_CAPACITY,
            ConflictType.ROOM_TYPE_MISMATCH,
        }
        self.assertTrue(
            expected_types.issubset(found_types),
            f"Missing conflict types: {expected_types - found_types}",
        )


if __name__ == "__main__":
    unittest.main()
