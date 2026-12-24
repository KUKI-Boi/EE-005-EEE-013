# Decision Log · EE-005-EEE-013

This log records architectural choices, boundary interpretations, and assumptions made during development. Items marked **Pending Verification** will be cross-checked against the 15 visible expected outputs once the Week 2 sample dataset is released.

---

| ID | Date | Topic | Decision & Rationale | Status |
| :--- | :--- | :--- | :--- | :--- |
| **DL-01** | 2026-12-02 | Implementation Language | Selected **Python 3.10+** for strong dataclass typing, rapid CLI/CSV parsing, and clean `pytest` unit testing. | Final |
| **DL-02** | 2026-12-02 | Module Ownership Split | Split into 3 member-owned stages (`ingestion.py` + `health.py` for Member 1; `classifier.py` for Member 2; `budget.py` for Member 3) with shared `models.py` and `cli.py`. Costing is computed in `budget.py` and joined into the evaluation table. | Final |
| **DL-03** | 2026-12-24 | Floating-Point Boundary Precision | Round voltage deviation (`round(abs(v - v_ref), 6)`) and corrected SG (`round(sg_corr, 6)`) before threshold comparisons so IEEE-754 representation artifacts (e.g., `2.35 - 2.25 = 0.10000000000000009`) do not misclassify exact `0.05 V`, `0.10 V`, or `1.180` boundaries. | Final |
| **DL-04** | 2026-12-24 | Per-Cell Flag Aggregation | When a `FLOODED` cell fails both float-voltage and SG checks, take the **worst severity per cell** (`FAULTY` > `WEAK` > `NORMAL`) so one physical cell is counted once in `faulty_count` / `weak_count`, while `low_sg_count` tracks all cells with corrected SG `< 1.180`. | Pending Verification |
| **DL-05** | 2026-12-24 | Calendar Date Arithmetic | Compute `age_whole_years` using calendar anniversary `(eval_date.year - install_date.year) - ((eval_date.month, eval_date.day) < (install_date.month, install_date.day))`, and treat "within 15 months" as `test_date >= eval_date shifted back 15 calendar months` (inclusive boundary). | Pending Verification |
| **DL-06** | 2026-12-24 | Missing Cells in Valid Readings | Per BR-04, if a reading has `<= 2` missing cells (either omitted from the cell list or `voltage is None`), each missing cell adds 1 to `weak_count`. If `> 2` missing cells, the reading is `INVALID_READING` and falls back to the previous valid quarter. | Final |
