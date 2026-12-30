# Data Design Specification — UIT Smart University Timetable Generator

**Institution:** UIT University, Department of Computer Science  
**Course:** CSE-301 — Software Construction and Development (Fall 2026)  
**Deliverable:** Lab 12 — Data Design & Persistence Architecture (`docs/data_design.md`)  
**Storage Engine:** Custom Embedded JSON File-Storage Database (`FileDatabase`)

---

## 1. Storage Architecture Overview

To keep the desktop application self-contained, portable, and free of external database server dependencies, all domain entities and generated schedules are persisted in a custom **JSON File-Storage Database** managed by `src/storage/file_database.py`.

### Directory Layout

```text
data/
├── uitu_seed_data.json          # Read-only initial UIT University seed bundle (4 depts, Fall 2026)
├── db/                          # Active runtime JSON collections
│   ├── metadata.json            # Schema version, last updated timestamp, active term
│   ├── departments.json         # Academic departments
│   ├── instructors.json         # Faculty profiles, qualified courses, availability windows
│   ├── classrooms.json          # Lecture rooms and laboratories
│   ├── sections.json            # Student sections and enrollment counts
│   ├── timeslots.json           # Configurable working days and minute-based intervals
│   ├── courses.json             # Course offerings, credit splits, session counts
│   ├── timetables.json          # Draft, valid, and approved timetables + edit audit log
│   └── ai_config.json           # Optional local AI provider/key settings (gitignored)
└── backups/                     # Timestamped automatic JSON snapshots
    └── backup_YYYYMMDD_HHMMSS/
```

---

## 2. Entity-Relationship Model

```mermaid
erDiagram
    DEPARTMENT ||--o{ INSTRUCTOR : employs
    DEPARTMENT ||--o{ COURSE : offers
    INSTRUCTOR ||--o{ AVAILABILITY_WINDOW : has
    INSTRUCTOR ||--o{ COURSE : teaches
    STUDENT_SECTION ||--o{ COURSE : enrolls_in
    COURSE ||--o{ SCHEDULE_ENTRY : scheduled_as
    INSTRUCTOR ||--o{ SCHEDULE_ENTRY : conducts
    CLASSROOM ||--o{ SCHEDULE_ENTRY : hosts
    TIME_SLOT ||--o{ SCHEDULE_ENTRY : occupies
    TIMETABLE ||--o{ SCHEDULE_ENTRY : contains

    DEPARTMENT {
        string dept_code PK
        string name
    }
    INSTRUCTOR {
        string instructor_id PK
        string full_name
        string short_code
        string dept_code FK
        list qualified_courses
    }
    AVAILABILITY_WINDOW {
        string day
        int start_minutes
        int end_minutes
    }
    CLASSROOM {
        string room_id PK
        string room_number UK
        int capacity
        string room_type
        bool allow_theory
    }
    STUDENT_SECTION {
        string section_id PK
        string program
        string semester
        string section_name
        string batch_code
        int student_count
    }
    TIME_SLOT {
        string slot_id PK
        string day
        int start_minutes
        int end_minutes
        bool is_lab_block
    }
    COURSE {
        string course_code PK
        string title
        string dept_code FK
        int theory_credits
        int lab_credits
        int weekly_sessions
        int session_duration_slots
        bool requires_lab
        string assigned_instructor_id FK
        string section_id FK
        string offering_code
    }
    TIMETABLE {
        string timetable_id PK
        string term_name
        string status
        datetime last_modified
    }
    SCHEDULE_ENTRY {
        string entry_id PK
        string course_code FK
        string instructor_id FK
        string room_id FK
        string slot_id FK
        string offering_tag
        bool is_locked
    }
```

---

## 3. Collection Schemas & Field Constraints

### 3.1 `departments.json`
Stores UIT University's academic departments.

| Field | Type | Constraints | Example |
| :--- | :--- | :--- | :--- |
| `dept_code` | `string` | Primary Key, Unique, Non-empty | `"CS"` |
| `name` | `string` | Required | `"Department of Computer Science"` |

### 3.2 `instructors.json`
Stores faculty members, their qualified courses, and weekly availability windows.

| Field | Type | Constraints | Example |
| :--- | :--- | :--- | :--- |
| `instructor_id` | `string` | Primary Key, Unique | `"FAC-CS-05"` |
| `full_name` | `string` | Required | `"Usman Waheed"` |
| `short_code` | `string` | Required (displayed on UIT grid) | `"UW."` |
| `dept_code` | `string` | Foreign Key $\rightarrow$ `departments.dept_code` | `"CS"` |
| `qualified_courses` | `list[string]` | Course codes instructor can teach | `["CSE-301", "CSC-204"]` |
| `availability` | `list[object]` | Embedded `AvailabilityWindow` records | `[{"day": "Thursday", "start_minutes": 870, "end_minutes": 1045}]` |

*Invariant:* For every availability window, $0 \le \text{start\_minutes} < \text{end\_minutes} \le 1440$.

### 3.3 `classrooms.json`
Uses a discriminator field (`room_type`) to serialize `LectureRoom` and `LabRoom` subclasses cleanly.

| Field | Type | Constraints | Example |
| :--- | :--- | :--- | :--- |
| `room_id` | `string` | Primary Key, Unique | `"RM-CLLIB"` |
| `room_number` | `string` | Unique, Non-empty | `"CL-LIB"` |
| `capacity` | `int` | $\text{capacity} > 0$ | `50` |
| `room_type` | `string` | Enum: `"Lecture"` \| `"Lab"` | `"Lab"` |
| `has_projector` | `bool` | Used when `room_type == "Lecture"` | `true` |
| `workstation_count` | `int` | Used when `room_type == "Lab"` | `50` |
| `lab_category` | `string` | Used when `room_type == "Lab"` | `"CS"` |
| `allow_theory` | `bool` | Allows theory classes in dual-use labs (`CL-II`, `CL-LIB`) | `true` |

### 3.4 `sections.json`
Stores student cohorts/sections.

| Field | Type | Constraints | Example |
| :--- | :--- | :--- | :--- |
| `section_id` | `string` | Primary Key, Unique | `"SEC-BSSE-6A"` |
| `program` | `string` | Required | `"Bachelor Of Science Software Engineering (4YR)"` |
| `semester` | `string` | Required | `"Semester VI"` |
| `section_name` | `string` | Required | `"A"` |
| `batch_code` | `string` | Required | `"24SP"` |
| `student_count` | `int` | $\text{student\_count} > 0$ | `45` |

### 3.5 `timeslots.json`
Stores discrete scheduling intervals using minutes-from-midnight so partial interval overlaps can be computed deterministically.

| Field | Type | Constraints | Example |
| :--- | :--- | :--- | :--- |
| `slot_id` | `string` | Primary Key, Unique | `"MON-LAB-01"` |
| `day` | `string` | Enum: `"Monday"` .. `"Saturday"` | `"Monday"` |
| `start_minutes` | `int` | $0 \le \text{start\_minutes} < 1440$ | `870` *(14:30 / 02:30 PM)* |
| `end_minutes` | `int` | $\text{end\_minutes} > \text{start\_minutes}$ | `1045` *(17:25 / 05:25 PM)* |
| `is_lab_block` | `bool` | `true` for 175-minute practical blocks | `true` |

*Overlap Rule:* Two slots $A$ and $B$ on the same `day` overlap if and only if:
$$\text{start}_A < \text{end}_B \quad \land \quad \text{start}_B < \text{end}_A$$

### 3.6 `courses.json`
Stores course offerings linked to a department, primary instructor, and student section.

| Field | Type | Constraints | Example |
| :--- | :--- | :--- | :--- |
| `course_code` | `string` | Primary Key, Unique | `"CSE-301 (P)"` |
| `title` | `string` | Required | `"Software Construction And Development"` |
| `dept_code` | `string` | Foreign Key $\rightarrow$ `departments.dept_code` | `"CS"` |
| `theory_credits` | `int` | $\ge 0$ | `0` |
| `lab_credits` | `int` | $\ge 0$; $\text{theory\_credits} + \text{lab\_credits} > 0$ | `1` |
| `weekly_sessions` | `int` | $\ge 1$ | `1` |
| `session_duration_slots` | `int` | $\ge 1$ (1 for 55-min lecture, 3 for 175-min lab) | `3` |
| `requires_lab` | `bool` | `true` forces assignment to `LabRoom` | `true` |
| `assigned_instructor_id` | `string` | Foreign Key $\rightarrow$ `instructors.instructor_id` | `"FAC-CS-09"` |
| `section_id` | `string` | Foreign Key $\rightarrow$ `sections.section_id` | `"SEC-BSSE-6A"` |
| `offering_code` | `string` | UIT offering tag displayed in timetable cell | `"Fall 2026-24SP-BS SE-CSE-301 (P)-A-8752"` |

### 3.7 `timetables.json`
Stores generated and edited timetables along with an audit trail separating manual edits from AI-assisted edits.

```json
{
  "timetables": [
    {
      "timetable_id": "TT-FALL2026-001",
      "term_name": "Fall 2026",
      "status": "APPROVED",
      "last_modified": "2026-12-28T16:30:00",
      "entries": [
        {
          "entry_id": "ENT-001",
          "course_code": "CSE-301 (P)",
          "instructor_id": "FAC-CS-09",
          "room_id": "RM-CSLAB",
          "slot_id": "MON-LAB-01",
          "offering_tag": "Fall 2026-24SP-BS SE-CSE-301 (P)-A-8752",
          "is_locked": false
        }
      ],
      "audit_log": [
        {
          "timestamp": "2026-12-28T16:28:10",
          "source": "AI_ASSISTANT",
          "action": "MOVE_ENTRY",
          "summary": "Moved CSE-301 to Thursday 03:30-05:25 (User Confirmed)"
        }
      ]
    }
  ]
}
```

---

## 4. Data Integrity, Atomic Writes & Backup Protocol

1. **Atomic Write Guarantee (`atomicWriteJson`):**
   * Every write serializes JSON to `<target>.json.tmp` in the same directory, flushes OS buffers (`f.flush()` + `os.fsync(f.fileno())`), and atomically swaps it into place via `os.replace(tmp_path, target_path)`.
   * Prevents partial/corrupted JSON files if the desktop app crashes or loses power.
2. **Referential Integrity on Load & Delete:**
   * Deleting an instructor, room, section, or time slot checks for active references in `courses.json` and `timetables.json`, blocking destructive orphans or prompting safe reassignment.
3. **Approval Gate:**
   * `FileDatabase.save_timetable()` refuses to persist any timetable with `status == "APPROVED"` unless `ConflictValidator.validate_timetable()` returns zero conflicts.
4. **Automatic Backups:**
   * Before overwriting an existing `APPROVED` timetable or resetting seed data, `create_backup()` copies `data/db/` into `data/backups/backup_YYYYMMDD_HHMMSS/`.

---

## 5. Seed Dataset Specification (`data/uitu_seed_data.json`)

Generated reproducibly via `scripts/build_uitu_seed.py`, the application ships pre-seeded with:
* **4 UIT University Departments:** Computer Science (`CS`), Electrical Engineering (`EE`), Engineering Technology (`ET`), and Management & Social Sciences (`MSS`).
* **58 Authentic UIT Faculty Members (`uitu.edu.pk`):** `30 CS`, `8 EE`, `3 ET`, `17 MSS` — zero placeholder names, preserving the exact 7 Fall 2026 BSSE-VI-A reference sheet IDs & short codes (`MUR`, `818`, `FS.`, `817`, `UW.`, `TAH`, `SHR`), qualified courses, and realistic availability windows.
* **26 Classrooms & Labs:** 16 Lecture classrooms (`R-101`–`R-105`, `R-201`–`R-204`, `R-301`–`R-304`, `R-401`–`R-403`), 5 dual-use computing labs (`CL-I`–`CL-IV`, `CL-LIB` with `allow_theory=true`), and 5 dedicated engineering/CS labs (`CS LAB`, `EE-LAB-1`, `EE-LAB-2`, `ET-LAB-1`, `ET-LAB-2`).
* **60 Time Slots:** Monday–Saturday × (9 × 55-minute lecture periods `08:30–05:25` + 1 × 175-minute practical lab block `02:30–05:25`). Auto-scheduling reserves Friday `12:30–02:25` for Jummah prayer.
* **40 Student Sections (5 Flagship UIT Programs × Semesters I–VIII):**
  * `BSSE` — Bachelor Of Science Software Engineering (4YR): `SEC-BSSE-1A` .. `SEC-BSSE-8A`
  * `BSCS` — Bachelor Of Science Computer Science (4YR): `SEC-BSCS-1A` .. `SEC-BSCS-8A`
  * `BEE` — Bachelor Of Engineering Electrical (4YR): `SEC-BEE-1A` .. `SEC-BEE-8A`
  * `BCET` — Bachelor Of Science Computer Engineering Technology (4YR): `SEC-BCET-1A` .. `SEC-BCET-8A`
  * `BBA` — Bachelor Of Business Administration (4YR): `SEC-BBA-1A` .. `SEC-BBA-8A`
* **153 Courses (Theory + Practical Labs):** Including the exact 7 Fall 2026 BSSE-VI-A reference courses (`CNS-302`, `CSC-302`, `CSC-315`, `CSE-301`, `CSE-301 (P)`, `CSE-304`, `MSC-203`) plus complete curricula across all 40 sections (`389` total weekly sessions).
* **3 Pre-Seeded Timetables:**
  * `TT-FALL2026-ALL` (`VALID`): **389 conflict-free sessions** covering all 40 sections across Semesters I–VIII, using Lecture rooms for theory, 0 Friday Jummah sessions, and balanced Monday–Saturday campus load.
  * `TT-FALL2026-REF` (`VALID`): Exact 18-entry official BSSE-VI-A reference sheet matching `docs/uit_reference_timetable.jpg` (0 conflicts).
  * `TT-DEMO-CONFLICT` (`DRAFT`): 19 entries triggering all 6 classic conflict types (including partial lab-vs-lecture overlap) for validation and AI Auto-Fix demonstration.