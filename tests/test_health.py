"""Starter unit tests for Member 1 (ingestion & health)."""

from datetime import date

from battery_planner.health import compute_discharge_capacity_percent, correct_specific_gravity
from battery_planner.ingestion import select_latest_valid_reading
from battery_planner.models import CellReading, DischargeTest, QuarterlyReading


def test_sg_correction_at_27c_and_above():
    assert correct_specific_gravity(1.180, 27.0) == 1.180
    assert abs(correct_specific_gravity(1.173, 37.0) - 1.180) < 1e-9


def test_discharge_capacity_below_20c():
    test = DischargeTest(bank_id="B1", test_date=date(2026, 1, 15), ah_delivered=240.0, electrolyte_temp_c=15.0)
    assert compute_discharge_capacity_percent(test, rated_ah=300.0) == 85.0


def test_invalid_reading_fallback():
    q1 = QuarterlyReading(
        bank_id="B1",
        quarter="2026-Q1",
        reading_date=date(2026, 3, 31),
        string_voltage=123.75,
        float_current_ma=300.0,
        temperature_c=27.0,
        cells=[CellReading(i, 2.25) for i in range(1, 56)],
    )
    q2_invalid = QuarterlyReading(
        bank_id="B1",
        quarter="2026-Q2",
        reading_date=date(2026, 6, 30),
        string_voltage=123.75,
        float_current_ma=300.0,
        temperature_c=27.0,
        cells=[CellReading(i, 2.25) for i in range(1, 53)],  # 3 missing -> INVALID_READING
    )
    chosen, latest_invalid = select_latest_valid_reading([q1, q2_invalid], expected_cell_count=55)
    assert latest_invalid is True
    assert chosen.quarter == "2026-Q1"
