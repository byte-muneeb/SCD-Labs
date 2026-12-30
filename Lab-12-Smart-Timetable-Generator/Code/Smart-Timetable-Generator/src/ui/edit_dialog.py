"""Modal manual entry edit and add dialogs with live ConflictValidator feedback."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.engine.edit_service import EditResult, TimetableEditService
from src.models.timetable import ScheduleEntry, SchoolDataset, Timetable


class EditDialog(QDialog):
    """Edit a single ScheduleEntry's day, time slot, room, instructor, or lock state."""

    def __init__(
        self,
        entry: ScheduleEntry,
        tt: Timetable,
        ds: SchoolDataset,
        edit_service: TimetableEditService | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._entry = entry
        self._tt = tt
        self._ds = ds
        self._edit_service = edit_service or TimetableEditService()
        self.last_result: EditResult | None = None
        self.removed_entry: bool = False

        self.setWindowTitle(f"Edit Schedule Entry — {entry.entry_id}")
        self.setMinimumWidth(520)

        course = ds.get_course(entry.course_code)
        section = ds.get_section(course.section_id) if course is not None else None
        current_slot = ds.get_slot(entry.slot_id)
        self._requires_lab_block = bool(
            course is not None and course.session_duration_slots > 1
        )
        self._original_slot_id = entry.slot_id

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # Read-only summary box
        summary_box = QGroupBox("Course & Section Summary")
        summary_form = QFormLayout(summary_box)
        course_text = (
            f"{course.course_code} — {course.title} ({course.kind_label()})"
            if course is not None
            else entry.course_code
        )
        section_text = (
            section.display_name()
            if section is not None
            else (course.section_id if course is not None else "")
        )
        summary_form.addRow("Entry ID:", QLabel(entry.entry_id))
        summary_form.addRow("Course:", QLabel(course_text))
        summary_form.addRow("Section:", QLabel(section_text or "—"))
        summary_form.addRow(
            "Slot Requirement:",
            QLabel(
                "Multi-slot Lab Block"
                if self._requires_lab_block
                else "Standard Single Period"
            ),
        )
        root.addWidget(summary_box)

        # Editable assignment box
        edit_box = QGroupBox("Schedule Assignment")
        form = QFormLayout(edit_box)

        self.day_combo = QComboBox()
        days = list(ds.days())
        if current_slot is not None and current_slot.day not in days:
            days.append(current_slot.day)
        for day in days:
            self.day_combo.addItem(day, day)
        if current_slot is not None:
            idx = self.day_combo.findData(current_slot.day)
            if idx >= 0:
                self.day_combo.setCurrentIndex(idx)

        self.slot_combo = QComboBox()

        self.room_combo = QComboBox()
        for room in sorted(
            ds.classrooms.values(), key=lambda r: (r.room_number, r.room_id)
        ):
            self.room_combo.addItem(
                f"{room.room_number} ({room.room_type}, cap {room.capacity})",
                room.room_id,
            )
        room_idx = self.room_combo.findData(entry.room_id)
        if room_idx >= 0:
            self.room_combo.setCurrentIndex(room_idx)

        self.instructor_combo = QComboBox()
        for inst in sorted(
            ds.instructors.values(), key=lambda i: (i.full_name, i.instructor_id)
        ):
            self.instructor_combo.addItem(inst.display_name(), inst.instructor_id)
        inst_idx = self.instructor_combo.findData(entry.instructor_id)
        if inst_idx >= 0:
            self.instructor_combo.setCurrentIndex(inst_idx)

        self.lock_checkbox = QCheckBox(
            "Lock this slot (prevent AI gap optimizer from moving it)"
        )
        self.lock_checkbox.setChecked(bool(entry.is_locked))

        form.addRow("Day:", self.day_combo)
        form.addRow("Time Slot:", self.slot_combo)
        form.addRow("Classroom:", self.room_combo)
        form.addRow("Instructor:", self.instructor_combo)
        form.addRow("", self.lock_checkbox)
        root.addWidget(edit_box)

        # Live validation feedback
        self.validation_label = QLabel()
        self.validation_label.setWordWrap(True)
        self.validation_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        root.addWidget(self.validation_label)

        # Action buttons
        btn_row = QHBoxLayout()
        self.remove_btn = QPushButton("Remove from Schedule")
        self.remove_btn.setProperty("variant", "danger")
        btn_row.addWidget(self.remove_btn)
        btn_row.addStretch()
        self.cancel_btn = QPushButton("Cancel")
        self.apply_btn = QPushButton("Apply Changes")
        self.apply_btn.setProperty("accent", True)
        self.apply_btn.setDefault(True)
        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(self.apply_btn)
        root.addLayout(btn_row)

        self.day_combo.currentIndexChanged.connect(self._populate_slots_for_day)
        self.slot_combo.currentIndexChanged.connect(self._update_live_validation)
        self.room_combo.currentIndexChanged.connect(self._update_live_validation)
        self.instructor_combo.currentIndexChanged.connect(self._update_live_validation)
        self.remove_btn.clicked.connect(self._on_remove_clicked)
        self.cancel_btn.clicked.connect(self.reject)
        self.apply_btn.clicked.connect(self._on_apply_clicked)

        self._populate_slots_for_day()
        self._update_live_validation()

    def _populate_slots_for_day(self) -> None:
        selected_day = self.day_combo.currentData() or ""
        previous_slot_id = self.slot_combo.currentData() or self._original_slot_id

        self.slot_combo.blockSignals(True)
        self.slot_combo.clear()

        matching_slots = [
            slot
            for slot in self._ds.slots_for_day(selected_day)
            if slot.is_lab_block == self._requires_lab_block
        ]
        for slot in matching_slots:
            self.slot_combo.addItem(
                f"{slot.format_label()} ({slot.slot_id})", slot.slot_id
            )

        orig_slot = self._ds.get_slot(self._original_slot_id)
        if (
            orig_slot is not None
            and orig_slot.day == selected_day
            and self.slot_combo.findData(orig_slot.slot_id) < 0
        ):
            self.slot_combo.addItem(
                f"{orig_slot.format_label()} ({orig_slot.slot_id}) [Current - Type Mismatch]",
                orig_slot.slot_id,
            )

        idx = self.slot_combo.findData(previous_slot_id)
        if idx < 0 and orig_slot is not None and orig_slot.day == selected_day:
            idx = self.slot_combo.findData(orig_slot.slot_id)
        if idx >= 0:
            self.slot_combo.setCurrentIndex(idx)

        self.slot_combo.blockSignals(False)
        self._update_live_validation()

    def _proposed_values(self) -> tuple[str, str, str]:
        slot_id = str(self.slot_combo.currentData() or self._entry.slot_id)
        room_id = str(self.room_combo.currentData() or self._entry.room_id)
        instructor_id = str(
            self.instructor_combo.currentData() or self._entry.instructor_id
        )
        return slot_id, room_id, instructor_id

    def _update_live_validation(self) -> None:
        slot_id, room_id, instructor_id = self._proposed_values()
        candidate = self._entry.clone_with(
            slot_id=slot_id,
            room_id=room_id,
            instructor_id=instructor_id,
            is_locked=self.lock_checkbox.isChecked(),
        )
        conflicts = self._edit_service.validator.validate_proposed_change(
            self._tt, candidate, self._ds
        )
        if not conflicts:
            self.validation_label.setText("✔ No conflicts — this change is valid.")
            self.validation_label.setStyleSheet(
                "background-color: #ECFDF5; color: #065F46; "
                "border: 1px solid #6EE7B7; border-radius: 6px; "
                "padding: 10px; font-weight: 600;"
            )
        else:
            bullets = "\n".join(f"• {c.format_report()}" for c in conflicts)
            self.validation_label.setText(bullets)
            self.validation_label.setStyleSheet(
                "background-color: #FEF2F2; color: #991B1B; "
                "border: 1px solid #FCA5A5; border-radius: 6px; "
                "padding: 10px;"
            )

    def _on_remove_clicked(self) -> None:
        reply = QMessageBox.question(
            self,
            "Remove Schedule Entry",
            f"Remove '{self._entry.course_code}' ({self._entry.entry_id}) from this timetable?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        result = self._edit_service.apply_manual_remove(self._tt, self._entry.entry_id)
        self.last_result = result
        if result.success:
            self.removed_entry = True
            self.accept()

    def _on_apply_clicked(self) -> None:
        slot_id, room_id, instructor_id = self._proposed_values()
        result = self._edit_service.apply_manual_edit(
            self._tt,
            self._entry.entry_id,
            self._ds,
            slot_id=slot_id,
            room_id=room_id,
            instructor_id=instructor_id,
            is_locked=self.lock_checkbox.isChecked(),
        )
        self.last_result = result
        if not result.success:
            detail = (
                "\n".join(f"• {c.format_report()}" for c in result.conflicts)
                if result.conflicts
                else result.message
            )
            QMessageBox.warning(self, "Edit rejected", detail)
            self._update_live_validation()
            return
        self.accept()


class AddEntryDialog(QDialog):
    """Add a brand-new ScheduleEntry to a timetable with live ConflictValidator checks."""

    def __init__(
        self,
        tt: Timetable,
        ds: SchoolDataset,
        edit_service: TimetableEditService | None = None,
        *,
        initial_day: str = "",
        initial_slot_id: str = "",
        preferred_section_id: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._tt = tt
        self._ds = ds
        self._edit_service = edit_service or TimetableEditService()
        self._initial_slot_id = initial_slot_id
        self.last_result: EditResult | None = None
        self.created_entry: ScheduleEntry | None = None

        self.setWindowTitle("Add Class to Timetable")
        self.setMinimumWidth(520)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        box = QGroupBox("New Class Assignment")
        form = QFormLayout(box)

        self.course_combo = QComboBox()
        ordered_courses = sorted(
            ds.courses.values(),
            key=lambda c: (0 if c.section_id == preferred_section_id else 1, c.course_code),
        )
        for c in ordered_courses:
            sec = ds.get_section(c.section_id)
            sec_short = f" [{sec.section_id}]" if sec else ""
            self.course_combo.addItem(
                f"{c.course_code} — {c.title} ({c.kind_label()}){sec_short}",
                c.course_code,
            )

        self.day_combo = QComboBox()
        for day in ds.days():
            self.day_combo.addItem(day, day)
        if initial_day:
            idx = self.day_combo.findData(initial_day)
            if idx >= 0:
                self.day_combo.setCurrentIndex(idx)

        self.slot_combo = QComboBox()

        self.room_combo = QComboBox()
        for room in sorted(
            ds.classrooms.values(), key=lambda r: (r.room_number, r.room_id)
        ):
            self.room_combo.addItem(
                f"{room.room_number} ({room.room_type}, cap {room.capacity})",
                room.room_id,
            )

        self.instructor_combo = QComboBox()
        for inst in sorted(
            ds.instructors.values(), key=lambda i: (i.full_name, i.instructor_id)
        ):
            self.instructor_combo.addItem(inst.display_name(), inst.instructor_id)

        self.lock_checkbox = QCheckBox(
            "Lock this slot (prevent AI gap optimizer from moving it)"
        )

        form.addRow("Course:", self.course_combo)
        form.addRow("Day:", self.day_combo)
        form.addRow("Time Slot:", self.slot_combo)
        form.addRow("Classroom:", self.room_combo)
        form.addRow("Instructor:", self.instructor_combo)
        form.addRow("", self.lock_checkbox)
        root.addWidget(box)

        self.validation_label = QLabel()
        self.validation_label.setWordWrap(True)
        root.addWidget(self.validation_label)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.cancel_btn = QPushButton("Cancel")
        self.add_btn = QPushButton("Add Class")
        self.add_btn.setProperty("accent", True)
        self.add_btn.setDefault(True)
        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(self.add_btn)
        root.addLayout(btn_row)

        self.course_combo.currentIndexChanged.connect(self._on_course_changed)
        self.day_combo.currentIndexChanged.connect(self._populate_slots)
        self.slot_combo.currentIndexChanged.connect(self._update_live_validation)
        self.room_combo.currentIndexChanged.connect(self._update_live_validation)
        self.instructor_combo.currentIndexChanged.connect(self._update_live_validation)
        self.cancel_btn.clicked.connect(self.reject)
        self.add_btn.clicked.connect(self._on_add_clicked)

        self._on_course_changed()

    def _next_entry_id(self) -> str:
        existing = {e.entry_id for e in self._tt.entries}
        n = len(existing) + 1
        while f"ENT-{n:03d}" in existing:
            n += 1
        return f"ENT-{n:03d}"

    def _on_course_changed(self) -> None:
        code = str(self.course_combo.currentData() or "")
        course = self._ds.get_course(code)
        if course is not None:
            idx = self.instructor_combo.findData(course.assigned_instructor_id)
            if idx >= 0:
                self.instructor_combo.setCurrentIndex(idx)
            sec = self._ds.get_section(course.section_id)
            if sec is not None:
                for i in range(self.room_combo.count()):
                    rid = str(self.room_combo.itemData(i))
                    room = self._ds.get_room(rid)
                    if room is not None and room.can_host(course, sec):
                        self.room_combo.setCurrentIndex(i)
                        break
        self._populate_slots()

    def _populate_slots(self) -> None:
        code = str(self.course_combo.currentData() or "")
        course = self._ds.get_course(code)
        need_lab = bool(course is not None and course.session_duration_slots > 1)
        day = str(self.day_combo.currentData() or "")
        prev = str(self.slot_combo.currentData() or self._initial_slot_id)

        self.slot_combo.blockSignals(True)
        self.slot_combo.clear()
        for slot in self._ds.slots_for_day(day):
            if slot.is_lab_block == need_lab:
                self.slot_combo.addItem(
                    f"{slot.format_label()} ({slot.slot_id})", slot.slot_id
                )
        idx = self.slot_combo.findData(prev)
        if idx >= 0:
            self.slot_combo.setCurrentIndex(idx)
        self.slot_combo.blockSignals(False)
        self._update_live_validation()

    def _build_candidate(self) -> ScheduleEntry | None:
        code = str(self.course_combo.currentData() or "")
        slot_id = str(self.slot_combo.currentData() or "")
        room_id = str(self.room_combo.currentData() or "")
        inst_id = str(self.instructor_combo.currentData() or "")
        if not (code and slot_id and room_id and inst_id):
            return None
        course = self._ds.get_course(code)
        return ScheduleEntry(
            entry_id=self._next_entry_id(),
            course_code=code,
            instructor_id=inst_id,
            room_id=room_id,
            slot_id=slot_id,
            offering_tag=course.offering_code if course is not None else "",
            is_locked=self.lock_checkbox.isChecked(),
        )

    def _update_live_validation(self) -> None:
        cand = self._build_candidate()
        if cand is None:
            self.validation_label.setText("Select a valid course, slot, room, and instructor.")
            self.validation_label.setStyleSheet(
                "background-color: #FFFBEB; color: #92400E; "
                "border: 1px solid #FCD34D; border-radius: 6px; padding: 10px;"
            )
            return
        conflicts = self._edit_service.validator.validate_proposed_change(
            self._tt, cand, self._ds
        )
        if not conflicts:
            self.validation_label.setText("✔ No conflicts — ready to add to schedule.")
            self.validation_label.setStyleSheet(
                "background-color: #ECFDF5; color: #065F46; "
                "border: 1px solid #6EE7B7; border-radius: 6px; "
                "padding: 10px; font-weight: 600;"
            )
        else:
            bullets = "\n".join(f"• {c.format_report()}" for c in conflicts)
            self.validation_label.setText(bullets)
            self.validation_label.setStyleSheet(
                "background-color: #FEF2F2; color: #991B1B; "
                "border: 1px solid #FCA5A5; border-radius: 6px; padding: 10px;"
            )

    def _on_add_clicked(self) -> None:
        cand = self._build_candidate()
        if cand is None:
            QMessageBox.warning(self, "Incomplete Entry", "Please select all required fields.")
            return
        result = self._edit_service.apply_manual_add(self._tt, cand, self._ds)
        self.last_result = result
        if not result.success:
            detail = (
                "\n".join(f"• {c.format_report()}" for c in result.conflicts)
                if result.conflicts
                else result.message
            )
            QMessageBox.warning(self, "Cannot Add Class", detail)
            self._update_live_validation()
            return
        self.created_entry = cand
        self.accept()
