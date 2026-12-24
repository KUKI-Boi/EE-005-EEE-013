"""Member 1: Battery health analysis (BR-01, BR-03, BR-04, BR-06)."""

from __future__ import annotations

import calendar
from datetime import date
from typing import Literal

from .ingestion import count_missing_cells
from .models import (
    BankHealthMetrics,
    BankType,
    BatteryBank,
    CellReading,
    DischargeTest,
    QuarterlyReading,
    SohSource,
)

CellStatus = Literal["NORMAL", "WEAK", "FAULTY"]
_SEVERITY_ORDER: dict[CellStatus, int] = {"NORMAL": 0, "WEAK": 1, "FAULTY": 2}


def reference_cell_voltage(bank_type: BankType) -> float:
    """Return nominal float voltage per cell (BR-01)."""
    return 2.25 if bank_type == BankType.FLOODED else 2.27


def correct_specific_gravity(raw_sg: float, temp_c: float) -> float:
    """Correct FLOODED specific gravity to 27 °C (BR-03)."""
    return round(raw_sg + 0.0007 * (temp_c - 27.0), 6)


def classify_cell_voltage(voltage: float, bank_type: BankType) -> CellStatus:
    """Classify a single cell's float voltage deviation (BR-01).

    Exact 0.05 V -> NORMAL; exact 0.10 V -> WEAK.
    """
    v_ref = reference_cell_voltage(bank_type)
    dev = round(abs(voltage - v_ref), 6)
    if dev > 0.10:
        return "FAULTY"
    if dev > 0.05:
        return "WEAK"
    return "NORMAL"


def classify_cell_sg(raw_sg: float, temp_c: float) -> tuple[CellStatus, bool]:
    """Classify a FLOODED cell's temperature-corrected SG (BR-03).

    Returns (status, is_low_sg). Exact 1.180 -> NORMAL.
    """
    sg_corr = correct_specific_gravity(raw_sg, temp_c)
    if sg_corr < 1.150:
        return "FAULTY", True
    if sg_corr < 1.180:
        return "WEAK", True
    return "NORMAL", False


def _worst_status(a: CellStatus, b: CellStatus) -> CellStatus:
    return a if _SEVERITY_ORDER[a] >= _SEVERITY_ORDER[b] else b


def whole_years_between(start: date, end: date) -> int:
    """Return completed whole calendar years between start and end."""
    if end <= start:
        return 0
    years = end.year - start.year
    if (end.month, end.day) < (start.month, start.day):
        years -= 1
    return max(0, years)


def _subtract_months(ref_date: date, months: int) -> date:
    total_months = (ref_date.year * 12 + (ref_date.month - 1)) - months
    year, month_zero = divmod(total_months, 12)
    month = month_zero + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(ref_date.day, last_day))


def is_within_15_months(test_date: date, eval_date: date) -> bool:
    """Return True if test_date is within 15 months of eval_date (inclusive)."""
    cutoff = _subtract_months(eval_date, 15)
    return cutoff <= test_date <= eval_date


def compute_discharge_capacity_percent(
    test: DischargeTest,
    rated_ah: float,
) -> float:
    """Compute temperature-adjusted discharge capacity % (BR-06)."""
    base_pct = (test.ah_delivered / rated_ah) * 100.0
    temp_bonus = max(0.0, 20.0 - test.electrolyte_temp_c) * 1.0
    return base_pct + temp_bonus


def compute_float_voltage_spread(reading: QuarterlyReading) -> float:
    """Compute max(V_cell) - min(V_cell) across present cell voltages."""
    voltages = [c.voltage for c in reading.cells if c.voltage is not None]
    if not voltages:
        return 0.0
    return round(max(voltages) - min(voltages), 6)


def _evaluate_cell(
    cell: CellReading,
    bank_type: BankType,
    temperature_c: float,
) -> tuple[CellStatus, bool]:
    if cell.voltage is None:
        return "WEAK", False

    status = classify_cell_voltage(cell.voltage, bank_type)
    is_low_sg = False

    if bank_type == BankType.FLOODED and cell.sg is not None:
        sg_status, is_low_sg = classify_cell_sg(cell.sg, temperature_c)
        status = _worst_status(status, sg_status)

    return status, is_low_sg


def evaluate_bank_health(
    bank: BatteryBank,
    reading: QuarterlyReading,
    latest_discharge: DischargeTest | None,
    eval_date: date,
    is_invalid_latest_reading: bool = False,
) -> BankHealthMetrics:
    """Evaluate bank cell flags, SG low count, float spread, and SoH % (BR-01, BR-03, BR-04, BR-06)."""
    weak_count = 0
    faulty_count = 0
    low_sg_count = 0

    present_voltages = 0
    for cell in reading.cells:
        if cell.voltage is not None:
            present_voltages += 1
        status, is_low_sg = _evaluate_cell(cell, bank.bank_type, reading.temperature_c)
        if status == "FAULTY":
            faulty_count += 1
        elif status == "WEAK":
            weak_count += 1
        if is_low_sg:
            low_sg_count += 1

    # Omitted cells (expected_cell_count - present_voltages) beyond explicit None cells
    explicit_none = sum(1 for c in reading.cells if c.voltage is None)
    omitted_cells = max(0, count_missing_cells(reading, bank.cell_count) - explicit_none)
    weak_count += omitted_cells

    if latest_discharge is not None and is_within_15_months(latest_discharge.test_date, eval_date):
        soh_percent = round(compute_discharge_capacity_percent(latest_discharge, bank.rated_ah), 2)
        soh_source = SohSource.DISCHARGE_TEST
    else:
        age_years = whole_years_between(bank.install_date, eval_date)
        soh_percent = max(0.0, 100.0 - 4.0 * age_years - 5.0 * faulty_count)
        soh_source = SohSource.ESTIMATED

    return BankHealthMetrics(
        bank_id=bank.bank_id,
        valid_quarter=reading.quarter,
        is_invalid_latest_reading=is_invalid_latest_reading,
        weak_count=weak_count,
        faulty_count=faulty_count,
        low_sg_count=low_sg_count,
        float_voltage_spread=compute_float_voltage_spread(reading),
        soh_percent=soh_percent,
        soh_source=soh_source,
        measured_string_voltage=reading.string_voltage,
        measured_float_current_ma=reading.float_current_ma,
    )
