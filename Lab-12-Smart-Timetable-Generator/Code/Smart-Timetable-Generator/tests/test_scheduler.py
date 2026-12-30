"""Pure Python unittest suite for Scheduler, scoring, edit_service, and grid_builder."""

from __future__ import annotations

import json
import time
import unittest

from src.engine.edit_service import TimetableEditService
from src.engine.grid_builder import build_grid, build_legend, format_cell_text
from src.engine.scheduler import Scheduler
from src.engine.scoring import section_gap_minutes, soft_score
from src.engine.validator import ConflictValidator
from src.models.classroom import LabRoom, LectureRoom
from src.models.entities import (
    AvailabilityWindow,
    Course,
    Department,
    Instructor,
    StudentSection,
)
from src.models.enums import TimetableStatus
from src.models.timeslot import TimeSlot
from src.models.timetable import ScheduleEntry, SchoolDataset, Timetable
from src.paths import seed_file_path


def _build_schedulable_dataset() -> SchoolDataset:
    ds = SchoolDataset()
    ds.upsert_department(Department("CS", "Department of Computer Science"))

    avail = [
        AvailabilityWindow("Monday", 510, 1050),
        AvailabilityWindow("Tuesday", 510, 1050),
        AvailabilityWindow("Wednesday", 510, 1050),
    ]
    ds.upsert_instructor(
        Instructor(
            "INST-UW",
            "Usman Waheed",
            "UW.",
            "CS",
            ["CSE-301", "CSE-301 (P)"],
            avail,
        )
    )
    ds.upsert_instructor(
        Instructor(
            "INST-FS",
            "Fauzia Siddiqui",
            "FS.",
            "CS",
            ["CSE-302"],
            avail,
        )
    )

    ds.upsert_classroom(LectureRoom("RM-301", "R-301", capacity=55))
    ds.upsert_classroom(LabRoom("RM-CSLAB", "CS LAB", capacity=55, allow_theory=False))

    ds.upsert_section(
        StudentSection(
            "SEC-BSSE-6A",
            "Bachelor Of Science Software Engineering (4YR)",
            "Semester VI",
            "A",
            "24SP",
            45,
        )
    )

    for day_prefix, day_name in (("MON", "Monday"), ("TUE", "Tuesday")):
        ds.upsert_timeslot(TimeSlot(f"{day_prefix}-P1", day_name, 510, 565, False))
        ds.upsert_timeslot(TimeSlot(f"{day_prefix}-P2", day_name, 570, 625, False))
        ds.upsert_timeslot(TimeSlot(f"{day_prefix}-P3", day_name, 630, 685, False))
        ds.upsert_timeslot(TimeSlot(f"{day_prefix}-P4", day_name, 690, 745, False))
        ds.upsert_timeslot(TimeSlot(f"{day_prefix}-LAB-01", day_name, 870, 1045, True))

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
            assigned_instructor_id="INST-UW",
            section_id="SEC-BSSE-6A",
            offering_code="Fall 2026-24SP-BS SE-CSE-301-A-8759",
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
            assigned_instructor_id="INST-UW",
            section_id="SEC-BSSE-6A",
            offering_code="Fall 2026-24SP-BS SE-CSE-301 (P)-A-8760",
        )
    )
    ds.upsert_course(
        Course(
            course_code="CSE-302",
            title="Operating Systems",
            dept_code="CS",
            theory_credits=3,
            lab_credits=0,
            weekly_sessions=3,
            session_duration_slots=1,
            requires_lab=False,
            assigned_instructor_id="INST-FS",
            section_id="SEC-BSSE-6A",
            offering_code="Fall 2026-24SP-BS SE-CSE-302-A-8761",
        )
    )
    return ds


class TestSchedulerAndEngine(unittest.TestCase):
    """Unit tests for Scheduler, scoring, edit_service, and grid_builder."""

    def test_valid_timetable_generation(self) -> None:
        ds = _build_schedulable_dataset()
        scheduler = Scheduler()
        result = scheduler.generate_with_report(ds, term_name="Fall 2026")

        self.assertTrue(result.success)
        self.assertEqual(result.unscheduled, [])
        self.assertEqual(result.conflicts, [])
        self.assertEqual(result.timetable.status, TimetableStatus.VALID)
        self.assertEqual(len(result.timetable.entries), 6)
        self.assertEqual(result.timetable.audit_log[-1]["source"], "SCHEDULER")
        self.assertEqual(result.timetable.audit_log[-1]["action"], "GENERATE")

        # Deterministic output check
        second = scheduler.generate_with_report(ds, term_name="Fall 2026")
        self.assertEqual(
            [e.to_dict() for e in result.timetable.entries],
            [e.to_dict() for e in second.timetable.entries],
        )

    def test_unschedulable_session_falls_back_with_reason(self) -> None:
        ds = _build_schedulable_dataset()
        # Add a lab course with no instructor availability on any lab block
        ds.upsert_instructor(
            Instructor(
                "INST-NONE",
                "No Slot",
                "NS",
                "CS",
                ["CSE-999 (P)"],
                [AvailabilityWindow("Monday", 510, 565)],
            )
        )
        ds.upsert_course(
            Course(
                course_code="CSE-999 (P)",
                title="Impossible Lab",
                dept_code="CS",
                theory_credits=0,
                lab_credits=1,
                weekly_sessions=1,
                session_duration_slots=3,
                requires_lab=True,
                assigned_instructor_id="INST-NONE",
                section_id="SEC-BSSE-6A",
            )
        )
        result = Scheduler().generate_with_report(ds)
        self.assertFalse(result.success)
        self.assertEqual(result.timetable.status, TimetableStatus.INVALID)
        self.assertEqual(len(result.unscheduled), 1)
        self.assertIn("CSE-999 (P)", result.unscheduled[0])
        # Other courses still got scheduled without conflicts
        self.assertEqual(len(result.timetable.entries), 6)
        self.assertEqual(result.conflicts, [])

    def test_scoring_soft_score_and_section_gap_minutes(self) -> None:
        ds = _build_schedulable_dataset()
        # Two consecutive same-course sessions in same room (Mon P1, P2) -> +10 +5 = +15;
        # gap between P2 (625) and P3 (630) is 5 min (0 idle units).
        # Then add a session at P4 (690..745): gap from P2 (625) to P4 (690) = 65 min -> -8
        tt_consec = Timetable(
            timetable_id="TT-SCORE",
            term_name="Fall 2026",
            entries=[
                ScheduleEntry("E1", "CSE-301", "INST-UW", "RM-301", "MON-P1"),
                ScheduleEntry("E2", "CSE-301", "INST-UW", "RM-301", "MON-P2"),
                ScheduleEntry("E3", "CSE-302", "INST-FS", "RM-301", "MON-P4"),
            ],
        )
        # Gap on Monday: (570 - 565) + (690 - 625) = 5 + 65 = 70 minutes
        self.assertEqual(section_gap_minutes(tt_consec, ds, "SEC-BSSE-6A"), 70)
        # Score: +10 (consecutive) +5 (same room) -8 (65//55 == 1 idle period) = 7
        self.assertEqual(soft_score(tt_consec, ds), 7)

    def test_grid_builder_columns_cells_and_legend(self) -> None:
        ds = _build_schedulable_dataset()
        tt = Timetable(
            timetable_id="TT-GRID",
            term_name="Fall 2026",
            entries=[
                ScheduleEntry(
                    "E1",
                    "CSE-301",
                    "INST-UW",
                    "RM-301",
                    "MON-P1",
                    offering_tag="Fall 2026-24SP-BS SE-CSE-301-A-8759",
                ),
                ScheduleEntry(
                    "E2",
                    "CSE-301 (P)",
                    "INST-UW",
                    "RM-CSLAB",
                    "MON-LAB-01",
                    offering_tag="Fall 2026-24SP-BS SE-CSE-301 (P)-A-8760",
                ),
            ],
        )
        grid = build_grid(tt, ds, filter_mode="SECTION", filter_id="SEC-BSSE-6A")
        self.assertEqual(grid.title, "Time Table: Fall 2026")
        self.assertEqual(
            grid.subtitle,
            "Semester VI - Bachelor Of Science Software Engineering (4YR) - A",
        )
        self.assertEqual(
            [col.label for col in grid.columns],
            [
                "08:30 - 09:25",
                "09:30 - 10:25",
                "10:30 - 11:25",
                "11:30 - 12:25",
                "02:30 - 05:25",
            ],
        )
        self.assertTrue(grid.columns[-1].is_lab_block)
        self.assertEqual(grid.days, ["Monday", "Tuesday"])
        self.assertEqual(len(grid.cells[("Monday", 0)].entries), 1)
        self.assertEqual(
            format_cell_text(tt.entries[0], ds),
            "Software Construction & Development (CSE-301)\n"
            "Usman Waheed (UW.)\n"
            "R-301\n"
            "Fall 2026-24SP-BS SE-CSE-301-A-8759",
        )
        self.assertIn(
            "Semester VI - Bachelor Of Science Software Engineering (4YR) - A",
            format_cell_text(tt.entries[0], ds, include_section=True),
        )

        # include_empty_days=False omits Tuesday
        compact_grid = build_grid(
            tt, ds, filter_mode="INSTRUCTOR", filter_id="INST-UW", include_empty_days=False
        )
        self.assertEqual(compact_grid.days, ["Monday"])
        self.assertEqual(compact_grid.subtitle, "Instructor: Usman Waheed (UW.)")

        legend = build_legend(tt, ds, section_id="SEC-BSSE-6A")
        self.assertEqual(
            [(row.course_no, row.category) for row in legend],
            [("CSE-301", "Theory"), ("CSE-302", "Theory"), ("CSE-301 (P)", "Practical")],
        )

    def test_edit_service_preserves_timetable_on_conflict_and_updates_on_valid(self) -> None:
        ds = _build_schedulable_dataset()
        tt = Timetable(
            timetable_id="TT-EDIT",
            term_name="Fall 2026",
            status=TimetableStatus.VALID,
            entries=[
                ScheduleEntry("E1", "CSE-301", "INST-UW", "RM-301", "MON-P1"),
                ScheduleEntry("E2", "CSE-302", "INST-FS", "RM-301", "MON-P2"),
            ],
        )
        original_modified = tt.last_modified
        service = TimetableEditService()

        # Unknown entry id
        missing = service.apply_manual_edit(tt, "E999", ds, slot_id="TUE-P1")
        self.assertFalse(missing.success)

        # Conflicting move (moves E1 onto MON-P2 where E2 is in RM-301 & SEC-BSSE-6A)
        rejected = service.apply_manual_edit(tt, "E1", ds, slot_id="MON-P2")
        self.assertFalse(rejected.success)
        self.assertTrue(rejected.conflicts)
        self.assertEqual(tt.get_entry("E1").slot_id, "MON-P1")
        self.assertEqual(tt.status, TimetableStatus.VALID)
        self.assertEqual(tt.last_modified, original_modified)
        self.assertEqual(tt.audit_log, [])

        # Valid move to TUE-P1
        accepted = service.apply_manual_edit(tt, "E1", ds, slot_id="TUE-P1")
        self.assertTrue(accepted.success)
        self.assertEqual(accepted.conflicts, [])
        self.assertEqual(tt.get_entry("E1").slot_id, "TUE-P1")
        self.assertEqual(tt.status, TimetableStatus.DRAFT)
        self.assertEqual(tt.audit_log[-1]["source"], "MANUAL")
        self.assertEqual(tt.audit_log[-1]["action"], "EDIT_ENTRY")

    def test_scheduler_prefers_lecture_rooms_and_avoids_friday_jummah(self) -> None:
        ds = SchoolDataset()
        ds.upsert_department(Department("CS", "Department of Computer Science"))
        ds.upsert_instructor(
            Instructor(
                "INST-1",
                "Usman Waheed",
                "UW.",
                "CS",
                ["CSE-301"],
                [
                    AvailabilityWindow("Friday", 510, 1045),
                    AvailabilityWindow("Saturday", 510, 1045),
                ],
            )
        )
        # Dual-use LabRoom sorts alphabetically before LectureRoom R-301
        ds.upsert_classroom(LabRoom("RM-CLI", "CL-I", capacity=55, allow_theory=True))
        ds.upsert_classroom(LectureRoom("RM-R301", "R-301", capacity=55))
        ds.upsert_section(
            StudentSection(
                "SEC-BSSE-6A",
                "Bachelor Of Science Software Engineering (4YR)",
                "Semester VI",
                "A",
                "24SP",
                45,
            )
        )
        # Friday Jummah midday slots (12:30-01:25, 01:30-02:25) + Saturday morning
        ds.upsert_timeslot(TimeSlot("FRI-P5", "Friday", 750, 805, False))
        ds.upsert_timeslot(TimeSlot("FRI-P6", "Friday", 810, 865, False))
        ds.upsert_timeslot(TimeSlot("SAT-P1", "Saturday", 510, 565, False))
        ds.upsert_timeslot(TimeSlot("SAT-P2", "Saturday", 570, 625, False))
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
                section_id="SEC-BSSE-6A",
            )
        )
        result = Scheduler().generate_with_report(ds, term_name="Fall 2026")
        self.assertTrue(result.success)
        self.assertEqual(len(result.timetable.entries), 2)
        for entry in result.timetable.entries:
            self.assertEqual(entry.room_id, "RM-R301")
            self.assertNotIn(entry.slot_id, {"FRI-P5", "FRI-P6"})

    @unittest.skipUnless(seed_file_path().exists(), "uitu_seed_data.json not present yet")
    def test_seed_dataset_full_generation(self) -> None:
        with seed_file_path().open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
        ds = SchoolDataset.from_dict(raw)

        start = time.perf_counter()
        result = Scheduler().generate_with_report(ds, term_name="Fall 2026")
        elapsed = time.perf_counter() - start

        self.assertLess(elapsed, 10.0)
        self.assertEqual(result.unscheduled, [])
        self.assertEqual(result.conflicts, [])
        self.assertTrue(result.success)
        self.assertEqual(result.timetable.status, TimetableStatus.VALID)

        expected_sessions = sum(c.weekly_sessions for c in ds.courses.values())
        self.assertEqual(len(result.timetable.entries), expected_sessions)
        self.assertEqual(ConflictValidator().validate_timetable(result.timetable, ds), [])


if __name__ == "__main__":
    unittest.main()
