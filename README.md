# CSE-301 — Software Construction and Development (SCD-Labs)

- **University:** UIT University, Department of Computer Science
- **Course:** CSE-301 — Software Construction and Development (Fall 2026)
- **Student Name:** Muneeb Ahmed Siddiqui
- **Student ID:** `24SP-030-SE`
- **Labs Repository (`SCD-Labs`):** [https://github.com/byte-muneeb/SCD-Labs](https://github.com/byte-muneeb/SCD-Labs)
- **Course Project (Spotify Clone):** [https://github.com/byte-muneeb/Spotify-Clone-SCD-Project-](https://github.com/byte-muneeb/Spotify-Clone-SCD-Project-) *(hosted in a separate GitHub repository)*

This repository contains all completed lab manuals, documentation, and source code for **CSE-301 Software Construction and Development**, organized according to the Lab 11 directory structure.

## Lab Index

| Lab | Topic | Date | Contents |
| --- | --- | --- | --- |
| [Lab 01](Lab-01-Requirement-Elicitation/) | Requirement Elicitation | — | Requirements Gathering Document v1.0 (**AI Marketing Agent**) |
| [Lab 02](Lab-02-Project-Planning-and-Analysis/) | Project Planning & Analysis | Aug 11, 2026 | Team Charter, Week 1 Progress Report, Risk Register, Gantt Chart |
| [Lab 03](Lab-03-Procedural-and-OOP/) | Procedural & OOP | Aug 17, 2026 | Markdown parser state machine, **FindIt Lite** (`findit_lite.zip`) |
| [Lab 04](Lab-04-Functional-Programming/) | Functional Programming | Sep 12, 2026 | Higher-order `process_list`, `map`/`filter`/`reduce`, recursive `flatten_list` |
| [Lab 05](Lab-05-Code-Quality-and-Refactoring/) | Code Quality & Refactoring | Sep 26, 2026 | Static analysis (`flake8`, `pylint`, `mypy`, `bandit`) & refactored **FindIt Lite** |
| [Lab 06](Lab-06-Exception-Handling-and-Fault-Tolerance/) | Exception Handling & Fault Tolerance | Nov 2, 2026 | Safe input & calculator, `safe_fetch`, 3-module checkpoint recovery |
| [Lab 07](Lab-07-Concurrent-Programming/) | Concurrent Programming | Nov 9, 2026 | Threading, named threads, sleep priority, multiprocessing, GIL benchmark, shared counter |
| [Lab 08](Lab-08-Abstract-Data-Types/) | Abstract Data Types | Nov 30, 2026 | Dense `Matrix`, `SparseMatrix` (COO/CSR), stack-based `UndoRedoManager` |
| [Lab 09](Lab-09-Test-Driven-Development/) | Test-Driven Development (TDD) | Dec 7, 2026 | `unittest` suites: Temperature Converter, String Utilities, `BankAccount`, `ShoppingCart` |
| [Lab 10](Lab-10-GUI-Development-using-AI/) | GUI Development using AI | Dec 7, 2026 | **UITU Student Portal** (Figma Make — React 19, TypeScript, Vite 8, Tailwind 4) |
| [Lab 11](Lab-11-Git-and-GitHub/) | Git and GitHub | Dec 14, 2026 | Structured `SCD-Labs` repository setup & Lab 11 manual |
| [Lab 12](Lab-12-Smart-Timetable-Generator/) | Smart University Timetable Generator (Open-Ended Lab) | Dec 30, 2026 | **UIT Smart Timetable Generator** (PySide6, CSP Scheduler, Conflict Validator, AI Assistant, 44 unit tests) |

## Repository Structure

```text
SCD-Labs/
├── README.md
├── .gitignore
├── Lab-01-Requirement-Elicitation/
│   ├── README.md
│   ├── Lab-Manual.pdf
│   └── Code/
├── Lab-02-Project-Planning-and-Analysis/
│   ├── README.md
│   ├── Lab-Manual.pdf
│   └── Code/
├── Lab-03-Procedural-and-OOP/
│   ├── README.md
│   ├── Lab-Manual.pdf
│   └── Code/
│       ├── task1_markdown_parser.py
│       └── findit_lite.zip
├── Lab-04-Functional-Programming/
│   ├── README.md
│   ├── Lab-Manual.pdf
│   └── Code/
│       ├── task1_higher_order.py
│       ├── task2_map_filter_reduce.py
│       └── task3_flatten_list.py
├── Lab-05-Code-Quality-and-Refactoring/
│   ├── README.md
│   ├── Lab-Manual.pdf
│   └── Code/
│       └── findit_lite.zip
├── Lab-06-Exception-Handling-and-Fault-Tolerance/
│   ├── README.md
│   ├── Lab-Manual.pdf
│   └── Code/
│       ├── TASK1.py
│       ├── task2_safe_fetch.py
│       ├── main.py
│       ├── primary.py
│       └── recovery.py
├── Lab-07-Concurrent-Programming/
│   ├── README.md
│   ├── Lab-Manual.pdf
│   └── Code/
│       └── task1.py … task6.py
├── Lab-08-Abstract-Data-Types/
│   ├── README.md
│   ├── Lab-Manual.pdf
│   └── Code/
│       ├── task1_matrix.py
│       ├── task2_sparse_matrix.py
│       └── task3_undo_redo.py
├── Lab-09-Test-Driven-Development/
│   ├── README.md
│   ├── Lab-Manual.pdf
│   └── Code/
│       └── task1.py … task4.py
├── Lab-10-GUI-Development-using-AI/
│   ├── README.md
│   ├── Lab-Manual.pdf
│   └── Code/
│       └── UITU PORTAL/
├── Lab-11-Git-and-GitHub/
│   ├── README.md
│   ├── Lab-Manual.pdf
│   └── Code/
└── Lab-12-Smart-Timetable-Generator/
    ├── README.md
    ├── Lab-Manual.pdf
    └── Code/
        └── Smart-Timetable-Generator/
```

## Quick Start

### Python Labs (Labs 03–09)
```bash
python Lab-03-Procedural-and-OOP/Code/task1_markdown_parser.py
python Lab-04-Functional-Programming/Code/task2_map_filter_reduce.py
python Lab-08-Abstract-Data-Types/Code/task1_matrix.py
python Lab-09-Test-Driven-Development/Code/task1.py -v
```

### Lab 10 — UITU Student Portal (React + TypeScript + Vite)
Live demo: [https://uitu-portal.vercel.app/](https://uitu-portal.vercel.app/)
```bash
cd "Lab-10-GUI-Development-using-AI/Code/UITU PORTAL/UIT portal"
pnpm install
pnpm dev
```

### Lab 12 — UIT Smart University Timetable Generator (PySide6)
```bash
cd "Lab-12-Smart-Timetable-Generator/Code/Smart-Timetable-Generator"
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m src.main
```
Run unit tests:
```bash
python -m unittest discover -s tests -t . -v
```

## Course Project
- **Spotify Clone (CSE-301 Semester Project):** [https://spotify-clone-scd-project.vercel.app](https://github.com/byte-muneeb/Spotify-Clone-SCD-Project-) — maintained and pushed in its own dedicated GitHub repository.
