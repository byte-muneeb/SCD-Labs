# Lab 07 — Concurrent Programming

- **University:** UIT University, Department of Computer Science
- **Course:** CSE-301 — Software Construction and Development (Fall 2026)
- **Student:** Muneeb Ahmed Siddiqui (`24SP-030-SE`)
- **Date:** November 9, 2026

## Objective
Design and implement concurrent programming mechanisms using Python `threading` and `multiprocessing`, and understand the Global Interpreter Lock (GIL).

## Tasks & Deliverables
- **Task 1 (`Code/task1.py`):** Two threads (`A` and `B`) concurrently printing `"Hello from A"` and `"Hello from B"` 5 times each.
- **Task 2 (`Code/task2.py`):** Named threads (`Reader`, `Writer`, `Logger`) performing file read/write (`data.txt`) and logging with `t2.join()`.
- **Task 3 (`Code/task3.py`):** Simulating thread priority using `time.sleep(0.1)` vs `time.sleep(0.3)`.
- **Task 4 (`Code/task4.py`):** Two `multiprocessing.Process` instances printing numbers `1–10` and letters `A–Z`.
- **Task 5 (`Code/task5.py`):** Performance comparison of 2 threads vs 2 processes looping up to `5,000,000`.
- **Task 6 / Self Study (`Code/task6.py`):** Inter-process counter experiment comparing threading vs multiprocessing.

## Contents
- `Lab-Manual.pdf` — Completed Lab 07 manual, code screenshots, and outputs
- `Code/task1.py` through `Code/task6.py`

## How to Run
```bash
python Code/task1.py
python Code/task2.py
python Code/task3.py
python Code/task4.py
python Code/task5.py
python Code/task6.py
```
