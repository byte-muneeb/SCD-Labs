"""Unit tests for CSVExporter and UITPDFExporter."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from src.export.csv_exporter import CSVExporter
from src.export.pdf_exporter import UITPDFExporter
from src.models.classroom import LabRoom, LectureRoom
from src.models.entities import AvailabilityWindow, Course, Department, Instructor, StudentSection
from src.models.enums import TimetableStatus
from src.models.timeslot import TimeSlot
from src.models.timetable import ScheduleEntry, SchoolDataset, Timetable
from src.paths import seed_file_path


def _build_fixture() -> tuple[SchoolDataset, Timetable]:
    """Construct a small deterministic multi-section dataset and timetable."""
    ds = SchoolDataset(
        departments={
            "CS": Department("CS", "Computer Science"),
        },
        instructors={
            "INST-UW": Instructor(
                instructor_id="INST-UW",
                full_name="Usman Waheed",
                short_code="UW.",
                dept_code="CS",
                qualified_courses=["CSE-301", "CSE-304"],
                availability=[AvailabilityWindow("Monday", 510, 1045)],
            ),
            "INST-TA": Instructor(
                instructor_id="INST-TA",
                full_name="Talha Ahmed",
                short_code="TAH",
                dept_code="CS",
                qualified_courses=["CSE-301 (P)"],
                availability=[AvailabilityWindow("Thursday", 870, 1045)],
            ),
        },
        classrooms={
            "RM-R303": LectureRoom("RM-R303", "R-303", capacity=60),
            "RM-CSLAB": LabRoom("RM-CSLAB", "CS LAB", capacity=50),
        },
        sections={
            "SEC-A": StudentSection(
                section_id="SEC-A",
                program="Bachelor Of Science Software Engineering (4YR)",
                semester="Semester VI",
                section_name="A",
                batch_code="24SP",
                student_count=45,
            ),
            "SEC-B": StudentSection(
                section_id="SEC-B",
                program="Bachelor Of Science Computer Science (4YR)",
                semester="Semester IV",
                section_name="B",
                batch_code="24FA",
                student_count=40,
            ),
        },
        timeslots={
            "MON-P1": TimeSlot("MON-P1", "Monday", 510, 565, is_lab_block=False),
            "MON-P2": TimeSlot("MON-P2", "Monday", 570, 625, is_lab_block=False),
            "THU-LAB": TimeSlot("THU-LAB", "Thursday", 870, 1045, is_lab_block=True),
        },
        courses={
            "CSE-304": Course(
                course_code="CSE-304",
                title="Software Project Management",
                dept_code="CS",
                theory_credits=3,
                lab_credits=0,
                weekly_sessions=1,
                session_duration_slots=1,
                requires_lab=False,
                assigned_instructor_id="INST-UW",
                section_id="SEC-A",
                offering_code="Fall 2026-24SP-BS SE-CSE-304-A-8747",
            ),
            "CSE-301": Course(
                course_code="CSE-301",
                title="Software Construction And Development",
                dept_code="CS",
                theory_credits=2,
                lab_credits=0,
                weekly_sessions=1,
                session_duration_slots=1,
                requires_lab=False,
                assigned_instructor_id="INST-UW",
                section_id="SEC-B",
                offering_code="Fall 2026-24FA-BS CS-CSE-301-B-8759",
            ),
            "CSE-301 (P)": Course(
                course_code="CSE-301 (P)",
                title="Software Construction And Development",
                dept_code="CS",
                theory_credits=0,
                lab_credits=1,
                weekly_sessions=1,
                session_duration_slots=3,
                requires_lab=True,
                assigned_instructor_id="INST-TA",
                section_id="SEC-A",
                offering_code="Fall 2026-24SP-BS SE-CSE-301 (P)-A-8752",
            ),
        },
    )

    # Deliberately insert entries out of chronological order to test sorting.
    tt = Timetable(
        timetable_id="TT-TEST",
        term_name="Fall 2026",
        status=TimetableStatus.VALID,
        entries=[
            ScheduleEntry(
                entry_id="E-3",
                course_code="CSE-301 (P)",
                instructor_id="INST-TA",
                room_id="RM-CSLAB",
                slot_id="THU-LAB",
                offering_tag="Fall 2026-24SP-BS SE-CSE-301 (P)-A-8752",
            ),
            ScheduleEntry(
                entry_id="E-2",
                course_code="CSE-304",
                instructor_id="INST-UW",
                room_id="RM-R303",
                slot_id="MON-P2",
                offering_tag="Fall 2026-24SP-BS SE-CSE-304-A-8747",
            ),
            ScheduleEntry(
                entry_id="E-1",
                course_code="CSE-301",
                instructor_id="INST-UW",
                room_id="RM-R303",
                slot_id="MON-P1",
                offering_tag="Fall 2026-24FA-BS CS-CSE-301-B-8759",
            ),
        ],
    )
    return ds, tt


class TestCSVExporter(unittest.TestCase):
    """Tests for CSVExporter."""

    def test_export_all_sections_sorted_and_utf8_sig(self) -> None:
        ds, tt = _build_fixture()
        exporter = CSVExporter()

        with tempfile.TemporaryDirectory() as tmpdir:
            out_file = Path(tmpdir) / "nested" / "timetable.csv"
            returned = exporter.export(tt, ds, out_file)

            self.assertEqual(returned, out_file)
            self.assertTrue(out_file.is_file())

            raw_bytes = out_file.read_bytes()
            self.assertTrue(raw_bytes.startswith(b"\xef\xbb\xbf"))

            with out_file.open("r", encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))

        self.assertEqual(
            rows[0],
            [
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
            ],
        )
        self.assertEqual(len(rows), 4)
        # Sorted by (day order, start_minutes): MON-P1, MON-P2, THU-LAB
        self.assertEqual([r[3] for r in rows[1:]], ["CSE-301", "CSE-304", "CSE-301 (P)"])
        self.assertEqual(rows[1][0], "Monday")
        self.assertEqual(rows[1][1], "08:30")
        self.assertEqual(rows[1][2], "09:25")
        self.assertEqual(rows[3][0], "Thursday")
        self.assertEqual(rows[3][1], "02:30")
        self.assertEqual(rows[3][2], "05:25")
        self.assertEqual(rows[3][5], "Practical")

    def test_export_section_filter(self) -> None:
        ds, tt = _build_fixture()
        exporter = CSVExporter()

        with tempfile.TemporaryDirectory() as tmpdir:
            out_file = Path(tmpdir) / "sec_a.csv"
            exporter.export(tt, ds, out_file, section_id="SEC-A")

            with out_file.open("r", encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))

        self.assertEqual(len(rows), 3)
        self.assertEqual([r[3] for r in rows[1:]], ["CSE-304", "CSE-301 (P)"])

    def test_custom_delimiter_and_invalid_delimiter(self) -> None:
        ds, tt = _build_fixture()
        with self.assertRaises(ValueError):
            CSVExporter(delimiter="::")

        exporter = CSVExporter(delimiter=";")
        with tempfile.TemporaryDirectory() as tmpdir:
            out_file = Path(tmpdir) / "semi.csv"
            exporter.export(tt, ds, out_file, section_id="SEC-A")
            with out_file.open("r", encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f, delimiter=";"))
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0][0], "Day")
        self.assertEqual(rows[1][3], "CSE-304")


class TestUITPDFExporter(unittest.TestCase):
    """Tests for UITPDFExporter."""

    def test_export_single_and_all_sections(self) -> None:
        ds, tt = _build_fixture()
        exporter = UITPDFExporter(page_orientation="LANDSCAPE", include_legend_table=True)

        with tempfile.TemporaryDirectory() as tmpdir:
            all_pdf = Path(tmpdir) / "all_sections.pdf"
            single_pdf = Path(tmpdir) / "sec_a.pdf"

            ret_all = exporter.export(tt, ds, all_pdf)
            ret_single = exporter.export(tt, ds, single_pdf, section_id="SEC-A")

            self.assertEqual(ret_all, all_pdf)
            self.assertEqual(ret_single, single_pdf)
            self.assertTrue(all_pdf.is_file())
            self.assertTrue(single_pdf.is_file())

            all_bytes = all_pdf.read_bytes()
            single_bytes = single_pdf.read_bytes()
            self.assertTrue(all_bytes.startswith(b"%PDF"))
            self.assertTrue(single_bytes.startswith(b"%PDF"))
            self.assertGreater(len(all_bytes), len(single_bytes))

    def test_export_empty_timetable_and_portrait_without_legend(self) -> None:
        ds, _ = _build_fixture()
        empty_tt = Timetable(timetable_id="TT-EMPTY", term_name="Fall 2026")
        exporter = UITPDFExporter(page_orientation="PORTRAIT", include_legend_table=False)

        with tempfile.TemporaryDirectory() as tmpdir:
            out_pdf = Path(tmpdir) / "sub" / "empty.pdf"
            returned = exporter.export(empty_tt, ds, out_pdf)

            self.assertEqual(returned, out_pdf)
            self.assertTrue(out_pdf.is_file())
            data = out_pdf.read_bytes()
            self.assertTrue(data.startswith(b"%PDF"))
            self.assertGreater(len(data), 500)

    def test_export_shared_cell_entries(self) -> None:
        ds, tt = _build_fixture()
        # Add a second entry in SEC-A at MON-P2 so two entries share one grid cell.
        tt.add_entry(
            ScheduleEntry(
                entry_id="E-4",
                course_code="CSE-301 (P)",
                instructor_id="INST-TA",
                room_id="RM-CSLAB",
                slot_id="MON-P2",
                offering_tag="EXTRA-TAG",
            )
        )
        exporter = UITPDFExporter()
        with tempfile.TemporaryDirectory() as tmpdir:
            out_pdf = Path(tmpdir) / "shared_cell.pdf"
            exporter.export(tt, ds, out_pdf, section_id="SEC-A")
            self.assertTrue(out_pdf.is_file())
            self.assertTrue(out_pdf.read_bytes().startswith(b"%PDF"))

    def test_export_seed_reference_timetable_if_present(self) -> None:
        seed_path = seed_file_path()
        if not seed_path.is_file():
            self.skipTest(f"Seed file not present yet: {seed_path}")

        raw = json.loads(seed_path.read_text(encoding="utf-8"))
        ds = SchoolDataset.from_dict(raw)
        timetables = [Timetable.from_dict(t) for t in raw.get("timetables", [])]
        ref_tt = next(
            (t for t in timetables if t.timetable_id == "TT-FALL2026-REF"), None
        )
        if ref_tt is None:
            self.skipTest("TT-FALL2026-REF not found in seed file")

        with tempfile.TemporaryDirectory() as tmpdir:
            csv_path = Path(tmpdir) / "ref.csv"
            pdf_path = Path(tmpdir) / "ref.pdf"
            CSVExporter().export(ref_tt, ds, csv_path)
            UITPDFExporter().export(ref_tt, ds, pdf_path)

            self.assertTrue(csv_path.read_bytes().startswith(b"\xef\xbb\xbf"))
            self.assertTrue(pdf_path.read_bytes().startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
