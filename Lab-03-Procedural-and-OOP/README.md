# Lab 03 — Procedural and Object-Oriented Programming

- **University:** UIT University, Department of Computer Science
- **Course:** CSE-301 — Software Construction and Development (Fall 2026)
- **Student:** Muneeb Ahmed Siddiqui (`24SP-030-SE`)
- **Date:** August 17, 2026

## Objective
Introduce imperative and procedural programming paradigms and implement object-oriented principles in Python using clean design, modularity, and code reusability.

## Tasks & Deliverables
- **Task 1 (`Code/task1_markdown_parser.py`):** Character-level state machine `parse_markdown_headers(text)` converting `#` (uppercase + `=`) and `##` (normal case + `-`) markdown headers to ASCII formatting while leaving `###+` headers unchanged.
- **Task 2 (`Code/findit_lite.zip`):** **FindIt Lite** local semantic file search CLI application with UML class diagrams, 42-file sample dataset generator (`tools/generate_dataset.py` + `tools/queries.json`), and modular `findit` package (`app.py`, `cli.py`, `database.py`, `embeddings.py`, `extractors.py`, `indexer.py`, `locations.py`, `models.py`, `scanner.py`, `search.py`, `settings.py`, `status.py`, `vector_index.py`, `categorizer.py`, `history.py`, `errors.py`).

## Contents
- `Lab-Manual.pdf` — Completed Lab 03 manual, UML diagrams, method tables, and CLI outputs
- `Code/task1_markdown_parser.py` — Markdown header parser state machine
- `Code/findit_lite.zip` — FindIt Lite source archive (diagrams, dataset generator, and `findit` package)

## How to Run
```bash
python Code/task1_markdown_parser.py
```
To run FindIt Lite, extract `Code/findit_lite.zip` and run the `findit` CLI module from its extracted folder.
