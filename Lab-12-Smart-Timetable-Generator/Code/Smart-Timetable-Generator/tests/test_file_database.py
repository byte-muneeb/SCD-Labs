"""Unit tests for FileDatabase persistence, approval gate, backups, and UIT seed integrity."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.engine.validator import ConflictValidator
from src.models.classroom import LectureRoom
from src.models.entities import Department
from src.models.enums import ConflictType, TimetableStatus
from src.models.timetable import ScheduleEntry, Timetable, ValidationConflict
from src.storage.file_database import ApprovalGateError, FileDatabase


class _StubConflictValidator:
    """Deterministic stub validator used to test ApprovalGateError isolation."""

    def __init__(self, conflicts: list[ValidationConflict]) -> None:
        self._conflicts = conflicts

    def validate_timetable(self, tt: Timetable, ds: object) -> list[ValidationConflict]:
        _ = (tt, ds)
        return list(self._conflicts)


class TestFileDatabase(unittest.TestCase):
    """Tests for FileDatabase atomic JSON storage, backups, and seed dataset."""

    def test_file_database_atomic_roundtrip(self) -> None:
        """Seed into temp dir, round-trip edits, ensure no .tmp files, and enforce approval gate."""
        with tempfile.TemporaryDirectory() as tmp:
            db = FileDatabase(base_dir=tmp)
            self.assertFalse(db.dataset_exists())

            # First load automatically seeds from uitu_seed_data.json
            ds = db.load_dataset()
            self.assertTrue(db.dataset_exists())
            self.assertEqual(ds.validate_integrity(), [])

            # Modify dataset and save
            ds.upsert_department(Department(dept_code="AI", name="Department of AI"))
            ds.upsert_classroom(
                LectureRoom(room_id="RM-TEST", room_number="T-101", capacity=80)
            )
            db.save_dataset(ds)

            # Modify and save a valid timetable
            timetables = db.load_timetables()
            ref_tt = next(t for t in timetables if t.timetable_id == "TT-FALL2026-REF")
            custom_tt = ref_tt.clone()
            custom_tt.timetable_id = "TT-CUSTOM-01"
            custom_tt.term_name = "Spring 2027"
            custom_tt.status = TimetableStatus.VALID
            custom_tt.add_audit("MANUAL", "TEST_SAVE", "Saved custom round-trip timetable")
            db.save_timetable(custom_tt, ds)

            # Reload in a fresh FileDatabase instance
            fresh_db = FileDatabase(base_dir=tmp)
            reloaded_ds = fresh_db.load_dataset()
            self.assertIsNotNone(reloaded_ds.get_department("AI"))
            self.assertEqual(reloaded_ds.get_department("AI").name, "Department of AI")
            self.assertIsNotNone(reloaded_ds.get_room("RM-TEST"))
            self.assertEqual(reloaded_ds.get_room("RM-TEST").capacity, 80)

            reloaded_tts = fresh_db.load_timetables()
            loaded_custom = next(
                t for t in reloaded_tts if t.timetable_id == "TT-CUSTOM-01"
            )
            self.assertEqual(loaded_custom.term_name, "Spring 2027")
            self.assertEqual(loaded_custom.status, TimetableStatus.VALID)
            self.assertEqual(len(loaded_custom.entries), len(ref_tt.entries))
            self.assertEqual(loaded_custom.audit_log[-1]["action"], "TEST_SAVE")

            # Verify no leftover .tmp files exist
            tmp_files = list(fresh_db.db_directory.glob("*.tmp"))
            self.assertEqual(tmp_files, [])

            # Approval gate: saving an invalid timetable as APPROVED must fail and leave disk unchanged
            tt_file = fresh_db.db_directory / "timetables.json"
            before_bytes = tt_file.read_bytes()

            bad_tt = next(
                t for t in reloaded_tts if t.timetable_id == "TT-DEMO-CONFLICT"
            ).clone()
            bad_tt.status = TimetableStatus.APPROVED

            with self.assertRaises(ApprovalGateError) as ctx:
                fresh_db.save_timetable(bad_tt, reloaded_ds)

            self.assertGreater(len(ctx.exception.conflicts), 0)
            self.assertIn("[ROOM_OVERLAP]", str(ctx.exception))
            self.assertEqual(tt_file.read_bytes(), before_bytes)

            # Also verify with stub validator on a brand new timetable id
            stub_conflict = ValidationConflict(
                conflict_type=ConflictType.INSTRUCTOR_OVERLAP,
                message="Stub overlap",
                involved_entry_ids=["ENT-001"],
            )
            stub_tt = Timetable(
                timetable_id="TT-STUB-BLOCKED",
                term_name="Fall 2026",
                status=TimetableStatus.APPROVED,
                entries=[
                    ScheduleEntry(
                        entry_id="ENT-001",
                        course_code="CSE-304",
                        instructor_id="FAC-CS-01",
                        room_id="RM-R303",
                        slot_id="MON-P1",
                    )
                ],
            )
            with self.assertRaises(ApprovalGateError) as stub_ctx:
                fresh_db.save_timetable(
                    stub_tt,
                    reloaded_ds,
                    validator=_StubConflictValidator([stub_conflict]),
                )
            self.assertEqual(len(stub_ctx.exception.conflicts), 1)
            self.assertEqual(tt_file.read_bytes(), before_bytes)

    def test_atomic_write_cleans_tmp_on_error(self) -> None:
        """atomic_write_json cleans up .tmp file and leaves target untouched on error."""
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "db" / "sample.json"
            FileDatabase.atomic_write_json(target, {"ok": True})
            original = target.read_bytes()

            with self.assertRaises(TypeError):
                FileDatabase.atomic_write_json(target, {"bad": {1, 2, 3}})

            self.assertEqual(target.read_bytes(), original)
            self.assertFalse(target.with_name(f"{target.name}.tmp").exists())

    def test_backup_creation_and_overwrite_approved(self) -> None:
        """Rapid backups never collide, and overwriting an APPROVED timetable backs up first."""
        with tempfile.TemporaryDirectory() as tmp:
            db = FileDatabase(base_dir=tmp)
            ds = db.load_dataset()

            # Rapid backups in the same second get distinct names
            b1 = db.create_backup()
            b2 = db.create_backup()
            self.assertNotEqual(b1, b2)
            self.assertTrue((b1 / "courses.json").is_file())
            self.assertTrue((b2 / "timetables.json").is_file())

            # Approve the conflict-free reference timetable
            ref_tt = next(
                t for t in db.load_timetables() if t.timetable_id == "TT-FALL2026-REF"
            )
            ref_tt.status = TimetableStatus.APPROVED
            db.save_timetable(ref_tt, ds)

            backups_before = list(db.backup_directory.iterdir())

            # Overwrite the stored APPROVED timetable with a DRAFT modification
            modified = ref_tt.clone()
            modified.status = TimetableStatus.DRAFT
            modified.term_name = "Fall 2026 Revised"
            db.save_timetable(modified, ds)

            backups_after = sorted(db.backup_directory.iterdir())
            self.assertEqual(len(backups_after), len(backups_before) + 1)

            newest_backup = [p for p in backups_after if p not in backups_before][0]
            backup_db = FileDatabase(base_dir=tmp)
            # Inspect backed up timetables.json directly
            backed_up_tts = FileDatabase._extract_collection(
                FileDatabase._read_json(newest_backup / "timetables.json"),
                "timetables",
            )
            backed_up_ref = next(
                t for t in backed_up_tts if t["timetable_id"] == "TT-FALL2026-REF"
            )
            self.assertEqual(backed_up_ref["status"], TimetableStatus.APPROVED.value)
            self.assertEqual(backed_up_ref["term_name"], "Fall 2026")
            _ = backup_db

    def test_delete_timetable_and_approved_backup(self) -> None:
        """Deleting an APPROVED timetable creates a backup; missing IDs return False."""
        with tempfile.TemporaryDirectory() as tmp:
            db = FileDatabase(base_dir=tmp)
            ds = db.load_dataset()

            self.assertFalse(db.delete_timetable("TT-NON-EXISTENT"))

            ref_tt = next(
                t for t in db.load_timetables() if t.timetable_id == "TT-FALL2026-REF"
            )
            ref_tt.status = TimetableStatus.APPROVED
            db.save_timetable(ref_tt, ds)

            backups_before = list(db.backup_directory.iterdir()) if db.backup_directory.exists() else []
            deleted = db.delete_timetable("TT-FALL2026-REF")
            self.assertTrue(deleted)

            backups_after = list(db.backup_directory.iterdir())
            self.assertEqual(len(backups_after), len(backups_before) + 1)
            remaining_ids = {t.timetable_id for t in db.load_timetables()}
            self.assertNotIn("TT-FALL2026-REF", remaining_ids)

    def test_reset_to_seed_creates_backup_and_restores(self) -> None:
        """reset_to_seed backs up existing db/ and restores all collections and timetables."""
        with tempfile.TemporaryDirectory() as tmp:
            db = FileDatabase(base_dir=tmp)
            ds = db.load_dataset()
            ds.upsert_department(Department(dept_code="TMP", name="Temporary Dept"))
            db.save_dataset(ds)
            db.delete_timetable("TT-DEMO-CONFLICT")

            restored = db.reset_to_seed()
            self.assertIsNone(restored.get_department("TMP"))
            self.assertTrue(db.backup_directory.is_dir())
            self.assertGreaterEqual(len(list(db.backup_directory.iterdir())), 1)
            restored_ids = {t.timetable_id for t in db.load_timetables()}
            self.assertEqual(
                restored_ids,
                {"TT-FALL2026-ALL", "TT-FALL2026-REF", "TT-DEMO-CONFLICT"},
            )

    def test_seed_integrity_and_counts(self) -> None:
        """Verify authentic UIT faculty, all 5 programs Semesters I-VIII, and timetable profiles."""
        with tempfile.TemporaryDirectory() as tmp:
            db = FileDatabase(base_dir=tmp)
            ds = db.seed_from_file()

            self.assertEqual(ds.validate_integrity(), [])
            self.assertEqual(len(ds.departments), 4)
            self.assertEqual(len(ds.instructors), 58)
            self.assertEqual(len(ds.timeslots), 60)
            self.assertEqual(len(ds.classrooms), 26)
            self.assertEqual(len(ds.sections), 40)
            self.assertEqual(len(ds.courses), 153)

            # Confirm zero generic placeholder names remain in UIT faculty roster
            for inst in ds.instructors.values():
                self.assertNotIn("Faculty 0", inst.full_name)
                self.assertNotIn("Faculty 1", inst.full_name)
                self.assertNotIn("Faculty 2", inst.full_name)

            # Confirm all 5 UIT undergraduate programs cover Semesters I through VIII
            expected_semesters = {
                "Semester I",
                "Semester II",
                "Semester III",
                "Semester IV",
                "Semester V",
                "Semester VI",
                "Semester VII",
                "Semester VIII",
            }
            program_sems: dict[str, set[str]] = {}
            for sec in ds.sections.values():
                program_sems.setdefault(sec.program, set()).add(sec.semester)
            self.assertEqual(len(program_sems), 5)
            for prog, sems in program_sems.items():
                self.assertEqual(
                    sems,
                    expected_semesters,
                    f"Program {prog} missing semesters: {expected_semesters - sems}",
                )

            # Every course's assigned instructor must be qualified for that course
            for course in ds.courses.values():
                inst = ds.get_instructor(course.assigned_instructor_id)
                self.assertIsNotNone(inst)
                self.assertTrue(inst.is_qualified_for(course.course_code))

            # Verify all 3 pre-seeded timetables and their conflict profiles
            tts = {t.timetable_id: t for t in db.load_timetables()}
            self.assertIn("TT-FALL2026-ALL", tts)
            self.assertIn("TT-FALL2026-REF", tts)
            self.assertIn("TT-DEMO-CONFLICT", tts)

            validator = ConflictValidator()
            all_tt = tts["TT-FALL2026-ALL"]
            self.assertEqual(validator.validate_timetable(all_tt, ds), [])
            expected_total_sessions = sum(c.weekly_sessions for c in ds.courses.values())
            self.assertEqual(len(all_tt.entries), expected_total_sessions)
            scheduled_sections = {e.section_code(ds) for e in all_tt.entries}
            self.assertEqual(scheduled_sections, set(ds.sections.keys()))

            ref_conflicts = validator.validate_timetable(tts["TT-FALL2026-REF"], ds)
            self.assertEqual(ref_conflicts, [])
            self.assertEqual(len(tts["TT-FALL2026-REF"].entries), 18)

            demo_conflicts = validator.validate_timetable(tts["TT-DEMO-CONFLICT"], ds)
            found_types = {c.conflict_type for c in demo_conflicts}
            expected_six = {
                ConflictType.ROOM_OVERLAP,
                ConflictType.SECTION_OVERLAP,
                ConflictType.INSTRUCTOR_UNAVAILABLE,
                ConflictType.ROOM_CAPACITY,
                ConflictType.ROOM_TYPE_MISMATCH,
                ConflictType.INSTRUCTOR_OVERLAP,
            }
            self.assertTrue(expected_six.issubset(found_types))

    def test_load_accepts_unwrapped_list_collections(self) -> None:
        """FileDatabase gracefully accepts raw JSON lists as well as wrapped dicts."""
        with tempfile.TemporaryDirectory() as tmp:
            db = FileDatabase(base_dir=tmp)
            ds = db.seed_from_file()

            # Overwrite departments.json and timetables.json with raw lists
            depts_list = [d.to_dict() for d in ds.departments.values()]
            tts_list = [t.to_dict() for t in db.load_timetables()]
            FileDatabase.atomic_write_json(db.db_directory / "departments.json", depts_list)
            FileDatabase.atomic_write_json(db.db_directory / "timetables.json", tts_list)

            reloaded_ds = db.load_dataset()
            reloaded_tts = db.load_timetables()
            self.assertEqual(len(reloaded_ds.departments), 4)
            self.assertEqual(len(reloaded_tts), 3)


if __name__ == "__main__":
    unittest.main()
