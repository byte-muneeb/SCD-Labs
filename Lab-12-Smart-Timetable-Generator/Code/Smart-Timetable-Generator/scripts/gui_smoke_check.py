"""Offscreen end-to-end GUI smoke check for the UIT Smart Timetable Generator."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PIL import Image, ImageDraw
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from src.export.csv_exporter import CSVExporter
from src.export.pdf_exporter import UITPDFExporter
from src.main import apply_light_theme, ensure_offscreen_fonts
from src.models.enums import TimetableStatus
from src.paths import resource_path
from src.storage.file_database import ApprovalGateError, FileDatabase
from src.ui.edit_dialog import EditDialog
from src.ui.main_window import MainWindow

SCREENSHOT_DIR = Path(
    os.environ.get(
        "UITU_SMOKE_SCREENSHOT_DIR",
        str(PROJECT_ROOT / "build" / "smoke_screenshots"),
    )
)


def _find_conflicting_and_valid_options(dlg: EditDialog, tt, ds, entry):
    """Find one (day, slot_id, room_id, inst_id) that conflicts and one that is valid."""
    validator = dlg._edit_service.validator
    course = ds.get_course(entry.course_code)
    assert course is not None
    need_lab = course.session_duration_slots > 1

    # Conflicting option: place on another entry's slot of the same section
    conflicting = None
    for other in tt.entries:
        if other.entry_id == entry.entry_id:
            continue
        other_slot = ds.get_slot(other.slot_id)
        if other_slot is None or other_slot.is_lab_block != need_lab:
            continue
        if other.section_code(ds) == entry.section_code(ds):
            cand = entry.clone_with(slot_id=other.slot_id)
            if validator.validate_proposed_change(tt, cand, ds):
                conflicting = (other_slot.day, other.slot_id, entry.room_id, entry.instructor_id)
                break

    # Valid option: find any other matching slot + valid room where there are 0 conflicts
    valid = None
    inst = ds.get_instructor(entry.instructor_id)
    sec = ds.get_section(course.section_id)
    assert inst is not None and sec is not None
    for slot in ds.timeslots.values():
        if slot.slot_id == entry.slot_id or slot.is_lab_block != need_lab:
            continue
        if not inst.is_available(slot):
            continue
        for room in ds.classrooms.values():
            if not room.can_host(course, sec):
                continue
            cand = entry.clone_with(slot_id=slot.slot_id, room_id=room.room_id)
            if not validator.validate_proposed_change(tt, cand, ds):
                valid = (slot.day, slot.slot_id, room.room_id, entry.instructor_id)
                break
        if valid is not None:
            break

    return conflicting, valid


def _set_edit_dialog_values(
    dlg: EditDialog, day: str, slot_id: str, room_id: str, inst_id: str
) -> None:
    d_idx = dlg.day_combo.findData(day)
    assert d_idx >= 0, f"Day {day} not found in EditDialog"
    dlg.day_combo.setCurrentIndex(d_idx)

    s_idx = dlg.slot_combo.findData(slot_id)
    assert s_idx >= 0, f"Slot {slot_id} not found in EditDialog"
    dlg.slot_combo.setCurrentIndex(s_idx)

    r_idx = dlg.room_combo.findData(room_id)
    assert r_idx >= 0, f"Room {room_id} not found in EditDialog"
    dlg.room_combo.setCurrentIndex(r_idx)

    i_idx = dlg.instructor_combo.findData(inst_id)
    assert i_idx >= 0, f"Instructor {inst_id} not found in EditDialog"
    dlg.instructor_combo.setCurrentIndex(i_idx)


def main() -> int:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

    # Suppress blocking modal QMessageBox dialogs during automated offscreen check
    recorded_warnings: list[tuple[str, str]] = []

    def _fake_warning(_parent, title, text, *_args, **_kwargs):
        recorded_warnings.append((str(title), str(text)))
        return QMessageBox.StandardButton.Ok

    def _fake_critical(_parent, title, text, *_args, **_kwargs):
        recorded_warnings.append((str(title), str(text)))
        return QMessageBox.StandardButton.Ok

    QMessageBox.warning = staticmethod(_fake_warning)  # type: ignore[assignment]
    QMessageBox.critical = staticmethod(_fake_critical)  # type: ignore[assignment]

    app = QApplication.instance() or QApplication(sys.argv[:1])
    assert isinstance(app, QApplication)
    ensure_offscreen_fonts()

    # Simulate hostile Windows 11 Dark Mode QPalette before applying light theme
    dark_pal = QPalette()
    dark_pal.setColor(QPalette.ColorRole.Window, QColor("#121212"))
    dark_pal.setColor(QPalette.ColorRole.Base, QColor("#1E1E1E"))
    dark_pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#191940"))
    dark_pal.setColor(QPalette.ColorRole.Button, QColor("#2D2D2D"))
    dark_pal.setColor(QPalette.ColorRole.Text, QColor("#FFFFFF"))
    app.setPalette(dark_pal)

    apply_light_theme(app)
    assert app.palette().color(QPalette.ColorRole.Base).lightness() > 240
    assert app.palette().color(QPalette.ColorRole.Window).lightness() > 235
    print("PASS: 3-layer light theme overrode simulated OS dark palette")

    # Render Windows 11 dark taskbar icon preview swatch
    icon_src = resource_path("src/ui/assets/uitu_app_icon.png")
    assert icon_src.is_file(), "Expected uitu_app_icon.png"
    icon_img = Image.open(icon_src).convert("RGBA")
    swatch = Image.new("RGBA", (320, 96), (28, 28, 28, 255))
    sw_draw = ImageDraw.Draw(swatch)
    sw_draw.rounded_rectangle((18, 12, 94, 84), radius=10, fill=(44, 44, 44, 255), outline=(66, 66, 66, 255))
    swatch.alpha_composite(icon_img.resize((52, 52), Image.Resampling.LANCZOS), (30, 20))
    sw_draw.rounded_rectangle((46, 76, 66, 80), radius=2, fill=(180, 180, 180, 255))
    sw_draw.rounded_rectangle((124, 22, 184, 78), radius=8, fill=(38, 38, 38, 255))
    swatch.alpha_composite(icon_img.resize((36, 36), Image.Resampling.LANCZOS), (136, 32))
    swatch.save(SCREENSHOT_DIR / "taskbar_icon_on_dark_preview.png")

    with tempfile.TemporaryDirectory() as tmp:
        db = FileDatabase(base_dir=tmp)
        ds = db.load_dataset()
        timetables = db.load_timetables()

        # 1 & 2. Launch MainWindow at real HiDPI 1280x746 logical size & verify full-height 3-view UI
        window = MainWindow(db, ds, timetables)
        window.setMinimumSize(900, 520)
        window.resize(1280, 746)
        window.show()
        app.processEvents()
        assert not window.ai_panel.isVisible(), "Expected AI dock collapsed by default"
        assert window.current_timetable.timetable_id == "TT-FALL2026-ALL", (
            f"Expected startup timetable TT-FALL2026-ALL, got {window.current_timetable.timetable_id}"
        )
        assert len(window.current_timetable.entries) == 389, (
            f"Expected 389 entries in TT-FALL2026-ALL, got {len(window.current_timetable.entries)}"
        )
        assert window.minimumSizeHint().width() <= 1050, (
            f"Window minWidth {window.minimumSizeHint().width()} exceeds 1050px!"
        )
        assert window.size().width() == 1280 and window.size().height() == 746
        assert window.grid_widget.horizontalScrollBar().maximum() == 0, (
            "Expected all 10 UIT columns to fit cleanly at 1280px without horizontal scrollbar"
        )

        # Verify cascading Program filter + ◀/▶ Semester I..VIII stepper across all 5 UIT programs
        prog_count = window.program_filter_combo.count()
        assert prog_count == 6, f"Expected All Programs + 5 UIT programs, got {prog_count}"
        for p_idx in range(1, prog_count):
            window.program_filter_combo.setCurrentIndex(p_idx)
            app.processEvents()
            assert window.filter_entity_combo.count() == 8, (
                f"Expected Semesters I-VIII (8 sections) for program idx {p_idx}, got {window.filter_entity_combo.count()}"
            )
            # Start at Semester I (index 0) and step forward with ▶ through Semesters I -> VIII
            window.filter_entity_combo.setCurrentIndex(0)
            app.processEvents()
            for step in range(7):
                assert window.schedule_list_table.rowCount() > 0, (
                    f"Expected scheduled sessions for prog {p_idx} sem {step + 1}"
                )
                window.next_entity_btn.click()
                app.processEvents()
                assert window.filter_entity_combo.currentIndex() == step + 1
            assert window.schedule_list_table.rowCount() > 0, (
                f"Expected scheduled sessions for Semester VIII of program idx {p_idx}"
            )
            # Verify ◀ steps backward cleanly
            window.prev_entity_btn.click()
            app.processEvents()
            assert window.filter_entity_combo.currentIndex() == 6
        # Step back to BSSE Semester VI on TT-FALL2026-ALL and verify full-height Weekly Grid
        window.program_filter_combo.setCurrentIndex(0)
        window.render_timetable_grid("SEC-BSSE-6A")
        window.render_course_legend_table("SEC-BSSE-6A")
        app.processEvents()
        vscroll_max = window.grid_widget.verticalScrollBar().maximum()
        print(
            f"INFO: Full-height grid viewport={window.grid_widget.viewport().size().width()}x"
            f"{window.grid_widget.viewport().size().height()}, hScrollMax="
            f"{window.grid_widget.horizontalScrollBar().maximum()}, vScrollMax={vscroll_max}"
        )
        default_shot = SCREENSHOT_DIR / "gui_default_clean.png"
        assert window.grab().save(str(default_shot)), "Failed to save gui_default_clean.png"
        assert default_shot.is_file() and default_shot.stat().st_size > 0

        # Verify Course Legend full-height view (mode 1)
        window.set_timetable_view_mode(1)
        app.processEvents()
        assert window.timetable_stack.currentIndex() == 1
        legend_shot = SCREENSHOT_DIR / "gui_legend_view.png"
        assert window.grab().save(str(legend_shot)), "Failed to save gui_legend_view.png"

        # Verify List View full-height view + instant search filter (mode 2)
        window.set_timetable_view_mode(2)
        app.processEvents()
        assert window.timetable_stack.currentIndex() == 2
        total_list_rows = window.schedule_list_table.rowCount()
        assert total_list_rows == 18, f"Expected 18 weekly rows for BSSE-6A, got {total_list_rows}"
        window.list_search_edit.setText("CSE-301")
        app.processEvents()
        visible_filtered = sum(
            1
            for r in range(total_list_rows)
            if not window.schedule_list_table.isRowHidden(r)
        )
        assert visible_filtered == 3, f"Expected 3 CSE-301 rows after search, got {visible_filtered}"
        window.list_search_edit.clear()
        app.processEvents()
        list_shot = SCREENSHOT_DIR / "gui_list_view.png"
        assert window.grab().save(str(list_shot)), "Failed to save gui_list_view.png"

        # Return to Weekly Grid (mode 0)
        window.set_timetable_view_mode(0)
        app.processEvents()
        print(
            f"PASS: 3-view workspace & 5-program Sem I-VIII stepper verified at 1280x746 "
            f"(minWidth={window.minimumSizeHint().width()}px) -> {default_shot}"
        )

        # 3. REF timetable screenshot with AI dock open (verify window NEVER grows/shrinks past 1280x746!)
        assert window.select_timetable("TT-FALL2026-REF")
        window.render_timetable_grid("SEC-BSSE-6A")
        window.render_course_legend_table("SEC-BSSE-6A")
        window.ai_panel.setVisible(True)
        app.processEvents()
        window.render_timetable_grid("SEC-BSSE-6A")
        app.processEvents()
        assert window.minimumSizeHint().width() <= 1120, (
            f"Window minWidth with AI open ({window.minimumSizeHint().width()}px) risks un-maximizing 1280px screen!"
        )
        assert window.size().width() == 1280 and window.size().height() == 746, (
            f"Window resized unexpectedly to {window.size()} when opening AI dock!"
        )
        ref_shot = SCREENSHOT_DIR / "gui_ref_timetable.png"
        assert window.grab().save(str(ref_shot)), "Failed to save gui_ref_timetable.png"
        assert ref_shot.is_file() and ref_shot.stat().st_size > 0
        print(
            f"PASS: Saved 1280x746 REF timetable with AI dock (minWidth={window.minimumSizeHint().width()}px) -> {ref_shot}"
        )

        # Export untouched TT-FALL2026-REF PDF & CSV for visual comparison against reference sheet
        ref_pdf_preview = SCREENSHOT_DIR / "ref_timetable_export.pdf"
        ref_csv_preview = SCREENSHOT_DIR / "ref_timetable_export.csv"
        UITPDFExporter().export(window.current_timetable, ds, ref_pdf_preview)
        CSVExporter().export(window.current_timetable, ds, ref_csv_preview)
        assert ref_pdf_preview.is_file() and ref_pdf_preview.read_bytes()[:4] == b"%PDF"
        assert ref_csv_preview.is_file() and ref_csv_preview.stat().st_size > 0

        # Verify filter modes (INSTRUCTOR, ROOM, ALL, SECTION), Hide empty days toggle, and CRUD tabs
        for f_mode in ("INSTRUCTOR", "ROOM", "ALL", "SECTION"):
            f_idx = window.filter_mode_combo.findData(f_mode)
            assert f_idx >= 0
            window.filter_mode_combo.setCurrentIndex(f_idx)
            app.processEvents()
            assert window.grid_widget.columnCount() == 10
        window.render_timetable_grid("SEC-BSSE-6A")
        window.render_course_legend_table("SEC-BSSE-6A")
        window.hide_empty_days_checkbox.setChecked(True)
        app.processEvents()
        assert (
            window.grid_widget.rowCount() == 3
        ), "Expected 3 active days for BSSE-6A when empty days hidden"
        window.hide_empty_days_checkbox.setChecked(False)
        app.processEvents()
        assert window.grid_widget.rowCount() == 6
        for crud_tab in window.crud_tabs:
            assert crud_tab.table.rowCount() > 0, f"Expected populated CRUD tab: {crud_tab}"

        # Capture Courses, Instructors (real UIT faculty), Validation Report, and Audit Log tabs
        window.ai_panel.setVisible(False)
        app.processEvents()
        window.tabs.setCurrentWidget(window.courses_tab)
        window.courses_tab.table.selectRow(3)
        app.processEvents()
        assert window.courses_tab.edit_btn.isEnabled()
        assert window.courses_tab.delete_btn.isEnabled()
        assert window.grab().save(str(SCREENSHOT_DIR / "gui_courses_tab.png"))

        window.tabs.setCurrentWidget(window.instructors_tab)
        app.processEvents()
        assert window.instructors_tab.table.rowCount() == 58, (
            f"Expected 58 authentic UIT instructors, got {window.instructors_tab.table.rowCount()}"
        )
        for r in range(window.instructors_tab.table.rowCount()):
            name_item = window.instructors_tab.table.item(r, 1)
            assert name_item is not None and "Faculty 0" not in name_item.text()
        assert window.grab().save(str(SCREENSHOT_DIR / "gui_instructors_tab.png"))

        window.tabs.setCurrentIndex(window._validation_tab_index)
        app.processEvents()
        assert window.grab().save(str(SCREENSHOT_DIR / "gui_validation_tab.png"))

        window.tabs.setCurrentIndex(window._validation_tab_index + 1)
        app.processEvents()
        assert window.grab().save(str(SCREENSHOT_DIR / "gui_audit_tab.png"))

        window.tabs.setCurrentIndex(0)
        app.processEvents()
        print(
            "PASS: Verified filter modes, empty-day toggle, reference PDF/CSV export, and CRUD/Validation/Audit tabs"
        )

        # 4. TT-DEMO-CONFLICT validation & red cells screenshot
        assert window.select_timetable("TT-DEMO-CONFLICT")
        window.render_timetable_grid("SEC-BSSE-6A")
        conflicts = window.handle_validate_clicked()
        assert len(conflicts) > 0, "Expected conflicts in TT-DEMO-CONFLICT"
        assert window.current_timetable.status == TimetableStatus.INVALID
        assert len(window.grid_widget.conflict_cell_coords) > 0, "Expected red conflict cells"
        app.processEvents()
        conflict_shot = SCREENSHOT_DIR / "gui_conflict_demo.png"
        assert window.grab().save(str(conflict_shot)), "Failed to save gui_conflict_demo.png"
        assert conflict_shot.is_file() and conflict_shot.stat().st_size > 0
        print(
            f"PASS: TT-DEMO-CONFLICT validated ({len(conflicts)} conflicts, "
            f"{len(window.grid_widget.conflict_cell_coords)} red cells) -> {conflict_shot}"
        )

        # 5. Generate timetable via MainWindow
        window.handle_generate_clicked()
        gen_tt = window.current_timetable
        gen_conflicts = window.handle_validate_clicked()
        assert len(gen_conflicts) == 0, f"Generated timetable had conflicts: {gen_conflicts}"
        assert gen_tt.status == TimetableStatus.VALID
        print(f"PASS: Generated timetable {gen_tt.timetable_id} with {len(gen_tt.entries)} entries and 0 conflicts")

        # 6. EditDialog conflicting edit rejected & valid edit accepted
        target_entry = next(
            e for e in gen_tt.entries if ds.get_course(e.course_code).session_duration_slots == 1
        )
        dlg = EditDialog(target_entry, gen_tt, ds, edit_service=window.edit_service, parent=window)
        conf_opts, valid_opts = _find_conflicting_and_valid_options(dlg, gen_tt, ds, target_entry)
        assert conf_opts is not None, "Could not find a conflicting edit option for smoke test"
        assert valid_opts is not None, "Could not find a valid edit option for smoke test"

        before_snapshot = gen_tt.clone().to_dict()
        _set_edit_dialog_values(dlg, *conf_opts)
        assert "No conflicts" not in dlg.validation_label.text()
        dlg._on_apply_clicked()
        assert dlg.last_result is not None and not dlg.last_result.success
        assert dlg.result() != QDialog.DialogCode.Accepted
        assert gen_tt.to_dict()["entries"] == before_snapshot["entries"]
        print("PASS: EditDialog rejected conflicting edit and left timetable unchanged")

        audit_before = len(gen_tt.audit_log)
        _set_edit_dialog_values(dlg, *valid_opts)
        assert "No conflicts" in dlg.validation_label.text()
        dlg._on_apply_clicked()
        assert dlg.last_result is not None and dlg.last_result.success
        assert dlg.result() == QDialog.DialogCode.Accepted
        assert len(gen_tt.audit_log) == audit_before + 1
        assert gen_tt.audit_log[-1]["source"] == "MANUAL"
        updated_entry = gen_tt.get_entry(target_entry.entry_id)
        assert updated_entry is not None and updated_entry.slot_id == valid_opts[1]
        print("PASS: EditDialog accepted valid edit, updated timetable, and logged MANUAL audit")

        # 7. AI Panel UIT Persona + conversational NL prompt against TT-FALL2026-REF
        assert window.select_timetable("TT-FALL2026-REF")
        window.render_timetable_grid("SEC-BSSE-6A")
        window.ai_panel.setVisible(True)
        persona_prop = window.ai_panel.submit_prompt("Who are you?")
        assert persona_prop is not None and persona_prop.is_advisory
        assert window.ai_panel.validation_badge.text() == "UIT ASSISTANT"
        app.processEvents()
        persona_shot = SCREENSHOT_DIR / "gui_ai_persona.png"
        assert window.ai_panel.grab().save(str(persona_shot))

        proposal = window.ai_panel.submit_prompt(
            "Hey, could you please move SCD to Tuesday morning?"
        )
        assert proposal is not None
        assert proposal.is_validated and not proposal.checked_conflicts
        assert "Move CSE-301 to Tuesday" in proposal.structured_command
        assert window.ai_panel.approve_btn.isEnabled()
        app.processEvents()
        ai_shot = SCREENSHOT_DIR / "gui_ai_panel.png"
        assert window.ai_panel.grab().save(str(ai_shot)), "Failed to save gui_ai_panel.png"
        assert ai_shot.is_file() and ai_shot.stat().st_size > 0

        applied = window.ai_panel.apply_current_proposal()
        assert applied, "Expected AI proposal application to succeed"
        ref_tt = window.current_timetable
        cse301_entries = [e for e in ref_tt.entries if e.course_code == "CSE-301"]
        assert cse301_entries, "Expected CSE-301 entries in TT-FALL2026-REF"
        assert all(
            (slot := ds.get_slot(e.slot_id)) is not None
            and slot.day == "Tuesday"
            and slot.start_minutes < 720
            for e in cse301_entries
        ), "Expected all CSE-301 lecture entries moved to Tuesday morning"
        assert window.size().width() == 1280 and window.size().height() == 746
        print(
            f"PASS: AI Persona + conversational NL diff captured ({ai_shot}) and CSE-301 moved to Tuesday morning"
        )

        # 8. Export CSV and PDF after approving valid timetable
        assert window.handle_save_approved_clicked()
        assert ref_tt.status == TimetableStatus.APPROVED
        csv_path = Path(tmp) / "export_test.csv"
        pdf_path = Path(tmp) / "export_test.pdf"
        assert window.handle_export_clicked(CSVExporter(), csv_path)
        assert window.handle_export_clicked(UITPDFExporter(), pdf_path)
        assert csv_path.is_file() and csv_path.stat().st_size > 0
        assert pdf_path.is_file() and pdf_path.read_bytes()[:4] == b"%PDF"
        print("PASS: Approved timetable exported cleanly to CSV and UIT PDF")

        # 9. ApprovalGateError blocks saving TT-DEMO-CONFLICT as APPROVED
        assert window.select_timetable("TT-DEMO-CONFLICT")
        conflict_tt = window.current_timetable
        conflict_tt.status = TimetableStatus.APPROVED
        blocked = False
        try:
            db.save_timetable(conflict_tt, ds)
        except ApprovalGateError:
            blocked = True
        assert blocked, "Expected ApprovalGateError for TT-DEMO-CONFLICT"
        assert not window.handle_save_approved_clicked()
        assert conflict_tt.status == TimetableStatus.INVALID
        print("PASS: ApprovalGateError blocked approving TT-DEMO-CONFLICT")

    print("ALL GUI SMOKE CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
