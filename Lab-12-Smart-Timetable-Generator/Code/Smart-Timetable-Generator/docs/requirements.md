# Requirements Analysis — Smart University Timetable Generator

**Institution:** UIT University (Department of Computer Science)  
**Course:** CSE-301 — Software Construction and Development (Fall 2026)  
**Lab:** Lab 12 — Open-Ended Lab  
**Target Platform:** Standalone Desktop Application (Pure Python 3.11+ OOP Backend, PySide6 GUI, Custom File-Storage Database, PyInstaller Executable)

---

## 1. Project Overview

Universities prepare weekly timetables across multiple academic departments, courses, instructors, classrooms, laboratories, and student sections. Manual scheduling is error-prone and frequently leads to overlapping lectures, double-booked rooms, instructor over-allocation, or unsuitable room assignments.

The **Smart University Timetable Generator** is a standalone desktop application designed to:
1. Manage academic entities (departments, courses, instructors, classrooms, student sections, and configurable time slots) using a self-contained file-storage database.
2. Automatically generate conflict-free weekly timetables modeled on **UIT University's official timetable format** (including both the weekly grid and the Theory/Practical course summary legend).
3. Allow interactive editing of scheduled entries with real-time deterministic constraint validation.
4. Provide an **AI-Assisted Timetable Feature** (natural-language editing and schedule optimization) where every AI proposal is strictly validated by the application's core validation engine before user confirmation.
5. Export approved timetables to readable **CSV** and **UIT-formatted PDF** documents.

---

## 2. System Actors

| Actor | Role & Responsibilities |
| :--- | :--- |
| **Timetable Coordinator** *(Primary User)* | Manages departments, courses, instructors (including availability), classrooms/labs, student sections, and time slots; triggers automatic timetable generation; edits schedule cells; reviews and approves/rejects AI suggestions; saves and exports schedules. |
| **Faculty / Academic Viewer** *(Secondary User)* | Views generated timetables filtered by section, instructor, or classroom; inspects course/faculty legends; exports official CSV or PDF timetable sheets. |
| **AI Timetable Assistant** *(External/Hybrid Service)* | Interprets natural-language scheduling requests (e.g., *"Move CSE-301 to Thursday afternoon"*) and suggests gap-minimizing optimizations. Acts strictly in an advisory capacity; cannot bypass validation or directly modify an approved schedule. |

---

## 3. Functional Requirements

| ID | Requirement Name | Detailed Specification |
| :--- | :--- | :--- |
| **FR-01** | **Manage Courses** | Users can add, view, update, and delete courses. Each course stores: Course Code (e.g., `CSE-301`, `CSE-301 (P)`), Course Title, Department, Credit Hours split (Theory + Lab, e.g., `2+0`, `3+0`, `0+1`), required weekly sessions, session duration, assigned Instructor, target Student Section, offering reference tag (e.g., `Fall 2026-24SP-BS SE-CSE-301-A-8759`), and whether it requires a laboratory room. |
| **FR-02** | **Manage Instructors** | Users can register, view, update, and remove instructors across all four UIT University departments (`CS`, `EE`, `ET`, `MSS` — pre-seeded with **58 authentic faculty from `uitu.edu.pk`**). Each record stores: Instructor ID, Full Name, Short Code (e.g., `UW.`, `FS.`, `SHR`, `818`), Department, assigned/qualified courses, and a dedicated Weekly Availability Windows sub-table editor. (A **Departments** CRUD tab also manages department records.) |
| **FR-03** | **Manage Classrooms** | Users can add, view, update, and remove rooms (**26 pre-seeded classrooms & labs**). Each room stores: Room ID, Room Number (e.g., `R-101`–`R-403`, `CL-I`–`CL-IV`, `CL-LIB`, `CS LAB`, `EE-LAB-1/2`, `ET-LAB-1/2`), seating capacity, room type (`Lecture` or `Lab`), and an optional dual-use flag (`allow_theory`) for computing labs that can host theory overflow. |
| **FR-04** | **Define Scheduling Slots** | Users can configure working days (Monday–Sunday; pre-seeded Monday–Saturday with 60 slots supporting UIT's Saturday classes) and time intervals. Supports standard 55-minute lecture periods (`08:30–09:25` through `04:30–05:25`) and 175-minute practical lab blocks (`02:30–05:25`). |
| **FR-05** | **Generate Timetable** | Automatically generates a deterministic, conflict-free weekly timetable across all **5 UIT undergraduate programs (`BSSE`, `BSCS`, `BEE`, `BCET`, `BBA`) × Semesters I–VIII (40 sections, 153 courses, 389 sessions)** in < 1 second while satisfying all hard constraints, preferring lecture classrooms for theory, honoring the Friday Jummah break (`12:30–02:25`), and balancing load across Monday–Saturday. |
| **FR-06** | **View Timetable** | Displays a zero-scroll, full-height **3-View Timetable Workspace** (`Weekly Grid` \| `Course Legend` \| `List View` with instant search) modeled on UIT University's official layout. Includes a cascading **Program** filter (`BSSE`, `BSCS`, `BEE`, `BCET`, `BBA`), **`◀` / `▶` Semester Stepper** (Semesters I–VIII), live `courses • sessions` stats pill, Section / Instructor / Room / All filtering, optional course color-coding, and optional active-day filtering. |
| **FR-07** | **Edit Timetable** | Users can double-click any class cell (or click **Edit**) to change Day, Time Slot, Classroom, Instructor, lock status (`is_locked`), or remove the entry, and double-click any empty slot (or click **+ Add**) to manually schedule a new class. Every proposed edit is validated in real time by `ConflictValidator` before being accepted. |
| **FR-08** | **Validate Timetable** | Detects and reports all scheduling conflicts with clear messages identifying the conflict type and colliding entries, highlights colliding cells in red, populates the **Validation** tab with one-click **Auto-Fix via AI**, and blocks invalid approvals via `ApprovalGateError`. |
| **FR-09** | **Save and Export** | Persists all academic data and timetables atomically to the custom JSON file-storage database (`Save Draft`, `Approve`, `Del` schedule, `Reset` seed with automatic backups), and exports valid schedules (Active Section or All 40 Sections) to **UTF-8 CSV** and landscape **UIT-Formatted PDF**. |
| **FR-10** | **AI-Assisted Enhancement** | Provides a dockable **AI Timetable Assistant** with the **UIT University Timetable Maker AI Persona**, conversational-to-structured command formatting, live schedule Q&A, **Conflict Auto-Fix**, **Gap Optimization**, and an in-app **AI Key** setup for free cloud LLM tiers (Google Gemini, Groq, OpenRouter) + seamless offline fallback. Every AI change is shown as a reviewable diff, validated by `ConflictValidator`, and requires explicit user confirmation. |

---

## 4. Scheduling Constraints

### 4.1 Hard Constraints (Mandatory — Enforced by `ConflictValidator`)
1. **Instructor No-Overlap:** An instructor cannot be assigned to two or more classes whose time intervals overlap on the same day.
2. **Room No-Overlap:** A classroom or laboratory cannot host two or more classes whose time intervals overlap on the same day.
3. **Section No-Overlap:** A student section cannot attend two or more classes whose time intervals overlap on the same day.
4. **Instructor Availability:** A class may only be scheduled during a day and time interval in which its assigned instructor is marked available.
5. **Room Capacity:** The assigned classroom's capacity must be greater than or equal to the target student section's headcount ($\text{capacity} \ge \text{section\_size}$).
6. **Room Type Compatibility:** A laboratory/practical course (e.g., `CSE-301 (P)`) must be assigned to a `Lab` room. A theory lecture must be assigned to a `Lecture` room (or a `Lab` explicitly configured as dual-use).
7. **Partial Interval Overlap Detection:** Because UIT University uses both 55-minute periods (`02:30–03:25`, `03:30–04:25`, `04:30–05:25`) and 3-hour practical blocks (`02:30–05:25`), overlap checks must compare continuous minute intervals:
   $$\text{overlap}(A, B) \iff (\text{start}_A < \text{end}_B) \land (\text{start}_B < \text{end}_A)$$
   Two slots on the same day are treated as conflicting if their intervals intersect in any way, even if their slot IDs differ.

### 4.2 Soft Constraints (Optimization Preferences)
1. **SC-01 Consecutive Theory Blocks:** Multi-credit theory courses (e.g., 3-credit lectures) preferentially schedule in consecutive slots on the same day (`+10` score bonus).
2. **SC-02 Room Consistency:** Consecutive sessions of the same course on the same day preferentially share the same room (`+5` score bonus).
3. **SC-03 Gap Minimization:** Minimize idle free periods between classes for each student section (`-8` penalty per 55-minute idle gap).
4. **SC-04 Lecture-Room Preference for Theory:** Theory lectures prioritize dedicated `LectureRoom` classrooms (`R-101`–`R-403`) ahead of dual-use computer labs (`CL-I`–`CL-LIB`), preserving labs for practicals and overflow.
5. **SC-05 Friday Jummah Prayer Break & Weekly Day Balance:** Automatic generation avoids scheduling during UIT's Friday Jummah prayer break (`12:30–02:25`) and distributes campus sections evenly across Monday–Saturday (capped at 6 periods/day per section).

---

## 5. AI Correctness & Governance Rules

In strict compliance with Lab 12 Section 6:
* **Validation Authority:** The application's deterministic `ConflictValidator` is the sole authority on schedule validity. No AI-generated timetable or edit is ever trusted without passing all hard constraint checks.
* **Human-in-the-Loop Confirmation:** AI proposals must be presented to the user in a clear preview/diff dialog showing the proposed change and its validation status. AI suggestions must never silently overwrite an approved timetable.
* **Graceful Fallback:** If an external AI API is unavailable or unconfigured, the application must gracefully fall back to a local, rule-based natural-language parser and heuristic optimizer so the desktop application remains fully functional offline.

---

## 6. Non-Functional Requirements

| Category | Requirement |
| :--- | :--- |
| **Architecture & Testability** | Core domain models, scheduling engine, conflict validator, and file-storage layer must be strictly decoupled from the PySide6 GUI so all core logic can be verified independently using Python's `unittest` framework. |
| **Persistence & Integrity** | Custom JSON-based file-storage database must use atomic file writes (write-to-temp + replace) to prevent data corruption on unexpected shutdowns, and support automatic backups. |
| **Usability** | The GUI must mirror UIT University's official timetable layout so coordinators and students can read schedules immediately without training. Validation errors must clearly state *why* an action was rejected. |
| **Portability** | The application must be packageable into a standalone desktop executable (via PyInstaller) requiring no external database server or manual Python installation on the target machine. |
| **Performance** | Timetable generation for the full university dataset (40 sections, 153 courses, 389 sessions) completes in **~0.9 s**; single-cell edit validation completes in **< 100 ms**; 40-section PDF export completes in **< 2 s**. |

---

## 7. Assumptions & Scope Boundaries

1. **Academic Calendar & University Dataset:** The default seed dataset reflects **UIT University Fall 2026** across all 4 departments (`CS`, `EE`, `ET`, `MSS`), **58 authentic faculty members sourced from `uitu.edu.pk`**, **26 rooms/labs**, **40 student sections covering all 5 flagship UIT programs (`BSSE`, `BSCS`, `BEE`, `BCET`, `BBA`) × Semesters I–VIII**, **153 courses**, the full 389-session `TT-FALL2026-ALL` timetable, the official reference **Semester VI BSSE-A** schedule (`TT-FALL2026-REF`), and the 6-conflict demo schedule (`TT-DEMO-CONFLICT`).
2. **Time Cadence:** Standard UIT lecture periods are 55 minutes long with 5-minute transition gaps (`08:30–09:25` through `04:30–05:25`), and practical labs span 175 minutes (`02:30–05:25`). Users may customize days and slots via FR-04.
3. **Single-User Desktop Context:** The application is designed for single-user desktop operation; concurrent multi-user network locking is out of scope for Lab 12.
4. **Conflict Demonstration:** The default dataset will include realistic tight constraints (and dedicated test fixtures) to demonstrate conflict detection across all six hard constraints.