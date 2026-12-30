"""Main application window for the UIT Smart University Timetable Generator."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from src.ai.assistant_service import AIAssistantService
from src.engine.edit_service import TimetableEditService
from src.engine.grid_builder import build_grid, build_legend
from src.engine.scheduler import Scheduler
from src.engine.validator import ConflictValidator
from src.export.base import TimetableExporter
from src.export.csv_exporter import CSVExporter
from src.export.pdf_exporter import UITPDFExporter
from src.models.enums import TimetableStatus
from src.models.timeslot import DAY_ORDER
from src.models.timetable import ScheduleEntry, SchoolDataset, Timetable, ValidationConflict
from src.storage.file_database import ApprovalGateError, FileDatabase
from src.ui.ai_panel import AIPanel
from src.ui.edit_dialog import AddEntryDialog, EditDialog
from src.ui.entity_tabs import (
    ClassroomsTab,
    CoursesTab,
    DepartmentsTab,
    InstructorsTab,
    SectionsTab,
    TimeSlotsTab,
)
from src.ui.theme import load_header_logo_pixmap
from src.ui.timetable_grid import CourseLegendWidget, TimetableGridWidget

_STATUS_BADGE_STYLES: dict[TimetableStatus, str] = {
    TimetableStatus.APPROVED: (
        "background-color: #ECFDF5; color: #065F46; "
        "border: 1px solid #6EE7B7; border-radius: 10px; padding: 2px 9px; "
        "font-size: 8pt; font-weight: 700;"
    ),
    TimetableStatus.VALID: (
        "background-color: #EFF6FF; color: #1E40AF; "
        "border: 1px solid #93C5FD; border-radius: 10px; padding: 2px 9px; "
        "font-size: 8pt; font-weight: 700;"
    ),
    TimetableStatus.DRAFT: (
        "background-color: #FFFBEB; color: #92400E; "
        "border: 1px solid #FCD34D; border-radius: 10px; padding: 2px 9px; "
        "font-size: 8pt; font-weight: 700;"
    ),
    TimetableStatus.INVALID: (
        "background-color: #FEF2F2; color: #991B1B; "
        "border: 1px solid #FCA5A5; border-radius: 10px; padding: 2px 9px; "
        "font-size: 8pt; font-weight: 700;"
    ),
}

_AUDIT_SOURCE_COLORS: dict[str, str] = {
    "SYSTEM": "#475569",
    "SCHEDULER": "#1D4ED8",
    "MANUAL": "#B45309",
    "AI_ASSISTANT": "#047857",
}

_SEM_ROMAN_ORDER: dict[str, int] = {
    "Semester I": 1,
    "Semester II": 2,
    "Semester III": 3,
    "Semester IV": 4,
    "Semester V": 5,
    "Semester VI": 6,
    "Semester VII": 7,
    "Semester VIII": 8,
}

_PROGRAM_SHORT_NAMES: dict[str, str] = {
    "Bachelor Of Science Software Engineering (4YR)": "BSSE — Software Engineering",
    "Bachelor Of Science Computer Science (4YR)": "BSCS — Computer Science",
    "Bachelor Of Engineering Electrical (4YR)": "BEE — Electrical Engineering",
    "Bachelor Of Science Computer Engineering Technology (4YR)": "BCET — Computer Eng. Tech.",
    "Bachelor Of Business Administration (4YR)": "BBA — Business Administration",
}


class MainWindow(QMainWindow):
    """Primary desktop window coordinating grid, legend, list view, CRUD tabs, AI & export."""

    def __init__(
        self,
        db: FileDatabase,
        dataset: SchoolDataset,
        timetables: list[Timetable] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.dataset = dataset
        self.timetables: list[Timetable] = list(timetables) if timetables else []
        if not self.timetables:
            self.timetables.append(
                Timetable(
                    timetable_id="TT-DRAFT-01",
                    term_name="Fall 2026",
                    status=TimetableStatus.DRAFT,
                )
            )

        self.validator = ConflictValidator()
        self.edit_service = TimetableEditService(self.validator)
        self._ai_config_path = self.db.db_directory / "ai_config.json"
        self.ai_service = AIAssistantService.from_saved_config(
            self._ai_config_path, validator=self.validator
        )
        self._current_conflicts: list[ValidationConflict] = []
        self._current_timetable: Timetable = self._pick_initial_timetable()

        self.setWindowTitle("UIT University — Smart Timetable Generator")
        self._init_actions()
        self._build_shell()
        self._build_ai_dock()
        self._build_status_bar()

        self._refresh_timetable_selector(select_id=self._current_timetable.timetable_id)
        self._populate_programs()
        self._populate_filter_entities(preferred_id="SEC-BSSE-6A")
        self._refresh_all_views()

        # Start with AI dock collapsed for a full-width, zero-scroll timetable view.
        self.ai_panel.setVisible(False)
        self.ai_toggle_btn.setChecked(False)

    @property
    def current_timetable(self) -> Timetable:
        """Return the currently selected Timetable."""
        return self._current_timetable

    def _pick_initial_timetable(self) -> Timetable:
        for tt in self.timetables:
            if tt.status == TimetableStatus.APPROVED:
                return tt
        for tt in self.timetables:
            if tt.timetable_id == "TT-FALL2026-ALL":
                return tt
        for tt in self.timetables:
            if tt.timetable_id == "TT-FALL2026-REF":
                return tt
        return self.timetables[0]

    def _init_actions(self) -> None:
        self.generate_action = QAction("Generate Timetable", self)
        self.validate_action = QAction("Validate", self)
        self.save_draft_action = QAction("Save Draft", self)
        self.save_approved_action = QAction("Approve & Save", self)
        self.export_pdf_section_action = QAction(
            "Export Active Section PDF (.pdf)", self
        )
        self.export_pdf_action = QAction("Export All Sections UIT PDF (.pdf)", self)
        self.export_csv_section_action = QAction(
            "Export Active Section CSV (.csv)", self
        )
        self.export_csv_action = QAction("Export Full Timetable CSV (.csv)", self)
        self.toggle_ai_action = QAction("AI Assistant", self)
        self.reset_seed_action = QAction("Reset UIT Seed Data", self)

        self.generate_action.triggered.connect(self.handle_generate_clicked)
        self.validate_action.triggered.connect(self.handle_validate_clicked)
        self.save_draft_action.triggered.connect(self.handle_save_draft_clicked)
        self.save_approved_action.triggered.connect(self.handle_save_approved_clicked)
        self.export_pdf_section_action.triggered.connect(
            lambda: self._on_export_pdf_triggered(active_section_only=True)
        )
        self.export_pdf_action.triggered.connect(
            lambda: self._on_export_pdf_triggered(active_section_only=False)
        )
        self.export_csv_section_action.triggered.connect(
            lambda: self._on_export_csv_triggered(active_section_only=True)
        )
        self.export_csv_action.triggered.connect(
            lambda: self._on_export_csv_triggered(active_section_only=False)
        )
        self.toggle_ai_action.triggered.connect(self._on_toggle_ai_panel)
        self.reset_seed_action.triggered.connect(self.handle_reset_seed_clicked)

    def _make_divider(self) -> QFrame:
        line = QFrame()
        line.setObjectName("VerticalDivider")
        line.setFixedHeight(22)
        return line

    def _build_header_bar(self) -> QFrame:
        header = QFrame()
        header.setObjectName("AppHeaderCard")
        row = QHBoxLayout(header)
        row.setContentsMargins(10, 7, 10, 7)
        row.setSpacing(6)

        self.logo_label = QLabel()
        self.logo_label.setStyleSheet(
            "background-color: #FFFFFF; border-radius: 6px; padding: 1px 3px;"
        )
        logo_pix = load_header_logo_pixmap(target_height=30)
        if not logo_pix.isNull():
            self.logo_label.setPixmap(logo_pix)
        row.addWidget(self.logo_label)

        row.addWidget(self._make_divider())

        self.timetable_combo = QComboBox()
        self.timetable_combo.setMinimumWidth(215)
        self.timetable_combo.setMaximumWidth(315)
        self.timetable_combo.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed
        )
        self.timetable_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.timetable_combo.setMinimumContentsLength(24)
        self.timetable_combo.view().setMinimumWidth(340)
        self.timetable_combo.setToolTip("Select an active or stored timetable")
        self.timetable_combo.currentIndexChanged.connect(self._on_timetable_selected)
        row.addWidget(self.timetable_combo)

        self.delete_timetable_btn = QPushButton("Del")
        self.delete_timetable_btn.setProperty("variant", "danger")
        self.delete_timetable_btn.setToolTip("Delete the currently selected schedule")
        self.delete_timetable_btn.clicked.connect(self.handle_delete_timetable_clicked)
        row.addWidget(self.delete_timetable_btn)

        self.header_status_badge = QLabel("DRAFT")
        row.addWidget(self.header_status_badge)

        self.header_conflict_btn = QPushButton("✓ 0 Conflicts")
        self.header_conflict_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.header_conflict_btn.setToolTip("Open Validation Report")
        self.header_conflict_btn.clicked.connect(
            lambda: self.tabs.setCurrentIndex(self._validation_tab_index)
        )
        row.addWidget(self.header_conflict_btn)

        row.addStretch()

        self.generate_btn = QPushButton("Generate")
        self.generate_btn.setProperty("accent", True)
        self.generate_btn.setToolTip(
            "Automatically generate a conflict-free weekly timetable for all programs & semesters"
        )
        self.generate_btn.clicked.connect(self.generate_action.trigger)
        row.addWidget(self.generate_btn)

        self.validate_btn = QPushButton("Validate")
        self.validate_btn.setToolTip("Check all 7 UIT scheduling constraints")
        self.validate_btn.clicked.connect(self.validate_action.trigger)
        row.addWidget(self.validate_btn)

        row.addWidget(self._make_divider())

        self.save_draft_btn = QPushButton("Save Draft")
        self.save_draft_btn.setToolTip("Save timetable changes without approving")
        self.save_draft_btn.clicked.connect(self.save_draft_action.trigger)
        row.addWidget(self.save_draft_btn)

        self.save_approved_btn = QPushButton("Approve")
        self.save_approved_btn.setProperty("variant", "success")
        self.save_approved_btn.setToolTip(
            "Validate and persist timetable as APPROVED"
        )
        self.save_approved_btn.clicked.connect(self.save_approved_action.trigger)
        row.addWidget(self.save_approved_btn)

        self.export_btn = QToolButton()
        self.export_btn.setText("Export  ")
        self.export_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.export_btn.setToolTip("Export schedule to Official UIT PDF or CSV")
        export_menu = QMenu(self.export_btn)
        export_menu.addAction(self.export_pdf_section_action)
        export_menu.addAction(self.export_pdf_action)
        export_menu.addSeparator()
        export_menu.addAction(self.export_csv_section_action)
        export_menu.addAction(self.export_csv_action)
        self.export_btn.setMenu(export_menu)
        row.addWidget(self.export_btn)

        row.addWidget(self._make_divider())

        self.ai_toggle_btn = QPushButton("AI Assistant")
        self.ai_toggle_btn.setCheckable(True)
        self.ai_toggle_btn.setProperty("variant", "ai")
        self.ai_toggle_btn.setToolTip("Open or close the AI Timetable Assistant dock")
        self.ai_toggle_btn.clicked.connect(self._on_ai_button_toggled)
        row.addWidget(self.ai_toggle_btn)

        self.reset_seed_btn = QPushButton("Reset")
        self.reset_seed_btn.setProperty("variant", "danger")
        self.reset_seed_btn.setToolTip(
            "Create a backup and restore default UIT University Fall 2026 seed data"
        )
        self.reset_seed_btn.clicked.connect(self.reset_seed_action.trigger)
        row.addWidget(self.reset_seed_btn)

        return header

    def _build_shell(self) -> None:
        self.setMenuWidget(self._build_header_bar())

        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        root_layout.addWidget(self.tabs, stretch=1)
        self.setCentralWidget(root)

        # 1. Timetable Workspace Tab (Full-height 3-view switcher — ZERO cramped double-scrolling!)
        tt_tab = QWidget()
        tt_layout = QVBoxLayout(tt_tab)
        tt_layout.setContentsMargins(10, 8, 10, 8)
        tt_layout.setSpacing(6)

        control_card = QFrame()
        control_card.setObjectName("FilterBarCard")
        ctrl_vbox = QVBoxLayout(control_card)
        ctrl_vbox.setContentsMargins(10, 6, 10, 6)
        ctrl_vbox.setSpacing(5)

        # Row 1: Filter mode + Cascading Program + Semester/Entity Stepper + Edit Actions
        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(6)

        self.filter_mode_combo = QComboBox()
        self.filter_mode_combo.setMinimumWidth(98)
        self.filter_mode_combo.setMaximumWidth(112)
        self.filter_mode_combo.addItem("Section", "SECTION")
        self.filter_mode_combo.addItem("Instructor", "INSTRUCTOR")
        self.filter_mode_combo.addItem("Room", "ROOM")
        self.filter_mode_combo.addItem("All", "ALL")
        filter_bar.addWidget(self.filter_mode_combo)

        self.program_filter_combo = QComboBox()
        self.program_filter_combo.setMinimumWidth(130)
        self.program_filter_combo.setMaximumWidth(235)
        self.program_filter_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.program_filter_combo.setMinimumContentsLength(12)
        self.program_filter_combo.view().setMinimumWidth(300)
        self.program_filter_combo.setToolTip("Filter sections by UIT degree program")
        filter_bar.addWidget(self.program_filter_combo)

        self.prev_entity_btn = QPushButton("◀")
        self.prev_entity_btn.setProperty("variant", "stepper")
        self.prev_entity_btn.setFixedWidth(30)
        self.prev_entity_btn.setToolTip("Previous semester / entity")
        filter_bar.addWidget(self.prev_entity_btn)

        self.filter_entity_combo = QComboBox()
        self.filter_entity_combo.setMinimumWidth(120)
        self.filter_entity_combo.setMaximumWidth(340)
        self.filter_entity_combo.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.filter_entity_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.filter_entity_combo.setMinimumContentsLength(12)
        self.filter_entity_combo.view().setMinimumWidth(380)
        filter_bar.addWidget(self.filter_entity_combo, stretch=1)

        self.next_entity_btn = QPushButton("▶")
        self.next_entity_btn.setProperty("variant", "stepper")
        self.next_entity_btn.setFixedWidth(30)
        self.next_entity_btn.setToolTip("Next semester / entity")
        filter_bar.addWidget(self.next_entity_btn)

        self.color_code_checkbox = QCheckBox("Colors")
        self.color_code_checkbox.setToolTip("Color-code timetable cells by course")
        self.color_code_checkbox.setChecked(False)
        filter_bar.addWidget(self.color_code_checkbox)

        self.hide_empty_days_checkbox = QCheckBox("Active days")
        self.hide_empty_days_checkbox.setToolTip("Show only days that have scheduled classes")
        self.hide_empty_days_checkbox.setChecked(False)
        filter_bar.addWidget(self.hide_empty_days_checkbox)

        self.add_entry_btn = QPushButton("+ Add")
        self.add_entry_btn.setToolTip("Manually schedule a class onto a free slot")
        filter_bar.addWidget(self.add_entry_btn)

        self.edit_selected_btn = QPushButton("Edit")
        self.edit_selected_btn.setEnabled(False)
        self.edit_selected_btn.setToolTip(
            "Select a scheduled class cell (or double-click any class) to edit"
        )
        filter_bar.addWidget(self.edit_selected_btn)
        ctrl_vbox.addLayout(filter_bar)

        h_div = QFrame()
        h_div.setObjectName("HorizontalDivider")
        ctrl_vbox.addWidget(h_div)

        # Row 2: Active Sheet Title + Live Stats Pill + Full-Height 3-Mode View Switcher
        title_row = QHBoxLayout()
        title_row.setSpacing(6)
        self.header_title_label = QLabel("Time Table: Fall 2026")
        self.header_title_label.setStyleSheet(
            "font-size: 8.5pt; font-weight: 700; color: #1E3A8A;"
        )
        sep_dot = QLabel("•")
        sep_dot.setStyleSheet("color: #94A3B8; font-weight: 700;")
        self.header_subtitle_label = QLabel("")
        self.header_subtitle_label.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed
        )
        self.header_subtitle_label.setStyleSheet(
            "font-size: 8.5pt; font-weight: 700; color: #0F172A;"
        )

        self.view_stats_label = QLabel("0 courses • 0 sessions")
        self.view_stats_label.setStyleSheet(
            "background-color: #F1F5F9; color: #475569; border: 1px solid #E2E8F0; "
            "border-radius: 10px; padding: 2px 7px; font-size: 7.5pt; font-weight: 600;"
        )

        seg_bar = QFrame()
        seg_bar.setObjectName("SegmentedBar")
        seg_row = QHBoxLayout(seg_bar)
        seg_row.setContentsMargins(2, 2, 2, 2)
        seg_row.setSpacing(2)

        self.view_grid_btn = QPushButton("Weekly Grid")
        self.view_legend_btn = QPushButton("Course Legend")
        self.view_list_btn = QPushButton("List View")
        self.view_mode_group = QButtonGroup(self)
        self.view_mode_group.setExclusive(True)
        for idx, btn in enumerate(
            (self.view_grid_btn, self.view_legend_btn, self.view_list_btn)
        ):
            btn.setCheckable(True)
            btn.setProperty("variant", "segment")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.view_mode_group.addButton(btn, idx)
            seg_row.addWidget(btn)
        self.view_grid_btn.setChecked(True)

        title_row.addWidget(self.header_title_label)
        title_row.addWidget(sep_dot)
        title_row.addWidget(self.header_subtitle_label, stretch=1)
        title_row.addWidget(self.view_stats_label)
        title_row.addWidget(seg_bar)
        ctrl_vbox.addLayout(title_row)

        tt_layout.addWidget(control_card)

        # Full-height QStackedWidget: 0=Weekly Grid, 1=Course Legend, 2=Searchable List View
        self.timetable_stack = QStackedWidget()
        self.grid_widget = TimetableGridWidget()
        self.legend_widget = CourseLegendWidget()
        self.list_view_page = self._build_list_view_page()

        self.timetable_stack.addWidget(self.grid_widget)
        self.timetable_stack.addWidget(self.legend_widget)
        self.timetable_stack.addWidget(self.list_view_page)
        tt_layout.addWidget(self.timetable_stack, stretch=1)

        self.tabs.addTab(tt_tab, "Timetable")

        # 2-7. Entity CRUD Tabs (all 6 core FileDatabase collections!)
        tt_provider = lambda: self.timetables
        self.courses_tab = CoursesTab(self.db, self.dataset, tt_provider)
        self.instructors_tab = InstructorsTab(self.db, self.dataset, tt_provider)
        self.classrooms_tab = ClassroomsTab(self.db, self.dataset, tt_provider)
        self.sections_tab = SectionsTab(self.db, self.dataset, tt_provider)
        self.timeslots_tab = TimeSlotsTab(self.db, self.dataset, tt_provider)
        self.departments_tab = DepartmentsTab(self.db, self.dataset, tt_provider)

        self.crud_tabs = [
            self.courses_tab,
            self.instructors_tab,
            self.classrooms_tab,
            self.sections_tab,
            self.timeslots_tab,
            self.departments_tab,
        ]
        self.tabs.addTab(self.courses_tab, "Courses")
        self.tabs.addTab(self.instructors_tab, "Instructors")
        self.tabs.addTab(self.classrooms_tab, "Classrooms")
        self.tabs.addTab(self.sections_tab, "Sections")
        self.tabs.addTab(self.timeslots_tab, "Time Slots")
        self.tabs.addTab(self.departments_tab, "Departments")

        for tab in self.crud_tabs:
            tab.dataset_changed.connect(self._on_dataset_changed)

        # 8. Validation Report Tab
        val_tab = QWidget()
        val_layout = QVBoxLayout(val_tab)
        val_layout.setContentsMargins(12, 10, 12, 10)
        val_layout.setSpacing(8)

        self.validation_banner = QFrame()
        self.validation_banner.setObjectName("BannerCard")
        v_banner_row = QHBoxLayout(self.validation_banner)
        v_banner_row.setContentsMargins(12, 8, 12, 8)
        self.validation_banner_label = QLabel()
        self.validation_banner_label.setWordWrap(True)
        self.validation_fix_ai_btn = QPushButton("Auto-Fix via AI")
        self.validation_fix_ai_btn.setProperty("variant", "ai")
        self.validation_fix_ai_btn.clicked.connect(self._on_auto_fix_conflicts_clicked)
        self.validation_run_btn = QPushButton("Run Validation")
        self.validation_run_btn.clicked.connect(self.handle_validate_clicked)
        v_banner_row.addWidget(self.validation_banner_label, stretch=1)
        v_banner_row.addWidget(self.validation_fix_ai_btn)
        v_banner_row.addWidget(self.validation_run_btn)
        val_layout.addWidget(self.validation_banner)

        self.validation_table = QTableWidget(0, 3)
        self.validation_table.setHorizontalHeaderLabels(["Type", "Message", "Entries"])
        self.validation_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.validation_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.validation_table.setAlternatingRowColors(True)
        self.validation_table.verticalHeader().setVisible(False)
        v_header = self.validation_table.horizontalHeader()
        v_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        v_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        v_header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.validation_table.cellDoubleClicked.connect(
            self._on_validation_row_activated
        )
        val_layout.addWidget(self.validation_table, stretch=1)
        self._validation_tab_index = self.tabs.addTab(val_tab, "Validation")

        # 9. Audit Log Tab
        audit_tab = QWidget()
        audit_layout = QVBoxLayout(audit_tab)
        audit_layout.setContentsMargins(12, 10, 12, 10)
        audit_layout.setSpacing(8)

        audit_banner = QFrame()
        audit_banner.setObjectName("BannerCard")
        a_banner_row = QHBoxLayout(audit_banner)
        a_banner_row.setContentsMargins(12, 8, 12, 8)
        audit_title = QLabel(
            "Schedule Audit History — Tracks automated generation, manual edits, and confirmed AI changes."
        )
        audit_title.setStyleSheet("color: #334155; font-weight: 600;")
        self.audit_count_label = QLabel("0 events")
        self.audit_count_label.setStyleSheet(
            "background-color: #F1F5F9; color: #475569; border: 1px solid #E2E8F0; "
            "border-radius: 10px; padding: 2px 10px; font-size: 8.5pt; font-weight: 600;"
        )
        a_banner_row.addWidget(audit_title, stretch=1)
        a_banner_row.addWidget(self.audit_count_label)
        audit_layout.addWidget(audit_banner)

        self.audit_table = QTableWidget(0, 4)
        self.audit_table.setHorizontalHeaderLabels(
            ["Timestamp", "Source", "Action", "Summary"]
        )
        self.audit_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.audit_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.audit_table.setAlternatingRowColors(True)
        self.audit_table.verticalHeader().setVisible(False)
        a_header = self.audit_table.horizontalHeader()
        a_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        a_header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        a_header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        a_header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        audit_layout.addWidget(self.audit_table, stretch=1)
        self.tabs.addTab(audit_tab, "Audit Log")

        # Signals
        self.filter_mode_combo.currentIndexChanged.connect(self._on_filter_mode_changed)
        self.program_filter_combo.currentIndexChanged.connect(
            self._on_program_filter_changed
        )
        self.filter_entity_combo.currentIndexChanged.connect(
            self._on_filter_entity_changed
        )
        self.prev_entity_btn.clicked.connect(lambda: self._step_filter_entity(-1))
        self.next_entity_btn.clicked.connect(lambda: self._step_filter_entity(1))
        self.color_code_checkbox.toggled.connect(
            lambda _checked: self.render_timetable_grid()
        )
        self.hide_empty_days_checkbox.toggled.connect(
            lambda _checked: self.render_timetable_grid()
        )
        self.view_mode_group.idClicked.connect(self.set_timetable_view_mode)
        self.add_entry_btn.clicked.connect(lambda: self.handle_add_entry_requested())
        self.edit_selected_btn.clicked.connect(self._on_edit_selected_clicked)
        self.grid_widget.cell_edit_requested.connect(self.handle_cell_edit_requested)
        self.grid_widget.empty_cell_activated.connect(self._on_empty_cell_activated)
        self.grid_widget.entry_selection_changed.connect(
            self._sync_edit_button_state
        )

    def _build_list_view_page(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)

        search_row = QHBoxLayout()
        self.list_search_edit = QLineEdit()
        self.list_search_edit.setPlaceholderText(
            "Filter classes by day, course code, title, faculty, room, or section..."
        )
        self.list_search_edit.setClearButtonEnabled(True)
        self.list_search_edit.textChanged.connect(self._apply_list_view_filter)
        hint = QLabel("Double-click any row to edit")
        hint.setStyleSheet("color: #64748B; font-size: 8.5pt;")
        search_row.addWidget(self.list_search_edit, stretch=1)
        search_row.addWidget(hint)
        v.addLayout(search_row)

        self.schedule_list_table = QTableWidget(0, 8)
        self.schedule_list_table.setHorizontalHeaderLabels(
            ["Day", "Time", "Course", "Title", "Type", "Faculty", "Room", "Section"]
        )
        self.schedule_list_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.schedule_list_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.schedule_list_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.schedule_list_table.setAlternatingRowColors(True)
        self.schedule_list_table.verticalHeader().setVisible(False)
        lh = self.schedule_list_table.horizontalHeader()
        lh.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        lh.setStretchLastSection(True)
        self.schedule_list_table.cellDoubleClicked.connect(self._on_list_row_activated)
        self.schedule_list_table.itemSelectionChanged.connect(
            self._sync_edit_button_state
        )
        v.addWidget(self.schedule_list_table, stretch=1)
        return page

    def set_timetable_view_mode(self, mode_index: int) -> None:
        """Switch Timetable sub-view: 0=Weekly Grid, 1=Course Legend, 2=List View."""
        idx = max(0, min(2, int(mode_index)))
        self.timetable_stack.setCurrentIndex(idx)
        btn = self.view_mode_group.button(idx)
        if btn is not None and not btn.isChecked():
            btn.setChecked(True)
        if idx == 0:
            self.grid_widget._recalculate_layout()
        elif idx == 1:
            self.render_course_legend_table()
        elif idx == 2:
            self._render_schedule_list_view()
        self._sync_edit_button_state()

    def _sync_edit_button_state(self, _unused: object = None) -> None:
        cur_idx = self.timetable_stack.currentIndex()
        if cur_idx == 0:
            self.edit_selected_btn.setEnabled(self.grid_widget.has_selected_entry())
        elif cur_idx == 2:
            self.edit_selected_btn.setEnabled(
                self.schedule_list_table.currentRow() >= 0
            )
        else:
            self.edit_selected_btn.setEnabled(False)

    def _build_ai_dock(self) -> None:
        self.ai_panel = AIPanel(
            self.ai_service,
            lambda: (self._current_timetable, self.dataset),
            config_path=self._ai_config_path,
            parent=self,
        )
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.ai_panel)
        self.resizeDocks([self.ai_panel], [305], Qt.Orientation.Horizontal)
        self.ai_panel.timetable_modified.connect(self._on_ai_timetable_modified)
        self.ai_panel.visibilityChanged.connect(self._on_ai_visibility_changed)

    def _build_status_bar(self) -> None:
        bar = self.statusBar()
        self.status_badge = QLabel("DRAFT")
        self.conflict_count_label = QLabel("Conflicts: 0")
        self.conflict_count_label.setStyleSheet(
            "padding: 0 10px; font-weight: 600; color: #334155;"
        )
        self.status_message_label = QLabel("Ready")
        self.status_message_label.setStyleSheet("color: #64748B;")

        bar.addWidget(self.status_badge)
        bar.addWidget(self.conflict_count_label)
        bar.addWidget(self.status_message_label, stretch=1)

    def _current_filter_mode(self) -> str:
        return str(self.filter_mode_combo.currentData() or "SECTION")

    def _current_filter_id(self) -> str:
        return str(self.filter_entity_combo.currentData() or "")

    def _populate_programs(self) -> None:
        prev_prog = str(self.program_filter_combo.currentData() or "")
        programs = sorted({sec.program for sec in self.dataset.sections.values()})
        self.program_filter_combo.blockSignals(True)
        self.program_filter_combo.clear()
        self.program_filter_combo.addItem("All Programs", "")
        for prog in programs:
            short = _PROGRAM_SHORT_NAMES.get(prog, prog)
            self.program_filter_combo.addItem(short, prog)

        if prev_prog and self.program_filter_combo.findData(prev_prog) >= 0:
            self.program_filter_combo.setCurrentIndex(
                self.program_filter_combo.findData(prev_prog)
            )
        else:
            bsse = "Bachelor Of Science Software Engineering (4YR)"
            idx = self.program_filter_combo.findData(bsse)
            self.program_filter_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.program_filter_combo.setToolTip(self.program_filter_combo.currentText())
        self.program_filter_combo.blockSignals(False)

    def _populate_filter_entities(self, preferred_id: str = "") -> None:
        mode = self._current_filter_mode()
        previous_id = preferred_id or self._current_filter_id()

        is_section_mode = mode == "SECTION"
        self.program_filter_combo.setVisible(is_section_mode)

        # If a specific section_id was requested, ensure program filter matches it
        if is_section_mode and preferred_id:
            pref_sec = self.dataset.get_section(preferred_id)
            if pref_sec is not None:
                cur_prog = str(self.program_filter_combo.currentData() or "")
                if cur_prog and cur_prog != pref_sec.program:
                    p_idx = self.program_filter_combo.findData(pref_sec.program)
                    if p_idx >= 0:
                        self.program_filter_combo.blockSignals(True)
                        self.program_filter_combo.setCurrentIndex(p_idx)
                        self.program_filter_combo.setToolTip(
                            self.program_filter_combo.currentText()
                        )
                        self.program_filter_combo.blockSignals(False)

        self.filter_entity_combo.blockSignals(True)
        self.filter_entity_combo.clear()

        if is_section_mode:
            self.filter_entity_combo.setEnabled(True)
            selected_prog = str(self.program_filter_combo.currentData() or "")
            secs = [
                s
                for s in self.dataset.sections.values()
                if not selected_prog or s.program == selected_prog
            ]
            secs.sort(
                key=lambda s: (
                    s.program,
                    _SEM_ROMAN_ORDER.get(s.semester, 99),
                    s.section_name,
                    s.section_id,
                )
            )
            for sec in secs:
                if selected_prog:
                    label = f"{sec.semester} — Section {sec.section_name} ({sec.batch_code})"
                else:
                    short_p = _PROGRAM_SHORT_NAMES.get(sec.program, sec.program).split(" — ")[0]
                    label = f"{short_p} • {sec.semester} ({sec.section_name})"
                self.filter_entity_combo.addItem(label, sec.section_id)
        elif mode == "INSTRUCTOR":
            self.filter_entity_combo.setEnabled(True)
            for inst in sorted(
                self.dataset.instructors.values(),
                key=lambda i: (i.full_name, i.instructor_id),
            ):
                self.filter_entity_combo.addItem(
                    inst.display_name(), inst.instructor_id
                )
        elif mode == "ROOM":
            self.filter_entity_combo.setEnabled(True)
            for room in sorted(
                self.dataset.classrooms.values(),
                key=lambda r: (r.room_number, r.room_id),
            ):
                self.filter_entity_combo.addItem(
                    f"{room.room_number} ({room.room_type})", room.room_id
                )
        else:
            self.filter_entity_combo.addItem("All Sections", "")
            self.filter_entity_combo.setEnabled(False)

        if previous_id:
            idx = self.filter_entity_combo.findData(previous_id)
            if idx >= 0:
                self.filter_entity_combo.setCurrentIndex(idx)
        elif (
            is_section_mode
            and self.filter_entity_combo.findData("SEC-BSSE-6A") >= 0
        ):
            self.filter_entity_combo.setCurrentIndex(
                self.filter_entity_combo.findData("SEC-BSSE-6A")
            )

        self.filter_entity_combo.setToolTip(self.filter_entity_combo.currentText())
        self.filter_entity_combo.blockSignals(False)
        self._sync_stepper_buttons()

    def _sync_stepper_buttons(self) -> None:
        count = self.filter_entity_combo.count()
        idx = self.filter_entity_combo.currentIndex()
        enabled = self.filter_entity_combo.isEnabled() and count > 1
        self.prev_entity_btn.setEnabled(enabled and idx > 0)
        self.next_entity_btn.setEnabled(enabled and 0 <= idx < count - 1)

    def _step_filter_entity(self, delta: int) -> None:
        count = self.filter_entity_combo.count()
        if count <= 1:
            return
        nxt = max(0, min(count - 1, self.filter_entity_combo.currentIndex() + delta))
        if nxt != self.filter_entity_combo.currentIndex():
            self.filter_entity_combo.setCurrentIndex(nxt)

    def _refresh_timetable_selector(self, select_id: str | None = None) -> None:
        target_id = select_id or self._current_timetable.timetable_id
        self.timetable_combo.blockSignals(True)
        self.timetable_combo.clear()
        for tt in self.timetables:
            label = f"{tt.timetable_id} — {tt.term_name}"
            self.timetable_combo.addItem(label, tt.timetable_id)
        idx = self.timetable_combo.findData(target_id)
        if idx >= 0:
            self.timetable_combo.setCurrentIndex(idx)
        self.timetable_combo.setToolTip(self.timetable_combo.currentText())
        self.timetable_combo.blockSignals(False)
        self.delete_timetable_btn.setEnabled(len(self.timetables) > 1)

    def select_timetable(self, timetable_id: str) -> bool:
        """Programmatically select a stored/in-memory timetable by ID."""
        for tt in self.timetables:
            if tt.timetable_id == timetable_id:
                self._current_timetable = tt
                self._current_conflicts = []
                self._refresh_timetable_selector(select_id=timetable_id)
                self._refresh_all_views()
                self.ai_panel.refresh_context()
                return True
        return False

    def _refresh_all_views(self) -> None:
        self._refresh_timetable_tab()
        self._refresh_validation_report()
        self._refresh_audit_log()
        self._refresh_status_bar()
        self._refresh_timetable_selector(select_id=self._current_timetable.timetable_id)

    def _refresh_timetable_tab(self) -> None:
        self.render_timetable_grid()
        self.render_course_legend_table()
        self._render_schedule_list_view()
        self._sync_stepper_buttons()

    def _filtered_entries(self, mode: str, resolved_id: str) -> list[ScheduleEntry]:
        if mode == "SECTION":
            return self._current_timetable.filter_by_section(resolved_id, self.dataset)
        if mode == "INSTRUCTOR":
            return self._current_timetable.filter_by_instructor(resolved_id)
        if mode == "ROOM":
            return self._current_timetable.filter_by_room(resolved_id)
        return list(self._current_timetable.entries)

    def render_timetable_grid(self, filter_id: str = "") -> None:
        """Render the weekly grid for the active filter mode and optional filter_id."""
        mode = self._current_filter_mode()
        if filter_id:
            if mode == "SECTION" and self.filter_entity_combo.findData(filter_id) < 0:
                self._populate_filter_entities(preferred_id=filter_id)
            idx = self.filter_entity_combo.findData(filter_id)
            if idx >= 0:
                self.filter_entity_combo.blockSignals(True)
                self.filter_entity_combo.setCurrentIndex(idx)
                self.filter_entity_combo.setToolTip(
                    self.filter_entity_combo.currentText()
                )
                self.filter_entity_combo.blockSignals(False)
            resolved_id = filter_id
        else:
            resolved_id = self._current_filter_id()

        grid = build_grid(
            self._current_timetable,
            self.dataset,
            filter_mode=mode,
            filter_id=resolved_id,
            include_empty_days=not self.hide_empty_days_checkbox.isChecked(),
        )
        self.header_title_label.setText(grid.title)
        self.header_subtitle_label.setText(grid.subtitle)
        self.header_subtitle_label.setToolTip(grid.subtitle)

        entries = self._filtered_entries(mode, resolved_id)
        distinct_courses = len({e.course_code for e in entries})
        self.view_stats_label.setText(
            f"{distinct_courses} course(s) • {len(entries)} session(s)"
        )

        conflict_ids = {
            eid
            for conflict in self._current_conflicts
            for eid in conflict.involved_entry_ids
        }
        self.grid_widget.render_grid(
            grid,
            conflict_entry_ids=conflict_ids,
            color_code=self.color_code_checkbox.isChecked(),
        )
        if filter_id:
            self._render_schedule_list_view()
        self._sync_stepper_buttons()

    def render_course_legend_table(self, section_id: str = "") -> None:
        """Render the Theory/Practical course summary legend table."""
        resolved_sec = section_id
        if not resolved_sec and self._current_filter_mode() == "SECTION":
            resolved_sec = self._current_filter_id()
        rows = build_legend(
            self._current_timetable, self.dataset, section_id=resolved_sec
        )
        self.legend_widget.render_legend(rows)

    def _render_schedule_list_view(self) -> None:
        mode = self._current_filter_mode()
        resolved_id = self._current_filter_id()
        entries = self._filtered_entries(mode, resolved_id)

        def _sort_key(e: ScheduleEntry) -> tuple[int, int, str]:
            slot = self.dataset.get_slot(e.slot_id)
            if slot is None:
                return (99, 9999, e.course_code)
            return (DAY_ORDER.get(slot.day, 99), slot.start_minutes, e.course_code)

        ordered = sorted(entries, key=_sort_key)
        self.schedule_list_table.setRowCount(len(ordered))
        for r_idx, entry in enumerate(ordered):
            slot = self.dataset.get_slot(entry.slot_id)
            course = self.dataset.get_course(entry.course_code)
            inst = self.dataset.get_instructor(entry.instructor_id)
            room = self.dataset.get_room(entry.room_id)
            sec_id = entry.section_code(self.dataset)
            sec = self.dataset.get_section(sec_id) if sec_id else None
            vals = (
                slot.day if slot else entry.slot_id,
                slot.format_label() if slot else "",
                entry.course_code,
                course.title if course else "",
                course.kind_label() if course else "",
                inst.display_name() if inst else entry.instructor_id,
                room.room_number if room else entry.room_id,
                sec.display_name() if sec else sec_id,
            )
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setToolTip(val)
                item.setFlags(
                    Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                )
                if c_idx == 0:
                    item.setData(Qt.ItemDataRole.UserRole, entry.entry_id)
                self.schedule_list_table.setItem(r_idx, c_idx, item)
            self.schedule_list_table.setRowHeight(r_idx, 32)
        self.schedule_list_table.resizeColumnsToContents()
        for c_idx in range(self.schedule_list_table.columnCount() - 1):
            if self.schedule_list_table.columnWidth(c_idx) > 280:
                self.schedule_list_table.setColumnWidth(c_idx, 280)
        self._apply_list_view_filter(self.list_search_edit.text())

    def _apply_list_view_filter(self, query: str) -> None:
        needle = query.strip().lower()
        for r_idx in range(self.schedule_list_table.rowCount()):
            if not needle:
                matched = True
            else:
                matched = any(
                    needle in self.schedule_list_table.item(r_idx, c_idx).text().lower()
                    for c_idx in range(self.schedule_list_table.columnCount())
                    if self.schedule_list_table.item(r_idx, c_idx) is not None
                )
            self.schedule_list_table.setRowHidden(r_idx, not matched)

    def _on_list_row_activated(self, row: int, _col: int) -> None:
        item = self.schedule_list_table.item(row, 0)
        if item is None:
            return
        entry_id = item.data(Qt.ItemDataRole.UserRole)
        if entry_id:
            self.handle_cell_edit_requested(str(entry_id))

    def _refresh_validation_report(self) -> None:
        count = len(self._current_conflicts)
        self.validation_fix_ai_btn.setVisible(count > 0)
        if count == 0:
            self.tabs.setTabText(self._validation_tab_index, "Validation")
            self.validation_banner.setStyleSheet(
                "QFrame#BannerCard { background-color: #ECFDF5; "
                "border: 1px solid #6EE7B7; border-radius: 8px; }"
            )
            self.validation_banner_label.setText(
                "✓  Schedule is conflict-free — all 7 UIT hard constraints "
                "(instructor, room, section overlaps, partial lab overlap, availability, "
                "room capacity, and room type) are satisfied."
            )
            self.validation_banner_label.setStyleSheet(
                "color: #065F46; font-weight: 600; background: transparent;"
            )
        else:
            self.tabs.setTabText(self._validation_tab_index, f"Validation ({count})")
            self.validation_banner.setStyleSheet(
                "QFrame#BannerCard { background-color: #FEF2F2; "
                "border: 1px solid #FCA5A5; border-radius: 8px; }"
            )
            self.validation_banner_label.setText(
                f"⚠  {count} scheduling conflict(s) detected — double-click any row below "
                "to edit, or click 'Auto-Fix via AI' for a validated resolution proposal."
            )
            self.validation_banner_label.setStyleSheet(
                "color: #991B1B; font-weight: 600; background: transparent;"
            )

        self.validation_table.setRowCount(count)
        for r_idx, conflict in enumerate(self._current_conflicts):
            vals = (
                conflict.conflict_type.value,
                conflict.message,
                ", ".join(conflict.involved_entry_ids),
            )
            for c_idx, text in enumerate(vals):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                item.setFlags(
                    Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                )
                if c_idx == 0:
                    item.setForeground(QColor("#991B1B"))
                if c_idx == 2 and conflict.involved_entry_ids:
                    item.setData(
                        Qt.ItemDataRole.UserRole, conflict.involved_entry_ids[0]
                    )
                self.validation_table.setItem(r_idx, c_idx, item)
            self.validation_table.resizeRowToContents(r_idx)
            if self.validation_table.rowHeight(r_idx) < 32:
                self.validation_table.setRowHeight(r_idx, 32)

    def _refresh_audit_log(self) -> None:
        logs = list(reversed(self._current_timetable.audit_log))
        self.audit_count_label.setText(f"{len(logs)} event(s)")
        self.audit_table.setRowCount(len(logs))
        for r_idx, record in enumerate(logs):
            source = str(record.get("source", ""))
            vals = (
                str(record.get("timestamp", "")),
                source,
                str(record.get("action", "")),
                str(record.get("summary", "")),
            )
            for c_idx, text in enumerate(vals):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                item.setFlags(
                    Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                )
                if c_idx == 1 and source in _AUDIT_SOURCE_COLORS:
                    item.setForeground(QColor(_AUDIT_SOURCE_COLORS[source]))
                self.audit_table.setItem(r_idx, c_idx, item)
            self.audit_table.resizeRowToContents(r_idx)
            if self.audit_table.rowHeight(r_idx) < 32:
                self.audit_table.setRowHeight(r_idx, 32)

    def _refresh_status_bar(self, message: str | None = None) -> None:
        status = self._current_timetable.status
        badge_css = _STATUS_BADGE_STYLES[status]
        self.status_badge.setText(status.value)
        self.status_badge.setStyleSheet(badge_css)
        self.header_status_badge.setText(status.value)
        self.header_status_badge.setStyleSheet(badge_css)

        n_conflicts = len(self._current_conflicts)
        self.conflict_count_label.setText(f"Conflicts: {n_conflicts}")
        if n_conflicts == 0:
            self.header_conflict_btn.setText("✓ 0 Conflicts")
            self.header_conflict_btn.setStyleSheet(
                "QPushButton { background-color: #F0FDF4; color: #166534; "
                "border: 1px solid #BBF7D0; border-radius: 10px; padding: 2px 9px; "
                "font-size: 8pt; font-weight: 600; }"
                "QPushButton:hover { background-color: #DCFCE7; }"
            )
        else:
            self.header_conflict_btn.setText(f"⚠ {n_conflicts} Conflicts")
            self.header_conflict_btn.setStyleSheet(
                "QPushButton { background-color: #FEF2F2; color: #991B1B; "
                "border: 1px solid #FCA5A5; border-radius: 10px; padding: 2px 9px; "
                "font-size: 8pt; font-weight: 700; }"
                "QPushButton:hover { background-color: #FEE2E2; }"
            )

        if message is not None:
            self.status_message_label.setText(message)

    def _on_timetable_selected(self, _idx: int) -> None:
        tt_id = str(self.timetable_combo.currentData() or "")
        if tt_id and tt_id != self._current_timetable.timetable_id:
            self.select_timetable(tt_id)

    def _on_filter_mode_changed(self, _idx: int) -> None:
        self._populate_filter_entities()
        self._refresh_timetable_tab()

    def _on_program_filter_changed(self, _idx: int) -> None:
        self.program_filter_combo.setToolTip(self.program_filter_combo.currentText())
        self._populate_filter_entities()
        self._refresh_timetable_tab()

    def _on_filter_entity_changed(self, _idx: int) -> None:
        self.filter_entity_combo.setToolTip(self.filter_entity_combo.currentText())
        self._refresh_timetable_tab()

    def _on_dataset_changed(self) -> None:
        for tab in self.crud_tabs:
            tab.set_dataset(self.dataset)
        self._populate_programs()
        self._populate_filter_entities()
        self._refresh_all_views()
        self.ai_panel.refresh_context()
        self._refresh_status_bar("Dataset updated and saved.")

    def _on_ai_timetable_modified(self) -> None:
        self._current_conflicts = self.validator.validate_timetable(
            self._current_timetable, self.dataset
        )
        self._refresh_all_views()
        self._refresh_status_bar("Applied AI proposal to timetable.")

    def _on_validation_row_activated(self, row: int, _col: int) -> None:
        item = self.validation_table.item(row, 2)
        if item is None:
            return
        entry_id = item.data(Qt.ItemDataRole.UserRole)
        if entry_id:
            self.handle_cell_edit_requested(str(entry_id))

    def _on_auto_fix_conflicts_clicked(self) -> None:
        self.ai_panel.setVisible(True)
        self.ai_panel.request_conflict_fixes()

    def _on_toggle_ai_panel(self) -> None:
        self.ai_panel.setVisible(not self.ai_panel.isVisible())

    def _on_ai_button_toggled(self, checked: bool) -> None:
        self.ai_panel.setVisible(checked)

    def _on_ai_visibility_changed(self, visible: bool) -> None:
        self.ai_toggle_btn.blockSignals(True)
        self.ai_toggle_btn.setChecked(visible)
        self.ai_toggle_btn.blockSignals(False)

    def _on_edit_selected_clicked(self) -> None:
        if self.timetable_stack.currentIndex() == 2:
            row = self.schedule_list_table.currentRow()
            if row >= 0:
                self._on_list_row_activated(row, 0)
                return
        if not self.grid_widget.edit_selected_cell():
            QMessageBox.information(
                self,
                "Edit Schedule Entry",
                "Select a scheduled class cell first, or double-click any class to edit.",
            )

    def _on_empty_cell_activated(self, day: str, col_idx: int) -> None:
        grid = self.grid_widget._grid
        initial_slot_id = ""
        if grid is not None and 0 <= col_idx < len(grid.columns):
            col = grid.columns[col_idx]
            for s in self.dataset.slots_for_day(day):
                if s.start_minutes == col.start_minutes and s.end_minutes == col.end_minutes:
                    initial_slot_id = s.slot_id
                    break
        self.handle_add_entry_requested(initial_day=day, initial_slot_id=initial_slot_id)

    def handle_add_entry_requested(
        self, initial_day: str = "", initial_slot_id: str = ""
    ) -> None:
        """Open AddEntryDialog to manually schedule a new entry with live validation."""
        preferred_sec = (
            self._current_filter_id()
            if self._current_filter_mode() == "SECTION"
            else ""
        )
        dlg = AddEntryDialog(
            self._current_timetable,
            self.dataset,
            edit_service=self.edit_service,
            initial_day=initial_day,
            initial_slot_id=initial_slot_id,
            preferred_section_id=preferred_sec,
            parent=self,
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._current_conflicts = self.validator.validate_timetable(
                self._current_timetable, self.dataset
            )
            self._refresh_all_views()
            self.ai_panel.refresh_context()
            if dlg.created_entry is not None:
                self._refresh_status_bar(
                    f"Added {dlg.created_entry.course_code} ({dlg.created_entry.entry_id})."
                )

    def handle_delete_timetable_clicked(self) -> None:
        """Delete the active timetable (with backup if APPROVED) when >1 schedules exist."""
        if len(self.timetables) <= 1:
            return
        tt_id = self._current_timetable.timetable_id
        reply = QMessageBox.question(
            self,
            "Delete Schedule",
            f"Delete timetable '{tt_id}' [{self._current_timetable.status.value}]?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.db.delete_timetable(tt_id)
        self.timetables = [t for t in self.timetables if t.timetable_id != tt_id]
        self._current_timetable = self._pick_initial_timetable()
        self._current_conflicts = []
        self._refresh_all_views()
        self.ai_panel.refresh_context()
        self._refresh_status_bar(f"Deleted timetable '{tt_id}'.")

    def handle_generate_clicked(self) -> None:
        """Generate a new deterministic timetable via Scheduler and select it."""
        existing_ids = {tt.timetable_id for tt in self.timetables}
        idx = 1
        while f"TT-FALL2026-GEN-{idx:02d}" in existing_ids:
            idx += 1
        new_id = f"TT-FALL2026-GEN-{idx:02d}"

        result = Scheduler(validator=self.validator).generate_with_report(
            self.dataset, term_name="Fall 2026", timetable_id=new_id
        )
        self.timetables.append(result.timetable)
        self._current_timetable = result.timetable
        self._current_conflicts = list(result.conflicts)
        self._refresh_all_views()
        self.ai_panel.refresh_context()

        if result.unscheduled:
            detail = "\n".join(f"• {item}" for item in result.unscheduled[:15])
            QMessageBox.warning(
                self,
                "Partial Schedule Generated",
                f"Generated {len(result.timetable.entries)} entries with "
                f"{len(result.unscheduled)} unscheduled session(s):\n\n{detail}",
            )
            self._refresh_status_bar(
                f"Generated {new_id} ({len(result.unscheduled)} unscheduled)"
            )
        else:
            self._refresh_status_bar(
                f"Generated {new_id} with {len(result.timetable.entries)} entries and 0 conflicts."
            )

    def handle_validate_clicked(self) -> list[ValidationConflict]:
        """Validate the current timetable, update status, and highlight conflicting cells."""
        conflicts = self.validator.validate_timetable(
            self._current_timetable, self.dataset
        )
        self._current_conflicts = conflicts
        self._current_timetable.status = (
            TimetableStatus.INVALID if conflicts else TimetableStatus.VALID
        )
        self._refresh_all_views()
        if conflicts:
            self._refresh_status_bar(
                f"Validation failed: {len(conflicts)} conflict(s) detected."
            )
        else:
            self._refresh_status_bar("Validation passed: 0 conflicts.")
        return conflicts

    def handle_save_draft_clicked(self) -> None:
        """Persist the current timetable without requiring approval."""
        self.db.save_timetable(
            self._current_timetable, self.dataset, validator=self.validator
        )
        self._refresh_status_bar(
            f"Saved '{self._current_timetable.timetable_id}' "
            f"[{self._current_timetable.status.value}]."
        )

    def handle_save_approved_clicked(self) -> bool:
        """Attempt to mark the current timetable APPROVED and persist via ApprovalGate."""
        self._current_timetable.status = TimetableStatus.APPROVED
        try:
            self.db.save_timetable(
                self._current_timetable, self.dataset, validator=self.validator
            )
        except ApprovalGateError as exc:
            self._current_timetable.status = TimetableStatus.INVALID
            self._current_conflicts = list(exc.conflicts)
            self._refresh_all_views()
            QMessageBox.critical(self, "Approval Blocked", str(exc))
            self._refresh_status_bar("Approval blocked due to validation conflicts.")
            return False

        self._current_conflicts = []
        self._refresh_all_views()
        self._refresh_status_bar(
            f"Approved and saved '{self._current_timetable.timetable_id}'."
        )
        return True

    def handle_cell_edit_requested(self, entry_id: str) -> None:
        """Open EditDialog for entry_id and refresh views if changes are applied."""
        entry = self._current_timetable.get_entry(entry_id)
        if entry is None:
            return
        dlg = EditDialog(
            entry,
            self._current_timetable,
            self.dataset,
            edit_service=self.edit_service,
            parent=self,
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._current_conflicts = self.validator.validate_timetable(
                self._current_timetable, self.dataset
            )
            self._refresh_all_views()
            self.ai_panel.refresh_context()
            action_word = "Removed" if dlg.removed_entry else "Updated"
            self._refresh_status_bar(f"{action_word} entry {entry_id}.")

    def handle_ai_prompt_submitted(self, prompt: str) -> None:
        """Forward a prompt string to the dockable AI assistant panel."""
        self.ai_panel.setVisible(True)
        self.ai_panel.submit_prompt(prompt)

    def handle_export_clicked(
        self,
        exporter: TimetableExporter,
        out_path: Path | str,
        section_id: str = "",
    ) -> bool:
        """Validate, confirm if unapproved, and export the active timetable."""
        conflicts = self.validator.validate_timetable(
            self._current_timetable, self.dataset
        )
        if conflicts:
            self._current_conflicts = conflicts
            self._refresh_all_views()
            summary = "\n".join(f"• {c.format_report()}" for c in conflicts[:12])
            QMessageBox.warning(
                self,
                "Export Blocked",
                f"Cannot export timetable with {len(conflicts)} conflict(s):\n\n{summary}",
            )
            self._refresh_status_bar("Export blocked due to conflicts.")
            return False

        if self._current_timetable.status != TimetableStatus.APPROVED:
            reply = QMessageBox.question(
                self,
                "Export Unapproved Timetable",
                f"Timetable '{self._current_timetable.timetable_id}' has status "
                f"'{self._current_timetable.status.value}' (not APPROVED).\n\n"
                "Do you want to export it anyway?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return False

        exported_path = exporter.export(
            self._current_timetable, self.dataset, out_path, section_id=section_id
        )
        self._refresh_status_bar(f"Exported timetable to {exported_path}")
        return True

    def _on_export_csv_triggered(self, *, active_section_only: bool = False) -> None:
        sec_id = (
            self._current_filter_id()
            if active_section_only and self._current_filter_mode() == "SECTION"
            else ""
        )
        suffix = f"_{sec_id}" if sec_id else ""
        default_name = f"{self._current_timetable.timetable_id}{suffix}.csv"
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Timetable as CSV", default_name, "CSV Files (*.csv)"
        )
        if path:
            self.handle_export_clicked(CSVExporter(), path, section_id=sec_id)

    def _on_export_pdf_triggered(self, *, active_section_only: bool = False) -> None:
        sec_id = (
            self._current_filter_id()
            if active_section_only and self._current_filter_mode() == "SECTION"
            else ""
        )
        suffix = f"_{sec_id}" if sec_id else ""
        default_name = f"{self._current_timetable.timetable_id}{suffix}.pdf"
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Official UIT PDF", default_name, "PDF Files (*.pdf)"
        )
        if path:
            self.handle_export_clicked(UITPDFExporter(), path, section_id=sec_id)

    def handle_reset_seed_clicked(self) -> None:
        """Confirm, backup, reset database to UIT seed data, and reload UI."""
        reply = QMessageBox.question(
            self,
            "Reset UIT Seed Data",
            "Create a backup and restore all datasets and timetables to UIT University seed data?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self.dataset = self.db.reset_to_seed()
        self.timetables = self.db.load_timetables()
        if not self.timetables:
            self.timetables.append(
                Timetable(
                    timetable_id="TT-DRAFT-01",
                    term_name="Fall 2026",
                    status=TimetableStatus.DRAFT,
                )
            )
        self._current_timetable = self._pick_initial_timetable()
        self._current_conflicts = []
        for tab in self.crud_tabs:
            tab.set_dataset(self.dataset)
        self._populate_programs()
        self._populate_filter_entities(preferred_id="SEC-BSSE-6A")
        self._refresh_all_views()
        self.ai_panel.refresh_context()
        self._refresh_status_bar("Database restored to UIT University seed data.")
