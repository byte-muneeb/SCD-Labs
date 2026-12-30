"""Reusable CRUD tabs and entity editors for Courses, Instructors, Classrooms, Sections, and TimeSlots."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, QTime, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from src.models.classroom import Classroom, LabRoom, LectureRoom
from src.models.entities import (
    AvailabilityWindow,
    Course,
    Department,
    Instructor,
    IntegrityError,
    StudentSection,
)
from src.models.timeslot import DAYS, TimeSlot, minutes_to_label
from src.models.timetable import SchoolDataset, Timetable
from src.storage.file_database import FileDatabase


_SHORT_PROGRAM_MAP: dict[str, str] = {
    "Bachelor Of Science Software Engineering (4YR)": "BSSE",
    "Bachelor Of Science Computer Science (4YR)": "BSCS",
    "Bachelor Of Engineering Electrical (4YR)": "BEE",
    "Bachelor Of Science Computer Engineering Technology (4YR)": "BCET",
    "Bachelor Of Business Administration (4YR)": "BBA",
}


def _compact_section_label(sec: StudentSection) -> str:
    short_prog = _SHORT_PROGRAM_MAP.get(sec.program, sec.program)
    short_sem = sec.semester.replace("Semester ", "Sem ")
    return f"{short_prog} • {short_sem} ({sec.section_name})"


def _minutes_to_qtime(minutes: int) -> QTime:
    h, m = divmod(max(0, min(1439, int(minutes))), 60)
    return QTime(h, m)


def _qtime_to_minutes(qt: QTime) -> int:
    return qt.hour() * 60 + qt.minute()


class EntityCrudTab(QWidget):
    """Generic table + Add/Edit/Delete CRUD tab backed by FileDatabase."""

    dataset_changed = Signal()

    def __init__(
        self,
        title: str,
        headers: list[str],
        rows_fn: Callable[[], list[tuple[str, list[str]]]],
        add_fn: Callable[[], bool],
        edit_fn: Callable[[str], bool],
        delete_fn: Callable[[str], bool],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._title = title
        self._rows_fn = rows_fn
        self._add_fn = add_fn
        self._edit_fn = edit_fn
        self._delete_fn = delete_fn

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        bar_card = QFrame()
        bar_card.setObjectName("FilterBarCard")
        top_bar = QHBoxLayout(bar_card)
        top_bar.setContentsMargins(12, 8, 12, 8)
        top_bar.setSpacing(10)

        header_lbl = QLabel(title)
        header_lbl.setStyleSheet("font-size: 11.5pt; font-weight: 700; color: #0F172A;")
        top_bar.addWidget(header_lbl)

        self.count_label = QLabel("0 items")
        self.count_label.setStyleSheet(
            "background-color: #F1F5F9; color: #475569; border: 1px solid #E2E8F0; "
            "border-radius: 10px; padding: 2px 10px; font-size: 8.5pt; font-weight: 600;"
        )
        top_bar.addWidget(self.count_label)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(f"Search {title.lower()}...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setMinimumWidth(240)
        self.search_edit.setMaximumWidth(360)
        top_bar.addWidget(self.search_edit)

        top_bar.addStretch()

        self.add_btn = QPushButton("+ Add")
        self.add_btn.setProperty("accent", True)
        self.edit_btn = QPushButton("Edit")
        self.edit_btn.setEnabled(False)
        self.delete_btn = QPushButton("Delete")
        self.delete_btn.setProperty("variant", "danger")
        self.delete_btn.setEnabled(False)
        top_bar.addWidget(self.add_btn)
        top_bar.addWidget(self.edit_btn)
        top_bar.addWidget(self.delete_btn)
        layout.addWidget(bar_card)

        self.table = QTableWidget(0, len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        t_header = self.table.horizontalHeader()
        t_header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        t_header.setStretchLastSection(True)
        layout.addWidget(self.table)

        self.search_edit.textChanged.connect(self._apply_search_filter)
        self.add_btn.clicked.connect(self._on_add)
        self.edit_btn.clicked.connect(self._on_edit)
        self.delete_btn.clicked.connect(self._on_delete)
        self.table.doubleClicked.connect(lambda _idx: self._on_edit())
        self.table.itemSelectionChanged.connect(self._sync_action_buttons)

        self.refresh()

    def refresh(self) -> None:
        """Reload table rows from rows_fn."""
        rows = self._rows_fn()
        self.table.setRowCount(len(rows))
        for r_idx, (entity_id, cols) in enumerate(rows):
            for c_idx, text in enumerate(cols):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                item.setFlags(
                    Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                )
                if c_idx == 0:
                    item.setData(Qt.ItemDataRole.UserRole, entity_id)
                self.table.setItem(r_idx, c_idx, item)
            self.table.setRowHeight(r_idx, 34)
        self.table.resizeColumnsToContents()
        max_col_w = 240 if self.table.columnCount() >= 9 else 320
        min_col_w = 48 if self.table.columnCount() >= 9 else 62
        for c_idx in range(self.table.columnCount() - 1):
            if self.table.columnWidth(c_idx) > max_col_w:
                self.table.setColumnWidth(c_idx, max_col_w)
            elif self.table.columnWidth(c_idx) < min_col_w:
                self.table.setColumnWidth(c_idx, min_col_w)
        self._apply_search_filter(self.search_edit.text())
        self._sync_action_buttons()

    def _apply_search_filter(self, query: str) -> None:
        needle = query.strip().lower()
        total = self.table.rowCount()
        visible = 0
        for r_idx in range(total):
            if not needle:
                matched = True
            else:
                matched = any(
                    needle in (self.table.item(r_idx, c_idx).text().lower())
                    for c_idx in range(self.table.columnCount())
                    if self.table.item(r_idx, c_idx) is not None
                )
            self.table.setRowHidden(r_idx, not matched)
            if matched:
                visible += 1
        if needle:
            self.count_label.setText(f"{visible} of {total} shown")
        else:
            self.count_label.setText(f"{total} items")

    def _sync_action_buttons(self) -> None:
        has_sel = self._selected_entity_id() is not None
        self.edit_btn.setEnabled(has_sel)
        self.delete_btn.setEnabled(has_sel)

    def _selected_entity_id(self) -> str | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        if item is None:
            return None
        val = item.data(Qt.ItemDataRole.UserRole)
        return str(val) if val is not None else None

    def _on_add(self) -> None:
        try:
            if self._add_fn():
                self.refresh()
                self.dataset_changed.emit()
        except (IntegrityError, ValueError, KeyError) as exc:
            QMessageBox.warning(self, f"{self._title} Error", str(exc))

    def _on_edit(self) -> None:
        entity_id = self._selected_entity_id()
        if not entity_id:
            QMessageBox.information(
                self, f"Edit {self._title}", "Please select a row to edit."
            )
            return
        try:
            if self._edit_fn(entity_id):
                self.refresh()
                self.dataset_changed.emit()
        except (IntegrityError, ValueError, KeyError) as exc:
            QMessageBox.warning(self, f"{self._title} Error", str(exc))

    def _on_delete(self) -> None:
        entity_id = self._selected_entity_id()
        if not entity_id:
            QMessageBox.information(
                self, f"Delete {self._title}", "Please select a row to delete."
            )
            return
        reply = QMessageBox.question(
            self,
            f"Confirm Delete",
            f"Delete '{entity_id}' from {self._title}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            if self._delete_fn(entity_id):
                self.refresh()
                self.dataset_changed.emit()
        except (IntegrityError, ValueError, KeyError) as exc:
            QMessageBox.warning(self, "Referential Integrity Error", str(exc))


class CourseDialog(QDialog):
    """Modal editor for creating or updating a Course."""

    def __init__(
        self,
        ds: SchoolDataset,
        course: Course | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._ds = ds
        self._is_edit = course is not None
        self.result_course: Course | None = None

        self.setWindowTitle("Edit Course" if self._is_edit else "Add Course")
        self.setMinimumWidth(480)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.code_edit = QLineEdit(course.course_code if course else "")
        self.code_edit.setReadOnly(self._is_edit)
        self.title_edit = QLineEdit(course.title if course else "")

        self.dept_combo = QComboBox()
        for dept in sorted(ds.departments.values(), key=lambda d: d.dept_code):
            self.dept_combo.addItem(f"{dept.dept_code} — {dept.name}", dept.dept_code)
        if course:
            idx = self.dept_combo.findData(course.dept_code)
            if idx >= 0:
                self.dept_combo.setCurrentIndex(idx)

        self.theory_spin = QSpinBox()
        self.theory_spin.setRange(0, 6)
        self.theory_spin.setValue(course.theory_credits if course else 3)

        self.lab_spin = QSpinBox()
        self.lab_spin.setRange(0, 6)
        self.lab_spin.setValue(course.lab_credits if course else 0)

        self.sessions_spin = QSpinBox()
        self.sessions_spin.setRange(1, 10)
        self.sessions_spin.setValue(course.weekly_sessions if course else 3)

        self.duration_spin = QSpinBox()
        self.duration_spin.setRange(1, 6)
        self.duration_spin.setValue(course.session_duration_slots if course else 1)

        self.requires_lab_chk = QCheckBox("Requires Lab Room")
        self.requires_lab_chk.setChecked(course.requires_lab if course else False)

        self.inst_combo = QComboBox()
        for inst in sorted(ds.instructors.values(), key=lambda i: (i.full_name, i.instructor_id)):
            self.inst_combo.addItem(inst.display_name(), inst.instructor_id)
        if course:
            idx = self.inst_combo.findData(course.assigned_instructor_id)
            if idx >= 0:
                self.inst_combo.setCurrentIndex(idx)

        self.section_combo = QComboBox()
        for sec in sorted(ds.sections.values(), key=lambda s: s.section_id):
            self.section_combo.addItem(sec.display_name(), sec.section_id)
        if course:
            idx = self.section_combo.findData(course.section_id)
            if idx >= 0:
                self.section_combo.setCurrentIndex(idx)

        self.offering_edit = QLineEdit(course.offering_code if course else "")

        form.addRow("Course Code:", self.code_edit)
        form.addRow("Title:", self.title_edit)
        form.addRow("Department:", self.dept_combo)
        form.addRow("Theory Credits:", self.theory_spin)
        form.addRow("Lab Credits:", self.lab_spin)
        form.addRow("Weekly Sessions:", self.sessions_spin)
        form.addRow("Session Duration (Slots):", self.duration_spin)
        form.addRow("", self.requires_lab_chk)
        form.addRow("Assigned Instructor:", self.inst_combo)
        form.addRow("Section:", self.section_combo)
        form.addRow("Offering Code:", self.offering_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_accept(self) -> None:
        code = self.code_edit.text().strip()
        title = self.title_edit.text().strip()
        if not code:
            QMessageBox.warning(self, "Invalid Course", "Course Code is required.")
            return
        if not title:
            QMessageBox.warning(self, "Invalid Course", "Course Title is required.")
            return
        if not self._is_edit and code in self._ds.courses:
            QMessageBox.warning(
                self, "Duplicate Course", f"Course '{code}' already exists."
            )
            return
        try:
            self.result_course = Course(
                course_code=code,
                title=title,
                dept_code=str(self.dept_combo.currentData() or ""),
                theory_credits=self.theory_spin.value(),
                lab_credits=self.lab_spin.value(),
                weekly_sessions=self.sessions_spin.value(),
                session_duration_slots=self.duration_spin.value(),
                requires_lab=self.requires_lab_chk.isChecked(),
                assigned_instructor_id=str(self.inst_combo.currentData() or ""),
                section_id=str(self.section_combo.currentData() or ""),
                offering_code=self.offering_edit.text().strip(),
            )
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Course", str(exc))
            return
        self.accept()


class InstructorDialog(QDialog):
    """Modal editor for an Instructor with an editable availability sub-table."""

    def __init__(
        self,
        ds: SchoolDataset,
        instructor: Instructor | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._ds = ds
        self._is_edit = instructor is not None
        self.result_instructor: Instructor | None = None
        self._windows: list[AvailabilityWindow] = (
            [AvailabilityWindow(w.day, w.start_minutes, w.end_minutes) for w in instructor.availability]
            if instructor
            else []
        )

        self.setWindowTitle("Edit Instructor" if self._is_edit else "Add Instructor")
        self.setMinimumWidth(560)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.id_edit = QLineEdit(instructor.instructor_id if instructor else "")
        self.id_edit.setReadOnly(self._is_edit)
        self.name_edit = QLineEdit(instructor.full_name if instructor else "")
        self.short_edit = QLineEdit(instructor.short_code if instructor else "")

        self.dept_combo = QComboBox()
        for dept in sorted(ds.departments.values(), key=lambda d: d.dept_code):
            self.dept_combo.addItem(f"{dept.dept_code} — {dept.name}", dept.dept_code)
        if instructor:
            idx = self.dept_combo.findData(instructor.dept_code)
            if idx >= 0:
                self.dept_combo.setCurrentIndex(idx)

        self.qualified_edit = QLineEdit(
            ", ".join(instructor.qualified_courses) if instructor else ""
        )
        self.qualified_edit.setPlaceholderText("Comma-separated course codes, e.g. CSE-301, CSE-301 (P)")

        form.addRow("Instructor ID:", self.id_edit)
        form.addRow("Full Name:", self.name_edit)
        form.addRow("Short Code:", self.short_edit)
        form.addRow("Department:", self.dept_combo)
        form.addRow("Qualified Courses:", self.qualified_edit)
        layout.addLayout(form)

        avail_group = QGroupBox("Weekly Availability Windows")
        avail_layout = QVBoxLayout(avail_group)

        self.avail_table = QTableWidget(0, 3)
        self.avail_table.setHorizontalHeaderLabels(["Day", "Start", "End"])
        self.avail_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.avail_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.avail_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.avail_table.verticalHeader().setVisible(False)
        self.avail_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.avail_table.setMinimumHeight(140)
        avail_layout.addWidget(self.avail_table)

        ctrl_row = QHBoxLayout()
        self.win_day_combo = QComboBox()
        for day in DAYS:
            self.win_day_combo.addItem(day, day)
        self.win_start_edit = QTimeEdit(_minutes_to_qtime(510))
        self.win_start_edit.setDisplayFormat("HH:mm")
        self.win_end_edit = QTimeEdit(_minutes_to_qtime(1045))
        self.win_end_edit.setDisplayFormat("HH:mm")
        self.add_win_btn = QPushButton("Add Window")
        self.remove_win_btn = QPushButton("Remove Window")

        ctrl_row.addWidget(self.win_day_combo)
        ctrl_row.addWidget(QLabel("Start:"))
        ctrl_row.addWidget(self.win_start_edit)
        ctrl_row.addWidget(QLabel("End:"))
        ctrl_row.addWidget(self.win_end_edit)
        ctrl_row.addWidget(self.add_win_btn)
        ctrl_row.addWidget(self.remove_win_btn)
        avail_layout.addLayout(ctrl_row)

        layout.addWidget(avail_group)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.add_win_btn.clicked.connect(self._on_add_window)
        self.remove_win_btn.clicked.connect(self._on_remove_window)
        self._refresh_windows_table()

    def _refresh_windows_table(self) -> None:
        self.avail_table.setRowCount(len(self._windows))
        for r_idx, win in enumerate(self._windows):
            for c_idx, text in enumerate(
                (
                    win.day,
                    minutes_to_label(win.start_minutes),
                    minutes_to_label(win.end_minutes),
                )
            ):
                item = QTableWidgetItem(text)
                item.setFlags(
                    Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                )
                self.avail_table.setItem(r_idx, c_idx, item)

    def _on_add_window(self) -> None:
        day = str(self.win_day_combo.currentData())
        start_m = _qtime_to_minutes(self.win_start_edit.time())
        end_m = _qtime_to_minutes(self.win_end_edit.time())
        try:
            win = AvailabilityWindow(day=day, start_minutes=start_m, end_minutes=end_m)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Availability Window", str(exc))
            return
        self._windows.append(win)
        self._refresh_windows_table()

    def _on_remove_window(self) -> None:
        row = self.avail_table.currentRow()
        if 0 <= row < len(self._windows):
            self._windows.pop(row)
            self._refresh_windows_table()

    def _on_accept(self) -> None:
        inst_id = self.id_edit.text().strip()
        full_name = self.name_edit.text().strip()
        short_code = self.short_edit.text().strip()
        if not inst_id or not full_name or not short_code:
            QMessageBox.warning(
                self,
                "Invalid Instructor",
                "Instructor ID, Full Name, and Short Code are required.",
            )
            return
        if not self._is_edit and inst_id in self._ds.instructors:
            QMessageBox.warning(
                self, "Duplicate Instructor", f"Instructor '{inst_id}' already exists."
            )
            return

        qualified = [
            c.strip() for c in self.qualified_edit.text().split(",") if c.strip()
        ]
        self.result_instructor = Instructor(
            instructor_id=inst_id,
            full_name=full_name,
            short_code=short_code,
            dept_code=str(self.dept_combo.currentData() or ""),
            qualified_courses=qualified,
            availability=list(self._windows),
        )
        self.accept()


class ClassroomDialog(QDialog):
    """Modal editor for polymorphic LectureRoom and LabRoom entities."""

    def __init__(
        self,
        ds: SchoolDataset,
        classroom: Classroom | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._ds = ds
        self._is_edit = classroom is not None
        self.result_classroom: Classroom | None = None

        self.setWindowTitle("Edit Classroom" if self._is_edit else "Add Classroom")
        self.setMinimumWidth(440)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.id_edit = QLineEdit(classroom.room_id if classroom else "")
        self.id_edit.setReadOnly(self._is_edit)
        self.number_edit = QLineEdit(classroom.room_number if classroom else "")

        self.capacity_spin = QSpinBox()
        self.capacity_spin.setRange(1, 500)
        self.capacity_spin.setValue(classroom.capacity if classroom else 50)

        self.type_combo = QComboBox()
        self.type_combo.addItem("Lecture", "Lecture")
        self.type_combo.addItem("Lab", "Lab")
        if isinstance(classroom, LabRoom):
            self.type_combo.setCurrentIndex(1)

        form.addRow("Room ID:", self.id_edit)
        form.addRow("Room Number:", self.number_edit)
        form.addRow("Capacity:", self.capacity_spin)
        form.addRow("Room Type:", self.type_combo)
        layout.addLayout(form)

        self.lecture_group = QGroupBox("Lecture Room Options")
        lec_form = QFormLayout(self.lecture_group)
        self.projector_chk = QCheckBox("Has Projector")
        self.projector_chk.setChecked(
            classroom.has_projector if isinstance(classroom, LectureRoom) else True
        )
        lec_form.addRow("", self.projector_chk)
        layout.addWidget(self.lecture_group)

        self.lab_group = QGroupBox("Lab Room Options")
        lab_form = QFormLayout(self.lab_group)
        self.workstation_spin = QSpinBox()
        self.workstation_spin.setRange(0, 500)
        self.workstation_spin.setValue(
            classroom.workstation_count if isinstance(classroom, LabRoom) else 40
        )
        self.lab_cat_edit = QLineEdit(
            classroom.lab_category if isinstance(classroom, LabRoom) else "CS"
        )
        self.allow_theory_chk = QCheckBox("Allow Theory Lectures")
        self.allow_theory_chk.setChecked(
            classroom.allow_theory if isinstance(classroom, LabRoom) else False
        )
        lab_form.addRow("Workstation Count:", self.workstation_spin)
        lab_form.addRow("Lab Category:", self.lab_cat_edit)
        lab_form.addRow("", self.allow_theory_chk)
        layout.addWidget(self.lab_group)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.type_combo.currentIndexChanged.connect(self._sync_type_fields)
        self._sync_type_fields()

    def _sync_type_fields(self) -> None:
        is_lab = self.type_combo.currentData() == "Lab"
        self.lecture_group.setEnabled(not is_lab)
        self.lab_group.setEnabled(is_lab)

    def _on_accept(self) -> None:
        room_id = self.id_edit.text().strip()
        room_number = self.number_edit.text().strip()
        if not self._is_edit and room_id in self._ds.classrooms:
            QMessageBox.warning(
                self, "Duplicate Classroom", f"Classroom '{room_id}' already exists."
            )
            return
        try:
            if self.type_combo.currentData() == "Lab":
                self.result_classroom = LabRoom(
                    room_id=room_id,
                    room_number=room_number,
                    capacity=self.capacity_spin.value(),
                    workstation_count=self.workstation_spin.value(),
                    lab_category=self.lab_cat_edit.text().strip() or "CS",
                    allow_theory=self.allow_theory_chk.isChecked(),
                )
            else:
                self.result_classroom = LectureRoom(
                    room_id=room_id,
                    room_number=room_number,
                    capacity=self.capacity_spin.value(),
                    has_projector=self.projector_chk.isChecked(),
                )
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Classroom", str(exc))
            return
        self.accept()


class SectionDialog(QDialog):
    """Modal editor for a StudentSection."""

    def __init__(
        self,
        ds: SchoolDataset,
        section: StudentSection | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._ds = ds
        self._is_edit = section is not None
        self.result_section: StudentSection | None = None

        self.setWindowTitle("Edit Section" if self._is_edit else "Add Section")
        self.setMinimumWidth(460)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.id_edit = QLineEdit(section.section_id if section else "")
        self.id_edit.setReadOnly(self._is_edit)
        self.program_edit = QLineEdit(section.program if section else "")
        self.semester_edit = QLineEdit(section.semester if section else "")
        self.name_edit = QLineEdit(section.section_name if section else "")
        self.batch_edit = QLineEdit(section.batch_code if section else "")
        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, 500)
        self.count_spin.setValue(section.student_count if section else 45)

        form.addRow("Section ID:", self.id_edit)
        form.addRow("Program:", self.program_edit)
        form.addRow("Semester:", self.semester_edit)
        form.addRow("Section Name:", self.name_edit)
        form.addRow("Batch Code:", self.batch_edit)
        form.addRow("Student Count:", self.count_spin)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_accept(self) -> None:
        sec_id = self.id_edit.text().strip()
        program = self.program_edit.text().strip()
        semester = self.semester_edit.text().strip()
        sec_name = self.name_edit.text().strip()
        if not sec_id or not program or not semester or not sec_name:
            QMessageBox.warning(
                self,
                "Invalid Section",
                "Section ID, Program, Semester, and Section Name are required.",
            )
            return
        if not self._is_edit and sec_id in self._ds.sections:
            QMessageBox.warning(
                self, "Duplicate Section", f"Section '{sec_id}' already exists."
            )
            return
        try:
            self.result_section = StudentSection(
                section_id=sec_id,
                program=program,
                semester=semester,
                section_name=sec_name,
                batch_code=self.batch_edit.text().strip(),
                student_count=self.count_spin.value(),
            )
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Section", str(exc))
            return
        self.accept()


class TimeSlotDialog(QDialog):
    """Modal editor for adding or replacing an immutable TimeSlot."""

    def __init__(
        self,
        ds: SchoolDataset,
        slot: TimeSlot | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._ds = ds
        self._is_edit = slot is not None
        self.result_slot: TimeSlot | None = None

        self.setWindowTitle("Edit Time Slot" if self._is_edit else "Add Time Slot")
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.id_edit = QLineEdit(slot.slot_id if slot else "")
        self.id_edit.setReadOnly(self._is_edit)

        self.day_combo = QComboBox()
        for day in DAYS:
            self.day_combo.addItem(day, day)
        if slot:
            idx = self.day_combo.findData(slot.day)
            if idx >= 0:
                self.day_combo.setCurrentIndex(idx)

        self.start_edit = QTimeEdit(
            _minutes_to_qtime(slot.start_minutes if slot else 510)
        )
        self.start_edit.setDisplayFormat("HH:mm")
        self.end_edit = QTimeEdit(
            _minutes_to_qtime(slot.end_minutes if slot else 565)
        )
        self.end_edit.setDisplayFormat("HH:mm")
        self.lab_chk = QCheckBox("Multi-slot Lab Block")
        self.lab_chk.setChecked(slot.is_lab_block if slot else False)

        form.addRow("Slot ID:", self.id_edit)
        form.addRow("Day:", self.day_combo)
        form.addRow("Start Time (24h):", self.start_edit)
        form.addRow("End Time (24h):", self.end_edit)
        form.addRow("", self.lab_chk)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_accept(self) -> None:
        slot_id = self.id_edit.text().strip()
        if not slot_id:
            QMessageBox.warning(self, "Invalid Time Slot", "Slot ID is required.")
            return
        if not self._is_edit and slot_id in self._ds.timeslots:
            QMessageBox.warning(
                self, "Duplicate Time Slot", f"Time slot '{slot_id}' already exists."
            )
            return
        try:
            self.result_slot = TimeSlot(
                slot_id=slot_id,
                day=str(self.day_combo.currentData()),
                start_minutes=_qtime_to_minutes(self.start_edit.time()),
                end_minutes=_qtime_to_minutes(self.end_edit.time()),
                is_lab_block=self.lab_chk.isChecked(),
            )
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Time Slot", str(exc))
            return
        self.accept()


class CoursesTab(EntityCrudTab):
    """CRUD tab for managing Courses."""

    def __init__(
        self,
        db: FileDatabase,
        ds: SchoolDataset,
        timetables_fn: Callable[[], list[Timetable]],
        parent: QWidget | None = None,
    ) -> None:
        self._db = db
        self._ds = ds
        self._timetables_fn = timetables_fn
        super().__init__(
            "Courses",
            [
                "Code",
                "Title",
                "Dept",
                "Credits",
                "Sessions",
                "Dur",
                "Type",
                "Instructor",
                "Section",
                "Offering",
            ],
            self._rows,
            self._add,
            self._edit,
            self._delete,
            parent=parent,
        )

    def set_dataset(self, ds: SchoolDataset) -> None:
        self._ds = ds
        self.refresh()

    def _rows(self) -> list[tuple[str, list[str]]]:
        items: list[tuple[str, list[str]]] = []
        for code in sorted(self._ds.courses):
            c = self._ds.courses[code]
            inst = self._ds.get_instructor(c.assigned_instructor_id)
            sec = self._ds.get_section(c.section_id)
            items.append(
                (
                    c.course_code,
                    [
                        c.course_code,
                        c.title,
                        c.dept_code,
                        c.credit_label(),
                        str(c.weekly_sessions),
                        str(c.session_duration_slots),
                        c.kind_label(),
                        inst.display_name() if inst else c.assigned_instructor_id,
                        _compact_section_label(sec) if sec else c.section_id,
                        c.offering_code,
                    ],
                )
            )
        return items

    def _add(self) -> bool:
        dlg = CourseDialog(self._ds, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_course is not None:
            self._ds.upsert_course(dlg.result_course)
            self._db.save_dataset(self._ds)
            return True
        return False

    def _edit(self, entity_id: str) -> bool:
        course = self._ds.get_course(entity_id)
        if course is None:
            raise KeyError(f"Unknown course '{entity_id}'.")
        dlg = CourseDialog(self._ds, course=course, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_course is not None:
            self._ds.upsert_course(dlg.result_course)
            self._db.save_dataset(self._ds)
            return True
        return False

    def _delete(self, entity_id: str) -> bool:
        self._ds.remove_course(entity_id, self._timetables_fn())
        self._db.save_dataset(self._ds)
        return True


class InstructorsTab(EntityCrudTab):
    """CRUD tab for managing Instructors and their availability windows."""

    def __init__(
        self,
        db: FileDatabase,
        ds: SchoolDataset,
        timetables_fn: Callable[[], list[Timetable]],
        parent: QWidget | None = None,
    ) -> None:
        self._db = db
        self._ds = ds
        self._timetables_fn = timetables_fn
        super().__init__(
            "Instructors",
            ["ID", "Full Name", "Short", "Dept", "Qualified Courses", "Availability"],
            self._rows,
            self._add,
            self._edit,
            self._delete,
            parent=parent,
        )

    def set_dataset(self, ds: SchoolDataset) -> None:
        self._ds = ds
        self.refresh()

    def _rows(self) -> list[tuple[str, list[str]]]:
        items: list[tuple[str, list[str]]] = []
        for inst_id in sorted(self._ds.instructors):
            inst = self._ds.instructors[inst_id]
            avail_text = ", ".join(
                f"{w.day[:3]} {minutes_to_label(w.start_minutes)}-{minutes_to_label(w.end_minutes)}"
                for w in inst.availability
            )
            items.append(
                (
                    inst.instructor_id,
                    [
                        inst.instructor_id,
                        inst.full_name,
                        inst.short_code,
                        inst.dept_code,
                        ", ".join(inst.qualified_courses),
                        avail_text,
                    ],
                )
            )
        return items

    def _add(self) -> bool:
        dlg = InstructorDialog(self._ds, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_instructor is not None:
            self._ds.upsert_instructor(dlg.result_instructor)
            self._db.save_dataset(self._ds)
            return True
        return False

    def _edit(self, entity_id: str) -> bool:
        inst = self._ds.get_instructor(entity_id)
        if inst is None:
            raise KeyError(f"Unknown instructor '{entity_id}'.")
        dlg = InstructorDialog(self._ds, instructor=inst, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_instructor is not None:
            self._ds.upsert_instructor(dlg.result_instructor)
            self._db.save_dataset(self._ds)
            return True
        return False

    def _delete(self, entity_id: str) -> bool:
        self._ds.remove_instructor(entity_id, self._timetables_fn())
        self._db.save_dataset(self._ds)
        return True


class ClassroomsTab(EntityCrudTab):
    """CRUD tab for managing LectureRoom and LabRoom entities."""

    def __init__(
        self,
        db: FileDatabase,
        ds: SchoolDataset,
        timetables_fn: Callable[[], list[Timetable]],
        parent: QWidget | None = None,
    ) -> None:
        self._db = db
        self._ds = ds
        self._timetables_fn = timetables_fn
        super().__init__(
            "Classrooms",
            ["Room ID", "Number", "Type", "Capacity", "Details"],
            self._rows,
            self._add,
            self._edit,
            self._delete,
            parent=parent,
        )

    def set_dataset(self, ds: SchoolDataset) -> None:
        self._ds = ds
        self.refresh()

    def _rows(self) -> list[tuple[str, list[str]]]:
        items: list[tuple[str, list[str]]] = []
        for room_id in sorted(self._ds.classrooms):
            room = self._ds.classrooms[room_id]
            if isinstance(room, LabRoom):
                details = (
                    f"Workstations: {room.workstation_count}, "
                    f"Category: {room.lab_category}, Allow Theory: {room.allow_theory}"
                )
            elif isinstance(room, LectureRoom):
                details = f"Projector: {room.has_projector}"
            else:
                details = ""
            items.append(
                (
                    room.room_id,
                    [
                        room.room_id,
                        room.room_number,
                        room.room_type,
                        str(room.capacity),
                        details,
                    ],
                )
            )
        return items

    def _add(self) -> bool:
        dlg = ClassroomDialog(self._ds, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_classroom is not None:
            self._ds.upsert_classroom(dlg.result_classroom)
            self._db.save_dataset(self._ds)
            return True
        return False

    def _edit(self, entity_id: str) -> bool:
        room = self._ds.get_room(entity_id)
        if room is None:
            raise KeyError(f"Unknown classroom '{entity_id}'.")
        dlg = ClassroomDialog(self._ds, classroom=room, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_classroom is not None:
            self._ds.upsert_classroom(dlg.result_classroom)
            self._db.save_dataset(self._ds)
            return True
        return False

    def _delete(self, entity_id: str) -> bool:
        self._ds.remove_classroom(entity_id, self._timetables_fn())
        self._db.save_dataset(self._ds)
        return True


class SectionsTab(EntityCrudTab):
    """CRUD tab for managing StudentSection cohorts."""

    def __init__(
        self,
        db: FileDatabase,
        ds: SchoolDataset,
        timetables_fn: Callable[[], list[Timetable]],
        parent: QWidget | None = None,
    ) -> None:
        self._db = db
        self._ds = ds
        self._timetables_fn = timetables_fn
        super().__init__(
            "Sections",
            ["Section ID", "Semester", "Program", "Section", "Batch", "Students"],
            self._rows,
            self._add,
            self._edit,
            self._delete,
            parent=parent,
        )

    def set_dataset(self, ds: SchoolDataset) -> None:
        self._ds = ds
        self.refresh()

    def _rows(self) -> list[tuple[str, list[str]]]:
        items: list[tuple[str, list[str]]] = []
        for sec_id in sorted(self._ds.sections):
            sec = self._ds.sections[sec_id]
            items.append(
                (
                    sec.section_id,
                    [
                        sec.section_id,
                        sec.semester,
                        sec.program,
                        sec.section_name,
                        sec.batch_code,
                        str(sec.student_count),
                    ],
                )
            )
        return items

    def _add(self) -> bool:
        dlg = SectionDialog(self._ds, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_section is not None:
            self._ds.upsert_section(dlg.result_section)
            self._db.save_dataset(self._ds)
            return True
        return False

    def _edit(self, entity_id: str) -> bool:
        sec = self._ds.get_section(entity_id)
        if sec is None:
            raise KeyError(f"Unknown section '{entity_id}'.")
        dlg = SectionDialog(self._ds, section=sec, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_section is not None:
            self._ds.upsert_section(dlg.result_section)
            self._db.save_dataset(self._ds)
            return True
        return False

    def _delete(self, entity_id: str) -> bool:
        self._ds.remove_section(entity_id, self._timetables_fn())
        self._db.save_dataset(self._ds)
        return True


class TimeSlotsTab(EntityCrudTab):
    """CRUD tab for managing TimeSlot definitions across all days (including Sunday)."""

    def __init__(
        self,
        db: FileDatabase,
        ds: SchoolDataset,
        timetables_fn: Callable[[], list[Timetable]],
        parent: QWidget | None = None,
    ) -> None:
        self._db = db
        self._ds = ds
        self._timetables_fn = timetables_fn
        super().__init__(
            "Time Slots",
            ["Slot ID", "Day", "Label", "Duration (min)", "Lab Block"],
            self._rows,
            self._add,
            self._edit,
            self._delete,
            parent=parent,
        )

    def set_dataset(self, ds: SchoolDataset) -> None:
        self._ds = ds
        self.refresh()

    def _rows(self) -> list[tuple[str, list[str]]]:
        day_rank = {day: idx for idx, day in enumerate(DAYS)}
        ordered = sorted(
            self._ds.timeslots.values(),
            key=lambda s: (day_rank.get(s.day, 99), s.start_minutes, s.end_minutes, s.slot_id),
        )
        return [
            (
                slot.slot_id,
                [
                    slot.slot_id,
                    slot.day,
                    slot.format_label(),
                    str(slot.duration_minutes),
                    "Yes" if slot.is_lab_block else "No",
                ],
            )
            for slot in ordered
        ]

    def _add(self) -> bool:
        dlg = TimeSlotDialog(self._ds, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_slot is not None:
            self._ds.upsert_timeslot(dlg.result_slot)
            self._db.save_dataset(self._ds)
            return True
        return False

    def _edit(self, entity_id: str) -> bool:
        slot = self._ds.get_slot(entity_id)
        if slot is None:
            raise KeyError(f"Unknown time slot '{entity_id}'.")
        dlg = TimeSlotDialog(self._ds, slot=slot, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_slot is not None:
            self._ds.upsert_timeslot(dlg.result_slot)
            self._db.save_dataset(self._ds)
            return True
        return False

    def _delete(self, entity_id: str) -> bool:
        self._ds.remove_timeslot(entity_id, self._timetables_fn())
        self._db.save_dataset(self._ds)
        return True


class DepartmentDialog(QDialog):
    """Modal editor for creating or updating an academic Department."""

    def __init__(
        self,
        ds: SchoolDataset,
        dept: Department | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._ds = ds
        self._is_edit = dept is not None
        self.result_department: Department | None = None

        self.setWindowTitle("Edit Department" if self._is_edit else "Add Department")
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.code_edit = QLineEdit(dept.dept_code if dept else "")
        self.code_edit.setReadOnly(self._is_edit)
        self.code_edit.setPlaceholderText("e.g. CS, EE, ET, MSS, BS")
        self.name_edit = QLineEdit(dept.name if dept else "")
        self.name_edit.setPlaceholderText("e.g. Department of Computer Science")

        form.addRow("Department Code:", self.code_edit)
        form.addRow("Department Name:", self.name_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_accept(self) -> None:
        code = self.code_edit.text().strip().upper()
        name = self.name_edit.text().strip()
        if not code or not name:
            QMessageBox.warning(
                self, "Invalid Department", "Department Code and Name are required."
            )
            return
        if not self._is_edit and code in self._ds.departments:
            QMessageBox.warning(
                self, "Duplicate Department", f"Department '{code}' already exists."
            )
            return
        try:
            self.result_department = Department(dept_code=code, name=name)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Department", str(exc))
            return
        self.accept()


class DepartmentsTab(EntityCrudTab):
    """CRUD tab for managing UIT University academic Departments."""

    def __init__(
        self,
        db: FileDatabase,
        ds: SchoolDataset,
        timetables_fn: Callable[[], list[Timetable]],
        parent: QWidget | None = None,
    ) -> None:
        self._db = db
        self._ds = ds
        self._timetables_fn = timetables_fn
        super().__init__(
            "Departments",
            ["Code", "Department Name", "Faculty Count", "Courses Count"],
            self._rows,
            self._add,
            self._edit,
            self._delete,
            parent=parent,
        )

    def set_dataset(self, ds: SchoolDataset) -> None:
        self._ds = ds
        self.refresh()

    def _rows(self) -> list[tuple[str, list[str]]]:
        return [
            (
                dept.dept_code,
                [
                    dept.dept_code,
                    dept.name,
                    str(self._ds.faculty_count(dept.dept_code)),
                    str(self._ds.course_count(dept.dept_code)),
                ],
            )
            for dept in sorted(self._ds.departments.values(), key=lambda d: d.dept_code)
        ]

    def _add(self) -> bool:
        dlg = DepartmentDialog(self._ds, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_department is not None:
            self._ds.upsert_department(dlg.result_department)
            self._db.save_dataset(self._ds)
            return True
        return False

    def _edit(self, entity_id: str) -> bool:
        dept = self._ds.get_department(entity_id)
        if dept is None:
            raise KeyError(f"Unknown department '{entity_id}'.")
        dlg = DepartmentDialog(self._ds, dept=dept, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_department is not None:
            self._ds.upsert_department(dlg.result_department)
            self._db.save_dataset(self._ds)
            return True
        return False

    def _delete(self, entity_id: str) -> bool:
        self._ds.remove_department(entity_id, self._timetables_fn())
        self._db.save_dataset(self._ds)
        return True
