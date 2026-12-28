# Lab 09 — Test-Driven Development (TDD)

- **University:** UIT University, Department of Computer Science
- **Course:** CSE-301 — Software Construction and Development (Fall 2026)
- **Student:** Muneeb Ahmed Siddiqui (`24SP-030-SE`)
- **Date:** December 7, 2026

## Objective
Study the concepts of Test-Driven Development (TDD) and unit testing in Python using `unittest`.

## Tasks & Deliverables
*(Note: `task1.py`–`task4.py` were originally placed in `LAB8/CODE` and have been relocated here to match Lab 09.)*

- **Task 1 (`Code/task1.py`):** `Testmethods` (`unittest.TestCase`) with 31 tests for `to_celsius()` and `to_fahrenheit()` (freezing/boiling/room/body/negative/decimal/extreme values, invalid types, NaN/Inf, round-trip).
- **Task 2 (`Code/task2.py`):** `TestStringUtilities` with 31 tests for `reverse_string()`, `is_palindrome()`, and `count_vowels()`.
- **Task 3 (`Code/task3.py`):** `TestBankAccount` with 21 tests for `BankAccount` (`deposit`, `withdraw`, `get_balance`, invalid/insufficient balance rules).
- **Task 4 (`Code/task4.py`):** `TestShoppingCart` test suite for `ShoppingCart` (`add_item`, `remove_item`, `get_total`, `get_item_count`, `apply_discount`, edge/error cases).

## Contents
- `Lab-Manual.pdf` — Completed Lab 09 manual, test screenshots, and outputs
- `Code/task1.py` — Temperature converter tests & implementation
- `Code/task2.py` — String utilities tests & implementation
- `Code/task3.py` — BankAccount tests & implementation
- `Code/task4.py` — ShoppingCart tests & initial implementation

## How to Run Tests
```bash
python Code/task1.py -v
python Code/task2.py -v
python Code/task3.py -v
python Code/task4.py -v
```
