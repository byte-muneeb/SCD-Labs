# Lab 06 — Exception Handling and Fault Tolerance

- **University:** UIT University, Department of Computer Science
- **Course:** CSE-301 — Software Construction and Development (Fall 2026)
- **Student:** Muneeb Ahmed Siddiqui (`24SP-030-SE`)
- **Date:** November 2, 2026

## Objective
Construct fault-tolerant programs by implementing Python exception-handling techniques (`try`, `except`, `else`, `finally`, custom exceptions, retries, and checkpoint recovery).

## Tasks & Deliverables
- **Task 1 (`Code/TASK1.py`):** Safe integer input reader (`safe_input`) with custom exceptions (`InvalidInput`, `OperationNotFound`) and safe arithmetic calculator (`+`, `-`, `*`, `/`, `//`, `%`, `**`, `sqrt`, `square`, `cube`).
- **Task 2 (`Code/task2_safe_fetch.py`):** Fault-tolerant `safe_fetch(url, retries=3)` querying `https://official-joke-api.appspot.com/jokes/random`, handling `Timeout`, `ConnectionError`, `HTTPError`, and `JSONDecodeError` with 1-second retries and fallback `{"status": "fallback", "data": None}`.
- **Task 3 (`Code/main.py`, `Code/primary.py`, `Code/recovery.py`):** Three-module fault-tolerant processing system with simulated random crashes and checkpoint-based recovery.

## Contents
- `Lab-Manual.pdf` — Completed Lab 06 manual, code screenshots, and outputs
- `Code/TASK1.py`
- `Code/task2_safe_fetch.py`
- `Code/main.py`, `Code/primary.py`, `Code/recovery.py`

## How to Run
```bash
python Code/TASK1.py
python Code/task2_safe_fetch.py   # requires: pip install requests
python Code/main.py
```
