# UIT Smart University Timetable Generator

**Institution:** UIT University — Department of Computer Science  
**Course:** CSE-301 — Software Construction and Development (Fall 2026)  
**Deliverable:** Lab 12 — Open-Ended Lab (Standalone Desktop Application)

A standalone, pure-Python OOP desktop application built with **PySide6**, **ReportLab**, a custom atomic **JSON File-Storage Database**, a deterministic **Backtracking CSP Scheduler & Conflict Validator**, and a strictly validated **AI Timetable Assistant** modeled directly on UIT University's official weekly timetable sheet format.

---

## 1. Key Features (FR-01 – FR-10)

| Requirement | Capability Implemented |
| :--- | :--- |
| **FR-01 — Manage Courses** | Full Add / View / Edit / Delete CRUD tab storing course code, title, department, theory & lab credit split (`3 + 0`, `2 + 0`, `0 + 1`), weekly session count, duration slots, lab requirement, assigned instructor, student section, and official offering tag. |
| **FR-02 — Manage Instructors** | Full CRUD tab across all four UIT departments (`CS`, `EE`, `ET`, `MSS`) with short codes, qualified course lists, and a dedicated **Weekly Availability Windows** sub-table editor. |
| **FR-03 — Manage Classrooms** | Polymorphic `Classroom` hierarchy (`LectureRoom` with projector flag; `LabRoom` with workstation count, lab category, and `allow_theory` dual-use flag for computing labs such as `CL-II` and `CL-LIB`). |
| **FR-04 — Define Scheduling Slots** | Configurable working days (`Monday`–`Sunday`, pre-seeded `Monday`–`Saturday`) with 55-minute lecture periods (`08:30–09:25` through `04:30–05:25`) and 175-minute practical lab blocks (`02:30–05:25`). |
| **FR-05 — Generate Timetable** | Deterministic constraint-satisfaction (`Scheduler`) placing labs and tightest-domain sessions first, prioritizing `LectureRoom`s for theory, respecting the Friday Jummah break (`12:30–02:25`), and balancing Monday–Saturday load (schedules all **389 weekly sessions across 40 sections / 5 UIT programs × Semesters I–VIII** in ~0.9 s with zero conflicts). |
| **FR-06 — View Timetable** | Zero-scroll full-height **3-View Timetable Workspace** (`Weekly Grid` \| `Course Legend` \| `List View` with instant search), cascading **Program** filter + **`◀` / `▶` Semester Stepper** (Semesters I → VIII), live course/session stats pill, official UIT `Period/Time × Days` grid with stacked course metadata (`Title (Code)`, `Faculty (Short)`, `Room`, `Offering Tag`), Section / Instructor / Room / All filtering, optional course color-coding, and optional active-day filtering. |
| **FR-07 — Edit Timetable** | Double-click any scheduled class cell (or click **Edit Class**) to change Day, Time Slot, Classroom, Instructor, lock status (`is_locked`), or remove the entry; double-click any empty slot (or click **+ Add Class**) to schedule a new class manually. Real-time `ConflictValidator` feedback rejects invalid edits without mutating the schedule. |
| **FR-08 — Validate Timetable** | Deterministic conflict checks highlighting colliding cells in red, populating the **Validation** tab, updating status (`VALID` / `INVALID`), offering one-click **Auto-Fix via AI**, and blocking invalid approvals via `ApprovalGateError`. |
| **FR-09 — Save and Export** | Atomic JSON persistence (`Save Draft`, `Approve`, `Del` schedule, `Reset` seed with automatic backups) plus section-specific or full-timetable **UTF-8 CSV** (`CSVExporter`) and landscape **UIT-Formatted PDF** (`UITPDFExporter`) exports (export blocked when conflicts exist). |
| **FR-10 — AI-Assisted Enhancement** | Dockable **AI Timetable Assistant** with the **UIT University Timetable Maker AI Persona**, natural-language-to-structured command formatting, free cloud LLM key integration (Google Gemini / Groq / OpenRouter) + offline fallback, conflict resolution, and gap optimization — every change strictly gated by `ConflictValidator` + diff preview + user confirmation. |

---

## 2. Scheduling Constraints Enforced

### Hard Constraints (`ConflictValidator` — Mandatory)
1. **HC-01 Instructor No-Overlap:** No instructor may teach two overlapping sessions on the same day.
2. **HC-02 Room No-Overlap:** No classroom or lab may host two overlapping sessions on the same day.
3. **HC-03 Section No-Overlap:** No student section may attend two overlapping sessions on the same day.
4. **HC-04 Instructor Availability:** Every scheduled session must fall completely inside an instructor's configured `AvailabilityWindow`.
5. **HC-05 Room Capacity:** Assigned room seating capacity must satisfy `room.capacity >= section.student_count`.
6. **HC-06 Room Type Compatibility:** Practical/lab courses (`requires_lab=True`) must use a `LabRoom`; theory lectures require a `LectureRoom` or a dual-use `LabRoom` (`allow_theory=True`).
7. **HC-07 Continuous Minute-Interval Partial Overlap Detection:** All overlap checks evaluate continuous minute intervals on the same day:

   `overlap(A, B) <=> (start_A < end_B) and (start_B < end_A)`

   This deterministically catches partial intersections between 175-minute practical blocks (`02:30–05:25`) and overlapping 55-minute afternoon lecture slots (`02:30–03:25`, `03:30–04:25`, `04:30–05:25`), in addition to slot-duration mismatches (`SLOT_TYPE_MISMATCH`) and referential integrity checks (`INVALID_REFERENCE`).

### Soft Constraints (`scoring.py` — Optimization Preferences)
- **SC-01 Consecutive Theory Blocks (`+10`):** Prefer scheduling sessions of the same course in adjacent periods on the same day.
- **SC-02 Room Consistency (`+5`):** Prefer keeping consecutive sessions of the same course in the same room.
- **SC-03 Gap Minimization (`-8` per idle period):** Minimize idle waiting gaps between classes for each student section.
- **SC-04 Lecture-Room Preference for Theory:** Prioritize dedicated lecture rooms (`R-101`–`R-403`) for theory lectures ahead of dual-use computing labs (`CL-I`–`CL-LIB`).
- **SC-05 Friday Jummah Break & Weekly Day Balance:** Reserve Friday `12:30–02:25` for Jummah prayer and balance campus sections evenly across Monday–Saturday (capped at 6 periods/day per section).

---

## 3. Architecture & Repository Structure

The backend layers (`models`, `storage`, `engine`, `ai`, `export`) are **strictly decoupled from PySide6** so all scheduling, validation, persistence, AI gating, and export logic runs headlessly and is verified independently with Python's `unittest` framework.

```text
Smart-Timetable-Generator/
├── README.md                    # Project documentation & AI Validation Note
├── requirements.txt             # PySide6, reportlab, pyinstaller
├── run_app.py                   # Entry point used by PyInstaller
├── build_exe.spec               # Standalone Windows desktop executable build spec
├── docs/                        # Pre-implementation Lab 12 design deliverables
│   ├── requirements.md          # Actors, FR-01..FR-10, HC-01..HC-07, SC-01..SC-05
│   ├── data_design.md           # JSON schemas, ER diagram, atomic write protocol
│   ├── architecture.md          # Authoritative module & method interface contract
│   ├── usecase.png              # Use Case diagram
│   ├── class_diagram.png        # OOP Class diagram
│   ├── flowchart.png            # End-to-end application flowchart
│   └── uit_reference_timetable.jpg
├── data/
│   ├── uitu_seed_data.json      # UIT Fall 2026 seed dataset + REF & DEMO-CONFLICT timetables
│   ├── db/                      # Runtime JSON collections (created automatically, gitignored)
│   └── backups/                 # Automatic timestamped backups (gitignored)
├── scripts/
│   └── gui_smoke_check.py       # Offscreen end-to-end PySide6 workflow verification
├── src/
│   ├── main.py                  # Desktop entry point (--smoke, --screenshot)
│   ├── paths.py                 # Frozen/dev resource & writable data path resolver
│   ├── models/                  # Pure-Python domain models (enums, entities, classroom, timeslot, timetable)
│   ├── storage/                 # FileDatabase with atomic writes, backups, approval gate
│   ├── engine/                  # ConflictValidator, scoring, Scheduler, edit_service, grid_builder
│   ├── ai/                      # AIProposal, RuleBasedFallbackProvider, LLMAPIProvider, AIAssistantService
│   ├── export/                  # TimetableExporter base, CSVExporter, UITPDFExporter
│   └── ui/                      # PySide6 MainWindow, TimetableGridWidget, CourseLegendWidget, CRUD tabs, EditDialog, AIPanel
└── tests/                       # Pure-Python unittest suite (44 tests, zero PySide6 imports)
    ├── test_validator.py
    ├── test_scheduler.py
    ├── test_timetable_edit.py
    ├── test_file_database.py
    └── test_exporters.py
```

---

## 4. Setup & Running the Application

### Prerequisites
- **Python 3.11+** (tested on CPython 3.13 / 3.15 on Windows)
- `pip` (or `uv`)

### Virtual Environment Setup (PowerShell)
```powershell
cd Smart-Timetable-Generator
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

### Launch Desktop Application
```powershell
.\.venv\Scripts\python -m src.main
```
*(Alternatively: `.\.venv\Scripts\python run_app.py`)*

### Utility CLI Flags
- **Headless startup smoke check (exits `0` after ~1.5 s):**
  ```powershell
  $env:QT_QPA_PLATFORM = "offscreen"
  .\.venv\Scripts\python -m src.main --smoke
  ```
- **Render and capture a screenshot:**
  ```powershell
  $env:QT_QPA_PLATFORM = "offscreen"
  .\.venv\Scripts\python -m src.main --screenshot build\smoke_screenshots\preview.png
  ```

---

## 5. Running Automated Tests

### Pure-Python Backend Unit Suite (44 Tests)
```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
```
Covers:
- Valid deterministic timetable generation (`test_valid_timetable_generation`, `test_seed_dataset_full_generation`)
- Instructor, room, section, and partial lab-vs-lecture interval overlaps (`test_instructor_overlap_rejected`, `test_room_overlap_and_partial_lab_overlap_rejected`, `test_section_overlap_rejected`)
- Room capacity, room type compatibility, instructor availability, slot type, and foreign-key checks (`test_room_capacity_and_type_rejected`, `test_demo_conflict_timetable_detects_all_types`)
- Manual edit conflict rejection leaving schedules unchanged (`test_invalid_manual_edit_rejected`)
- AI proposal validation gating, apply-time re-validation, and offline LLM fallback (`test_ai_proposal_validation_gate`, `test_llm_fallback_when_unconfigured_or_error`)
- Atomic JSON write round-trips, backup creation, and `ApprovalGateError` (`test_file_database_atomic_roundtrip`)
- UTF-8-BOM CSV and landscape UIT PDF exports (`test_exporters.py`)

### Offscreen GUI End-to-End Smoke Verification
```powershell
.\.venv\Scripts\python scripts\gui_smoke_check.py
```
Verifies window boot, `TT-FALL2026-REF` grid/legend rendering, `TT-DEMO-CONFLICT` red cell highlighting, filter mode switching (`Section`, `Instructor`, `Room`, `All`), CRUD tab population, CSP generation, conflicting vs. valid `EditDialog` commits, AI proposal diff & confirmation, CSV/PDF export, and `ApprovalGateError` enforcement. Screenshots and preview exports are written to `build/smoke_screenshots/`.

---

## 6. Building the Standalone Windows Executable (PyInstaller)

Build the packaged desktop bundle using the included `build_exe.spec`:
```powershell
.\.venv\Scripts\pyinstaller build_exe.spec --noconfirm
```
*(Or: `.\.venv\Scripts\python -m PyInstaller build_exe.spec --noconfirm`)*

Output executable:
```text
dist\UITTimetableGenerator\UITTimetableGenerator.exe
```

Verify the compiled executable headlessly:
```powershell
$env:QT_QPA_PLATFORM = "offscreen"
$p = Start-Process dist\UITTimetableGenerator\UITTimetableGenerator.exe -ArgumentList "--smoke" -Wait -PassThru
$p.ExitCode   # Must be 0
```

---

## 7. Data Persistence, Backups & Seed Dataset Notes

- **Seed Bundle (`data/uitu_seed_data.json`):** Ships with **4 UIT departments** (`CS`, `EE`, `ET`, `MSS`), **58 authentic UIT University faculty members** from `uitu.edu.pk` (zero placeholder names), **26 classrooms & laboratories**, **40 student sections** spanning **5 flagship UIT undergraduate programs (`BSSE`, `BSCS`, `BEE`, `BCET`, `BBA`) × Semesters I–VIII**, **60 Monday–Saturday time slots**, **153 courses** (theory + practical labs), and 3 pre-seeded schedules:
  - `TT-FALL2026-ALL` (`VALID`, **389 weekly sessions**, **0 conflicts** covering all 40 sections across Semesters I–VIII)
  - `TT-FALL2026-REF` (`VALID`, exact 18-session official BSSE-VI-A reference sheet matching `docs/uit_reference_timetable.jpg`)
  - `TT-DEMO-CONFLICT` (`DRAFT`, intentionally triggers all 6 classic conflict types for validation & AI auto-fix demonstration)
- **Runtime Database Path:**
  - When running from source: `<project_root>/data/db/` and `<project_root>/data/backups/`
  - When running the frozen `.exe`: `<exe_folder>/data/db/` and `<exe_folder>/data/backups/`
- **Atomic Write & Backup Protocol:** Every JSON save writes to `<file>.tmp`, flushes buffers (`flush()` + `os.fsync()`), and atomically swaps via `os.replace()`. Overwriting/deleting an `APPROVED` timetable or resetting seed data automatically creates a timestamped backup under `data/backups/backup_YYYYMMDD_HHMMSS/`.
- **Authentic UIT Faculty & Curriculum Coverage:** All 58 faculty records use official UIT University faculty names sourced from `uitu.edu.pk` across CS (30), EE (8), ET (3), and MSS (17), while preserving exact Fall 2026 BSSE-VI-A reference sheet IDs and short codes (`Mujeeb Ur Rehman (MUR)`, `Imran Jami (818)`, `Fauzan Saeed (FS.)`, `Shaukat Wasi (817)`, `Usman Waheed (UW.)`, `Talha Ahmed (TAH)`, `Syed Hafeez-Ur-Rahman (SHR)`). The dataset generator script is included at `scripts/build_uitu_seed.py`.

---

## 8. AI Feature & Validation Note (Lab 12 Section 6 & Section 11)

### 8.1 Which Parts Use AI
1. **Runtime UIT Smart Offline NL Engine, Persona & Conflict Resolver (`src/ai/providers.py` — `RuleBasedFallbackProvider`):**
   - Translates casual conversational English into canonical structured system commands (displayed in the `Structured Command:` preview bar), e.g.:
     - *"Hey, could you please move the SCD lecture to Tuesday morning?"* → `Move CSE-301 to Tuesday morning`
     - *"Please use room R-303 for Information Security"* → `Change room of CNS-302 to R-303`
     - *"Can you make Usman Waheed teach CSE-304?"* → `Assign Usman Waheed (UW.) to CSE-304`
     - *"Fix all conflicts"* → `Resolve conflicts` (relocates colliding entries on `TT-DEMO-CONFLICT` into conflict-free slots)
     - *"Optimize gaps"* → proposes up to 5 conflict-free single-session moves reducing student idle gaps
   - Responds in-character as the **UIT University Smart Timetable Assistant** for persona/help questions (*"Who are you?"*) and live schedule queries (*"When is CSE-301 scheduled?"*, *"How many conflicts?"*).
2. **Runtime Free Cloud LLM API Integration (`src/ai/providers.py` — `LLMAPIProvider` + In-App `AI Key` Dialog):**
   - Click **`AI Key`** inside the AI Assistant panel (persisted locally to gitignored `data/db/ai_config.json`) or set environment variables (`UITU_AI_PROVIDER`, `UITU_AI_API_KEY`, `UITU_AI_MODEL`, `UITU_AI_ENDPOINT`).
   - **Recommended Free-Tier Providers (No Credit Card Required):**
     - **Google Gemini Free Tier (AI Studio):** Get a free key at `https://aistudio.google.com/apikey` → Provider `gemini`, default model `gemini-2.5-flash`.
     - **Groq Cloud Free Tier (Ultra-Fast OpenAI-Compatible):** Get a free key at `https://console.groq.com/keys` → Provider `groq`, default model `llama-3.3-70b-versatile`.
     - **OpenRouter Free Models:** Get a free key at `https://openrouter.ai/keys` → Provider `openrouter`, default model `meta-llama/llama-3.3-70b-instruct:free`.
   - Includes a live **`Test Connection`** check and structured exception classification (HTTP 401/403 unauthorized key, HTTP 429 rate-limit quota, HTTP 400/404 invalid model, network offline/timeout, invalid JSON) with transparent fallback to the offline UIT engine so the desktop app remains 100% functional without internet.
   - Structured JSON response contract requested from the LLM:
     ```json
     {
       "structured_command": "Move CSE-301 to Tuesday morning",
       "rationale": "Moved Software Construction And Development to Tuesday morning.",
       "is_advisory": false,
       "changes": [
         {
           "entry_id": "ENT-011",
           "slot_id": "TUE-P1",
           "room_id": "RM-CLLIB",
           "instructor_id": "FAC-CS-05"
         }
       ]
     }
     ```
3. **AI-Assisted Software Engineering Workflow:**
   - Development used Google Antigravity with a tiered multi-agent workflow: a high-tier model handled requirements/architecture planning, root-cause diagnostics, and visual/functional verification gates, while a fast execution model implemented code, tests, and packaging.

### 8.2 Deterministic Checks Enforced by the Application
In strict compliance with the Lab 12 **AI Correctness Rule**, AI is strictly advisory and **cannot bypass deterministic validation or silently overwrite an approved timetable**:
1. **Sole Validation Authority:** Every `AIProposal` returned by either `RuleBasedFallbackProvider` or `LLMAPIProvider` is immediately validated by `AIAssistantService` using `ConflictValidator.validate_changes()` against all 7 hard constraints (plus `INVALID_REFERENCE` and `SLOT_TYPE_MISMATCH`).
2. **Visual Gate Before Confirmation:** `AIPanel` renders a structured `Course | Current | Proposed` diff table alongside a `VALID` or `BLOCKED` validation badge and full conflict list. The **Approve & Apply** button remains disabled unless `proposal.is_validated == True`, `proposal.checked_conflicts` is empty, and `proposal.proposed_changes` is non-empty.
3. **Explicit User Confirmation & Apply-Time Re-Validation:** Clicking **Approve & Apply** sets `proposal.user_confirmed = True` and calls `AIAssistantService.apply_confirmed_proposal()`, which **re-runs `ConflictValidator`** immediately before mutating the timetable (protecting against concurrent manual edits), logs an `AI_ASSISTANT` / `MOVE_ENTRY` `(User Confirmed)` audit record, and resets timetable status to `DRAFT`.
4. **Database Approval Gate:** `FileDatabase.save_timetable()` independently re-validates any timetable marked `APPROVED` and raises `ApprovalGateError` if even a single conflict exists, preventing invalid schedules from ever being persisted as approved.
