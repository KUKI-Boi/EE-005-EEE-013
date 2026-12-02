"""Member 1: Command-file ingestion and quarterly reading validation (BR-04)."""

from __future__ import annotations

from typing import Sequence

from .models import QuarterlyReading


def count_missing_cells(reading: QuarterlyReading, expected_cell_count: int) -> int:
    """Count missing cells in a quarterly reading (BR-04)."""
    present_valid = sum(1 for cell in reading.cells if cell.voltage is not None)
    return max(0, expected_cell_count - present_valid)


def select_latest_valid_reading(
    readings: Sequence[QuarterlyReading],
    expected_cell_count: int,
) -> tuple[QuarterlyReading, bool]:
    """Return (latest_valid_reading, latest_was_invalid).

    BR-04:
    - <= 2 missing cells: valid (missing cells count as WEAK_CELL).
    - > 2 missing cells: INVALID_READING, fall back to previous quarter's valid reading.
    """
    if not readings:
        raise ValueError("No quarterly readings available for bank.")

    ordered = sorted(readings, key=lambda r: r.reading_date, reverse=True)
    latest = ordered[0]
    latest_invalid = count_missing_cells(latest, expected_cell_count) > 2

    for candidate in ordered:
        if count_missing_cells(candidate, expected_cell_count) <= 2:
            return candidate, latest_invalid

    raise ValueError(f"All readings for bank {latest.bank_id} are INVALID_READING.")
