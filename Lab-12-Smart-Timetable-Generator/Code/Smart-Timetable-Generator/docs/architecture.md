# Architecture Contract — UIT Smart University Timetable Generator

This document is the authoritative interface contract shared across all modules (`models`, `storage`, `engine`, `ai`, `export`, `ui`). Every implementation must follow these exact names, signatures, and return types.

## Layered Architecture

```mermaid
flowchart TD
    UI["src/ui + src/main.py<br/>(PySide6 Desktop GUI)"]
    AI["src/ai<br/>(Assistant Service & Providers)"]
    EXPORT["src/export<br/>(CSV & UIT PDF Exporters)"]
    ENGINE["src/engine<br/>(Validator, Scoring, Scheduler, Edit Service, Grid Builder)"]
    STORAGE["src/storage<br/>(FileDatabase + Approval Gate)"]
    MODELS["src/models<br/>(Pure Python OOP Domain Models)"]

    UI --> ENGINE
    UI --> AI
    UI --> EXPORT
    UI --> STORAGE
    UI --> MODELS
    AI --> ENGINE
    AI --> MODELS
    EXPORT --> ENGINE
    EXPORT --> MODELS
    STORAGE --> ENGINE
    STORAGE --> MODELS
    ENGINE --> MODELS
```

**Strict Decoupling Rule:** No `PySide6` imports are allowed outside `src/ui/` and `src/main.py`. All backend modules and tests must run headless with pure Python. Use absolute imports (`from src.models.timeslot import TimeSlot`).

---

## Packages and extra files (in addition to handoff §3)
- `run_app.py` at the root: `from src.main import main; raise SystemExit(main())`. PyInstaller uses this as its entry script.
- `src/paths.py`: `project_root()`, `resource_path(rel)` (uses `sys._MEIPASS` when frozen), `default_data_dir()` (when frozen, `Path(sys.executable).parent/"data"`; otherwise `project_root()/"data"`), `seed_file_path()` (= `resource_path("data/uitu_seed_data.json")`).
- `src/engine/scoring.py`: soft-constraint scoring shared by the scheduler and the AI optimizer.
- `src/engine/edit_service.py`: Qt-free manual edit logic.
- `src/engine/grid_builder.py`: Qt-free grid and legend view model shared by the GUI and the PDF exporter.
- `scripts/build_uitu_seed.py`: reproducible builder for the authentic 58-faculty, 5-program Semesters I–VIII `data/uitu_seed_data.json` bundle.
- `scripts/gui_smoke_check.py`: offscreen end-to-end GUI workflow verification at `1280 × 746`.
- `src/ui/theme.py`: 3-layer Light Theme (`Fusion` + `Qt.ColorScheme.Light` + explicit light `QPalette` + comprehensive light QSS) and white-card UIT University logo/icon loader.

### models
- `enums.py`
  - `TimetableStatus(str, Enum)`: `DRAFT`, `VALID`, `INVALID`, `APPROVED`.
  - `ConflictType(str, Enum)`: `INSTRUCTOR_OVERLAP`, `ROOM_OVERLAP`, `SECTION_OVERLAP`, `INSTRUCTOR_UNAVAILABLE`, `ROOM_CAPACITY`, `ROOM_TYPE_MISMATCH`, `SLOT_TYPE_MISMATCH`, `INVALID_REFERENCE`.
- `timeslot.py`
  - `DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")` (the seed uses Monday–Saturday) and `DAY_ORDER` dict (`{day: idx for idx, day in enumerate(DAYS)}`).
  - `minutes_to_label(m)` returns 12-hour text without AM/PM, exactly as on the UIT sheet: 870 → `"02:30"`, 750 → `"12:30"`, 510 → `"08:30"`.
  - `@dataclass(frozen=True) TimeSlot(slot_id, day, start_minutes, end_minutes, is_lab_block=False)`. `__post_init__` raises `ValueError` unless the day is in DAYS and `0 <= start < end <= 1440`. Members: `duration_minutes`; `overlaps(other)` = same day and `s1 < e2 and s2 < e1`; `format_label()` → `"08:30 - 09:25"`; `to_dict` / `from_dict`.
- `entities.py`
  - `class IntegrityError(ValueError)`.
  - `Department(dept_code, name)`.
  - `AvailabilityWindow(day, start_minutes, end_minutes)` with `covers(slot)` (same day, `start <= slot.start` and `slot.end <= end`).
  - `Instructor(instructor_id, full_name, short_code, dept_code, qualified_courses: list[str], availability: list[AvailabilityWindow])` with `is_available(slot)`, `is_qualified_for(code)`, `display_name()` → `"Usman Waheed (UW.)"`.
  - `StudentSection(section_id, program, semester, section_name, batch_code, student_count)` with `display_name()` → `"Semester VI - Bachelor Of Science Software Engineering (4YR) - A"`.
  - `Course(course_code, title, dept_code, theory_credits, lab_credits, weekly_sessions, session_duration_slots, requires_lab, assigned_instructor_id, section_id, offering_code)`. Validate the class-diagram invariants in `__post_init__`. Members: `credit_label()` → `"3 + 0"`; `is_practical` (property) = `requires_lab`; `kind_label()` → `"Lecture"` or `"Practical"`.
  - All of these have `to_dict` / `from_dict`, and `from_dict` ignores unknown keys.
- `classroom.py`
  - `Classroom(ABC)(room_id, room_number, capacity>0)` with abstract `room_type`, abstract `can_host(course, section)`, `meets_capacity(n)`, `to_dict()`, and `@staticmethod from_dict(d)` that dispatches on `room_type`.
  - `LectureRoom(..., has_projector=True)`: `room_type="Lecture"`. Can host only when the course does not require a lab and capacity fits.
  - `LabRoom(..., workstation_count=0, lab_category="CS", allow_theory=False)`: `room_type="Lab"`. Can host when `(course.requires_lab or allow_theory)` and capacity fits.
- `timetable.py`
  - `ScheduleEntry(entry_id, course_code, instructor_id, room_id, slot_id, offering_tag="", is_locked=False)` with `clone_with(**changes)` (uses `dataclasses.replace`) and `section_code(dataset)` (derived from the course).
  - `ValidationConflict(conflict_type, message, involved_entry_ids: list[str], severity="ERROR")` with `format_report()` → `"[ROOM_OVERLAP] message"`.
  - `Timetable(timetable_id, term_name, status=DRAFT, last_modified, entries, audit_log)` with:
    - `add_entry`, `update_entry(entry_id, updated)`, `remove_entry`, `get_entry`;
    - `filter_by_section(section_id, ds)`, `filter_by_instructor(id)`, `filter_by_room(id)`;
    - `add_audit(source, action, summary)`, where source is one of `MANUAL`, `AI_ASSISTANT`, `SCHEDULER`, `SYSTEM`, and the timestamp is an ISO string;
    - `clone()` (a deep copy), `to_dict` / `from_dict` (follow the `timetables.json` schema in `data_design.md` §3.7).
    - **Every mutation sets `status = DRAFT` and refreshes `last_modified`**, so an approved timetable can never be silently overwritten.
  - `SchoolDataset`: ordered dicts `departments`, `instructors`, `classrooms`, `sections`, `timeslots`, `courses`, plus `schema_version="1.0"` and `updated_at`. Methods:
    - `get_course`, `get_instructor`, `get_room`, `get_slot`, `get_section`, `get_department` (each returns `None` if missing);
    - `days()` (ordered days that have slots), `slots_for_day(day)` (sorted);
    - `faculty_count(dept)`, `course_count(dept)`;
    - `upsert_<entity>(obj)` for each entity;
    - `remove_<entity>(id, timetables=())`, which raises `IntegrityError` with a clear message when the item is referenced by courses, instructors or any timetable entry;
    - `validate_integrity() -> list[str]` (foreign-key checks), `to_dict` / `from_dict`.

### storage/file_database.py
- `FileDatabase(base_dir=None, seed_path=None)` uses `db/` and `backups/` under `base_dir` (default `default_data_dir()`). It writes one JSON file per collection (`metadata.json`, `departments.json`, `instructors.json`, `classrooms.json`, `sections.json`, `timeslots.json`, `courses.json`, `timetables.json`). Methods:
  - `dataset_exists()`;
  - `load_dataset()` seeds automatically on first run;
  - `seed_from_file(path=None)` writes every collection **and** the seed `timetables`;
  - `save_dataset(ds)`, `load_timetables()`;
  - `save_timetable(tt, ds, validator=None)` (upsert);
  - `delete_timetable(id)`, `create_backup() -> Path` (`backups/backup_YYYYMMDD_HHMMSS[_n]`);
  - `reset_to_seed()` (backs up first);
  - `@staticmethod atomic_write_json(target, payload)`: write `<target>.tmp`, `flush` + `os.fsync`, then `os.replace`, all UTF-8 with indent 2.
- **Approval gate:** when `tt.status == APPROVED` and `ConflictValidator().validate_timetable(tt, ds)` returns anything, raise `ApprovalGateError(conflicts)` (defined in this module, carrying `.conflicts`) and write nothing. Before overwriting a stored timetable whose status is APPROVED, call `create_backup()`.

### engine
- `validator.py`, `ConflictValidator`:
  - `validate_timetable(tt, ds) -> list[ValidationConflict]`: per-entry checks plus pairwise overlap checks, each pair reported once and in a deterministic order.
  - `validate_changes(tt, changed_entries, ds)`: clone `tt`, replace or add the changed entries by `entry_id`, validate the clone, and return only the conflicts that involve a changed entry id.
  - `validate_proposed_change(tt, entry, ds)` = `validate_changes(tt, [entry], ds)`.
  - Helpers: `check_interval_overlaps(entries, ds)`, `check_room_suitability(entry, ds)`, `check_instructor_availability(entry, ds)`, `check_entry_references(entry, ds)`.
  - Rules:
    - Unknown course/instructor/room/slot → `INVALID_REFERENCE`.
    - Slot type must match the session length: `session_duration_slots > 1` needs an `is_lab_block` slot, and `== 1` needs a non-lab-block slot. Otherwise `SLOT_TYPE_MISMATCH`.
    - Overlap uses `TimeSlot.overlaps` (minute intervals, so the 02:30–05:25 lab collides with 03:30–04:25). Same instructor → `INSTRUCTOR_OVERLAP`; same room → `ROOM_OVERLAP`; same section → `SECTION_OVERLAP`. One pair can produce several conflicts.
    - Not available → `INSTRUCTOR_UNAVAILABLE`.
    - `capacity < student_count` → `ROOM_CAPACITY`.
    - A lab course in a non-LabRoom, or a theory course in a lab without `allow_theory` → `ROOM_TYPE_MISMATCH`.
  - Messages must name the people, courses, days and times, e.g. `"Section overlap: Semester VI - … - A has CSE-301 (Monday 03:30 - 04:25) and CSE-301 (P) (Monday 02:30 - 05:25)."`
  - Must run in < 100 ms for ~60 entries.
- `scoring.py`:
  - `section_gap_minutes(tt, ds, section_id)`: total idle minutes between the first and last class on each day.
  - `soft_score(tt, ds) -> int` = +10 per same-course consecutive pair on the same day (SC-01), +5 per such pair that also shares the room (SC-02), −8 per idle 55-minute gap in any section's day (SC-03).
- `scheduler.py`:
  - `ScheduleResult(timetable, unscheduled: list[str], conflicts, score, steps)` with property `success`.
  - `Scheduler(validator=None, max_backtrack_steps=50000)`:
    - `generate(ds, term_name="Fall 2026", timetable_id=None) -> Timetable` (class-diagram signature; it calls `generate_with_report`);
    - `generate_with_report(...) -> ScheduleResult`.
  - Algorithm: expand each course into `weekly_sessions` variables. Order them by tightness: labs and multi-slot first, then smallest domain, then largest section. The domain is every (slot, room) pair where the slot type matches, the instructor is available and the room can host (sorting `LectureRoom` ahead of dual-use `LabRoom` for theory courses). Use backtracking with busy-interval maps per instructor/room/section and a `day_load` counter. Value ordering enforces: (1) avoid Friday Jummah prayer break (`12:30–02:25`), (2) adjacent to an already-placed sibling session on the same day, (3) same room as sibling, (4) `LectureRoom` preferred for theory courses, (5) compact section days (up to 6 periods/day), and (6) coarse campus day-load balance (`day_load[day] // 8`) across Monday–Saturday; ties break deterministically on `(day order, start, room_number, slot_id, room_id)`. Fully deterministic, no randomness.
  - If the budget runs out or the search fails, fall back to a greedy best-effort pass and list each unplaceable session in `unscheduled` with a reason.
  - Entries get ids `ENT-001…`, `offering_tag = course.offering_code`, and an audit record `SCHEDULER`/`GENERATE`. Final status: `VALID` if there are 0 conflicts and nothing is unscheduled, otherwise `INVALID`.
- `edit_service.py`:
  - `EditResult(success, conflicts, message)`.
  - `TimetableEditService(validator=None)`:
    - `apply_manual_edit(tt, entry_id, ds, *, slot_id=None, room_id=None, instructor_id=None, is_locked=None) -> EditResult`: validates changes without mutating `tt` on failure; logs `MANUAL`/`EDIT_ENTRY` on success.
    - `apply_manual_add(tt, new_entry, ds) -> EditResult`: validates new entry before inserting; logs `MANUAL`/`ADD_ENTRY`.
    - `apply_manual_remove(tt, entry_id) -> EditResult`: removes an entry cleanly and logs `MANUAL`/`REMOVE_ENTRY`.
- `grid_builder.py`:
  - `GridColumn(start_minutes, end_minutes, label, is_lab_block)`, `GridCell(day, column_index, entries, texts)`, `TimetableGrid(title, subtitle, columns, days, cells: dict[(day, idx)] -> GridCell)`, `LegendRow(course_no, course_name, credit_hours, kind, faculty, category)`.
  - `build_grid(tt, ds, filter_mode="SECTION"|"INSTRUCTOR"|"ROOM"|"ALL", filter_id="", include_empty_days=True)`:
    - columns are the distinct (start, end) pairs over `ds.timeslots`, sorted by (start, end), which gives `08:30-09:25 … 02:30-03:25, 02:30-05:25, 03:30-04:25, 04:30-05:25`, exactly like the reference;
    - title is `"Time Table: {term_name}"`; the subtitle is the section display name / `"Instructor: …"` / `"Room: …"`.
  - `format_cell_text(entry, ds, include_section=False)` → `"Title (CODE)\nFull Name (SHORT)\nROOM\nOFFERING_TAG"`, with an extra section line when `include_section` is set (used for every filter mode except SECTION).
  - `build_legend(tt, ds, section_id="")`: all of the section's courses (or all courses that have entries), category `Theory`/`Practical`, sorted by code, faculty as `"Name (SHORT)"`.

### ai
- `models.py`, `AIProposal`:
  - fields: `natural_query`, `rationale`, `proposed_changes: list[ScheduleEntry]`, `source` (`"LLM"`/`"RULE_BASED"`), `error: str|None`, `proposal_id` (uuid, generated), `checked_conflicts=[]`, `is_validated=False`, `user_confirmed=False`, `structured_command: str = ""`, `is_advisory: bool = False`;
  - `can_apply()` = `is_validated and not checked_conflicts and user_confirmed and bool(proposed_changes)`;
  - `diff_rows(tt, ds) -> list[(course_code, current_label, proposed_label)]`, where a label is `"Thursday 03:30 - 04:25 | CL-LIB | Usman Waheed (UW.)"`.
- `providers.py`:
  - Constants/helpers: `UIT_PERSONA_SUMMARY`, `UIT_SYSTEM_PROMPT`, `PROVIDER_PRESETS` (`gemini`, `groq`, `openrouter`, `openai`), `format_to_structured_command(prompt, ds)`, `classify_llm_exception(exc, provider_kind)`, `load_saved_ai_config(path)`, `save_ai_config(path, cfg)`.
  - `AIProposalProvider(ABC)`: `name`, `interpret_command(prompt, tt, ds)`, `suggest_optimizations(tt, ds) -> list[AIProposal]`, `suggest_conflict_fixes(tt, ds) -> AIProposal`.
  - `RuleBasedFallbackProvider`: offline UIT Smart NL parser, UIT University Timetable Assistant persona & live schedule Q&A handler (`is_advisory=True`), conversational-to-structured normalizer (Move, Room, Instructor, Optimize Gaps, Resolve Conflicts), and deterministic conflict auto-resolver (`suggest_conflict_fixes`).
  - `LLMAPIProvider(endpoint_url=None, api_key=None, model_name=None, provider_kind=None, timeout_seconds=20, fallback=None)`: supports free tiers (`gemini`, `groq`, `openrouter`) + `openai` via `urllib.request` with `User-Agent` header, `test_connection()`, structured exception classification, and automatic fallback to `RuleBasedFallbackProvider` prefixed with `"(LLM unavailable – offline rule-based fallback used)"`.
- `assistant_service.py`, `AIAssistantService(provider=None, validator=None)` + `from_saved_config(config_path, validator=None)`:
  - `set_provider`, `request_proposal`, `request_optimizations`, `request_conflict_fixes`, `apply_confirmed_proposal`.
  - Always validates proposed changes through `ConflictValidator.validate_changes()` and **re-validates at apply time**, logging `AI_ASSISTANT` / `MOVE_ENTRY` `(User Confirmed)` and setting status to `DRAFT`.

### export
- `base.py`: `TimetableExporter(ABC).export(tt, ds, out_path, section_id="") -> Path`.
- `csv_exporter.py`: `CSVExporter(delimiter=",")`, utf-8-sig. Columns: `Day, Start, End, Course Code, Course Title, Type, Section, Instructor, Short Code, Room, Offering Tag`. Rows sorted by day order, then start time.
- `pdf_exporter.py`: `UITPDFExporter` (reportlab, landscape A4, small logo top-left if present).
  - One page block per section: every section that has entries when `section_id==""`, otherwise just that one.
  - Bold centred header: `Time Table: Fall 2026` and the section display name.
  - The grid comes from `build_grid(..., include_empty_days=False)`: `Period/Time Days` corner cell, two-line period headers, wrapped bold ~6.5 pt cells, black 0.8 pt grid.
  - Below it, the legend table with columns `Course No. | Course Name | C.Hrs | Lec / Practical | Faculty` and spanning `Theory` / `Practical` group rows, like the reference.

### ui (PySide6)
- `main.py` & `theme.py`:
  - `main(argv=None) -> int`: sets Windows `AppUserModelID`, applies 3-layer Light Theme (`apply_light_theme`: `Fusion` + `Qt.ColorScheme.Light` + light `QPalette` + light QSS) overriding Windows 11 Dark Mode, sets white-card UIT University app icon (`uitu_app_icon.ico`/`.png`), screen-aware normal geometry before `showMaximized()`, and supports `--smoke` and `--screenshot PATH`.
- `main_window.py`, `MainWindow`:
  - Anchored header bar (`setMenuWidget`): white-card UIT logo, timetable selector (`TT-FALL2026-ALL — Fall 2026`), `Del` schedule, status pill, clickable conflict counter pill, `Generate`, `Validate`, `Save Draft`, `Approve`, `Export` menu (Active Section or All Sections PDF/CSV), `AI Assistant` toggle, `Reset`.
  - Startup picks `APPROVED` → `TT-FALL2026-ALL` → `TT-FALL2026-REF`.
  - Tabs (9 total): `Timetable`, `Courses`, `Instructors`, `Classrooms`, `Sections`, `Time Slots`, `Departments`, `Validation` (with `Auto-Fix via AI`), `Audit Log`.
  - **Timetable Tab (No-Scroll 3-View Workspace):** Cascading `filter_mode_combo` (`Section`/`Instructor`/`Room`/`All`), `program_filter_combo` (`All Programs` + 5 UIT programs), compact `◀` / `▶` semester stepper buttons, `filter_entity_combo`, `Colors` & `Active days` checkboxes, `+ Add` & `Edit` buttons, live `X course(s) • Y session(s)` pill, segmented switcher (`Weekly Grid` | `Course Legend` | `List View` with instant search) driving a full-height `QStackedWidget`.
  - Preserved public contract methods: `select_timetable`, `set_timetable_view_mode`, `render_timetable_grid`, `render_course_legend_table`, `handle_generate_clicked`, `handle_validate_clicked`, `handle_save_draft_clicked`, `handle_save_approved_clicked`, `handle_delete_timetable_clicked`, `handle_reset_seed_clicked`, `handle_cell_edit_requested(entry_id)`, `handle_add_entry_requested`, `handle_ai_prompt_submitted(prompt)`, `handle_export_clicked(exporter, out_path)`.
- `timetable_grid.py`: `TimetableGridWidget(QTableWidget)` (card-style cells, room badges, signals `cell_edit_requested(str)`, `empty_cell_activated(str, int)`, `entry_selection_changed(bool)`) and `CourseLegendWidget`. Both render from `grid_builder` only.
- `entity_tabs.py`: generic searchable CRUD tab (`EntityCrudTab`) powering `CoursesTab` (compact `BSSE • Sem VI (A)` section display), `InstructorsTab` (with Weekly Availability Windows sub-table), `ClassroomsTab`, `SectionsTab`, `TimeSlotsTab`, and `DepartmentsTab`.
- `edit_dialog.py`: `EditDialog` (Day / Time Slot / Room / Instructor / `is_locked` checkbox + `Remove Entry` button + live `ConflictValidator` feedback) and `AddEntryDialog` (schedule a new class onto a free slot with live validation).
- `ai_panel.py`: `AIPanel(QDockWidget)` + `AISettingsDialog` (`AI Key` button for Google Gemini / Groq / OpenRouter / OpenAI with `Test Connection` and local `ai_config.json` persistence), quick example chips, `Structured Command:` banner, top-aligned `Proposed Diff` table, `VALID`/`BLOCKED`/`UIT ASSISTANT` status pill, `Response / Rationale`, `Approve & Apply` / `Dismiss` buttons.

## Seed Data Contract (`data/uitu_seed_data.json`)
Top-level keys: `metadata` (`schema_version` "1.0", `active_term` "Fall 2026"), `departments`, `instructors`, `classrooms`, `sections`, `timeslots`, `courses`, `timetables`.
- **Departments (4):** `CS` (Computer Science), `EE` (Electrical Engineering), `ET` (Engineering Technology), `MSS` (Management & Social Sciences).
- **Timeslots (60):** `MON`..`SAT` × (`P1`..`P9` 55-minute slots `08:30–05:25` + `LAB-01` 175-minute block `02:30–05:25`).
- **Rooms (26):** 16 Lecture rooms (`RM-R101`–`RM-R105`, `RM-R201`–`RM-R204`, `RM-R301`–`RM-R304`, `RM-R401`–`RM-R403`), 5 dual-use computing labs (`RM-CLI`–`RM-CLIV`, `RM-CLLIB`, `allow_theory=true`), 5 dedicated labs (`RM-CSLAB`, `RM-EELAB1/2`, `RM-ETLAB1/2`).
- **Sections (40):** 5 UIT programs (`BSSE`, `BSCS`, `BEE`, `BCET`, `BBA`) × Semesters I–VIII.
- **Instructors (58):** Authentic `uitu.edu.pk` faculty (`30 CS`, `8 EE`, `3 ET`, `17 MSS`; 0 placeholders; exact 7 BSSE-VI-A reference sheet IDs & short codes preserved).
- **Courses (153):** Full theory + practical curriculum across all 40 sections (`389` weekly sessions).
- **Timetables (3):** `TT-FALL2026-ALL` (`VALID`, 389 sessions, 0 conflicts, all 40 sections, 100% LectureRoom theory placement, 0 Friday Jummah sessions, balanced Mon–Sat load), `TT-FALL2026-REF` (`VALID`, 18 reference sheet sessions, 0 conflicts), `TT-DEMO-CONFLICT` (`DRAFT`, 19 entries triggering all 6 classic conflict types).
