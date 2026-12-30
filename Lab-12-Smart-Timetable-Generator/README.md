# Lab 12 — Smart University Timetable Generator (Open-Ended Lab)

- **University:** UIT University, Department of Computer Science
- **Course:** CSE-301 — Software Construction and Development (Fall 2026)
- **Student:** Muneeb Ahmed Siddiqui (`24SP-030-SE`)
- **Date:** December 30, 2026

## Objective
To design and develop an editable university timetable application by translating software requirements into a working Python solution, applying software design, data management, testing, version control, and AI-assisted development practices.

## Project Overview
**UIT Smart University Timetable Generator** is a standalone Python OOP desktop application built with **PySide6**, **ReportLab**, an atomic **JSON File-Storage Database**, a deterministic **Backtracking CSP Scheduler & Conflict Validator**, and a strictly validated **AI Timetable Assistant** modeled on UIT University's official weekly timetable format.

## Implemented Capabilities
- **FR-01 – FR-04:** Full CRUD management for Courses, Instructors (with weekly availability windows), polymorphic Classrooms (`LectureRoom`, `LabRoom`), and configurable scheduling slots.
- **FR-05 – FR-08:** Deterministic conflict-free timetable generation (389 weekly sessions across 40 sections / 5 UIT programs × Semesters I–VIII), 3-view workspace (`Weekly Grid`, `Course Legend`, `List View`), interactive editing, and real-time `ConflictValidator` enforcement (HC-01 – HC-07, SC-01 – SC-05).
- **FR-09:** Atomic JSON persistence with automatic backups plus UTF-8 CSV and UIT-formatted landscape PDF export.
- **FR-10:** Dockable AI Timetable Assistant (Gemini / Groq / OpenRouter + rule-based offline fallback) with mandatory deterministic validation and diff preview before any edit is applied.
- **Testing:** 44 pure-Python `unittest` test cases covering validation, scheduling, editing, AI gating, atomic file storage, and CSV/PDF export (`Ran 44 tests — OK`).

## Contents
- `Lab-Manual.pdf` — Completed Lab 12 manual and solution documentation
- `Code/Smart-Timetable-Generator/` — Full source code (`src/`), design deliverables (`docs/`), seed dataset (`data/`), unit tests (`tests/`), and setup instructions (`README.md`)
