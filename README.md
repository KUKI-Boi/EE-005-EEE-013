# EE-005-EEE-013 · Substation Battery Bank Health and Replacement Planner

Command-file driven Python 3.10+ engine for evaluating 110 V and 220 V substation lead-acid battery banks (`FLOODED` and `VRLA`), computing State of Health (`SoH %`), classifying risk, scoring replacement priority, and allocating the annual replacement budget with a 15% emergency reserve.

## Repository Structure

```text
├── DESIGN.md                              # Week 1 architecture & business rules (BR-01 .. BR-10)
├── EEE-013_Week1_Design_Document.pdf      # Exported Week 1 Design Document
├── pyproject.toml                         # Project metadata & pytest configuration
├── src/
│   └── battery_planner/
│       ├── __init__.py
│       ├── models.py                      # Shared domain dataclasses & enums
│       ├── ingestion.py                   # Member 1: command/data parsing & reading validation
│       ├── health.py                      # Member 1: cell flags, SG correction, spread, SoH %
│       ├── classifier.py                  # Member 2: charger fault, string V check, risk & priority
│       ├── budget.py                      # Member 3: costing & 85%/15% budget allocation
│       └── cli.py                         # Command-file CLI entrypoint
└── tests/
    ├── test_health.py
    ├── test_classifier.py
    └── test_budget.py
```

## Module Ownership

- **Member 1 (Battery Health Analysis):** `ingestion.py`, `health.py`, `tests/test_health.py`
- **Member 2 (Classification & Scoring):** `classifier.py`, `tests/test_classifier.py`
- **Member 3 (Budget & Optimisation):** `budget.py`, `tests/test_budget.py`
- **Shared Core:** `models.py`, `cli.py`

## Setup & Tests (Python 3.10+)

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
```
