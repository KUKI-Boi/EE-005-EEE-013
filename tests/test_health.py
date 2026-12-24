"""Unit tests for Member 1 (ingestion & health: BR-01, BR-03, BR-04, BR-06)."""

from datetime import date

from battery_planner.health import (
    classify_cell_sg,
    classify_cell_voltage,
    compute_discharge_capacity_percent,
    compute_float_voltage_spread,
    correct_specific_gravity,
    evaluate_bank_health,
    is_within_15_months,
    whole_years_between,
)
from battery_planner.ingestion import select_latest_valid_reading
from battery_planner.models import (
    BankType,
    BatteryBank,
    CellReading,
    DischargeTest,
    QuarterlyReading,
    SohSource,
)


def _flooded_bank(cell_count: int = 5, install_date: date = date(2020, 1, 1)) -> BatteryBank:
    return BatteryBank(
        bank_id="B1",
        substation_id="S1",
        nominal_voltage=110,
        cell_count=cell_count,
        rated_ah=300.0,
        bank_type=BankType.FLOODED,
        install_date=install_date,
        expected_float_ma_per_ah=1.0,
    )


def test_br01_cell_voltage_exact_boundaries():
    # FLOODED reference is 2.25 V
    assert classify_cell_voltage(2.30, BankType.FLOODED) == "NORMAL"  # +0.05 exact
    assert classify_cell_voltage(2.20, BankType.FLOODED) == "NORMAL"  # -0.05 exact
    assert classify_cell_voltage(2.35, BankType.FLOODED) == "WEAK"    # +0.10 exact
    assert classify_cell_voltage(2.15, BankType.FLOODED) == "WEAK"    # -0.10 exact
    assert classify_cell_voltage(2.36, BankType.FLOODED) == "FAULTY"  # > +0.10

    # VRLA reference is 2.27 V
    assert classify_cell_voltage(2.32, BankType.VRLA) == "NORMAL"     # +0.05 exact
    assert classify_cell_voltage(2.37, BankType.VRLA) == "WEAK"       # +0.10 exact
    assert classify_cell_voltage(2.16, BankType.VRLA) == "FAULTY"     # -0.11


def test_br03_sg_correction_and_exact_1180_boundary():
    assert correct_specific_gravity(1.180, 27.0) == 1.180
    assert correct_specific_gravity(1.173, 37.0) == 1.180
    assert correct_specific_gravity(1.187, 17.0) == 1.180

    assert classify_cell_sg(1.180, 27.0) == ("NORMAL", False)
    assert classify_cell_sg(1.179, 27.0) == ("WEAK", True)
    assert classify_cell_sg(1.150, 27.0) == ("WEAK", True)
    assert classify_cell_sg(1.149, 27.0) == ("FAULTY", True)


def test_br03_vrla_skips_sg_even_if_present():
    bank = BatteryBank("B2", "S1", 110, 3, 300.0, BankType.VRLA, date(2022, 1, 1), 1.0)
    reading = QuarterlyReading(
        bank_id="B2",
        quarter="2026-Q4",
        reading_date=date(2026, 12, 1),
        string_voltage=6.81,
        float_current_ma=300.0,
        temperature_c=27.0,
        cells=[
            CellReading(1, 2.27, sg=1.100),  # ignored for VRLA
            CellReading(2, 2.27, sg=None),
            CellReading(3, 2.27, sg=None),
        ],
    )
    metrics = evaluate_bank_health(bank, reading, latest_discharge=None, eval_date=date(2026, 12, 1))
    assert metrics.weak_count == 0
    assert metrics.faulty_count == 0
    assert metrics.low_sg_count == 0


def test_br04_missing_cells_up_to_2_count_as_weak_and_over_2_fallback():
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
        cells=[CellReading(i, 2.25) for i in range(1, 53)],  # 3 missing
    )
    chosen, latest_invalid = select_latest_valid_reading([q1, q2_invalid], expected_cell_count=55)
    assert latest_invalid is True
    assert chosen.quarter == "2026-Q1"

    # Exactly 2 missing cells -> valid, adds 2 to weak_count
    bank = _flooded_bank(cell_count=5)
    q_two_missing = QuarterlyReading(
        bank_id="B1",
        quarter="2026-Q4",
        reading_date=date(2026, 12, 1),
        string_voltage=11.25,
        float_current_ma=300.0,
        temperature_c=27.0,
        cells=[
            CellReading(1, 2.25, 1.200),
            CellReading(2, 2.25, 1.200),
            CellReading(3, None, None),
        ],  # 1 explicit None + 2 omitted? Wait: 3 present entries, 2 with voltage -> 3 missing!
    )
    q_valid_two_missing = QuarterlyReading(
        bank_id="B1",
        quarter="2026-Q4",
        reading_date=date(2026, 12, 1),
        string_voltage=11.25,
        float_current_ma=300.0,
        temperature_c=27.0,
        cells=[
            CellReading(1, 2.25, 1.200),
            CellReading(2, 2.25, 1.200),
            CellReading(3, 2.25, 1.200),
            CellReading(4, None, None),
        ],  # 3 present voltages -> 2 missing out of 5
    )
    assert q_two_missing.cells[2].voltage is None
    metrics = evaluate_bank_health(bank, q_valid_two_missing, latest_discharge=None, eval_date=date(2026, 12, 1))
    assert metrics.weak_count == 2
    assert metrics.faulty_count == 0


def test_br06_discharge_capacity_and_15_month_soh_boundary():
    eval_date = date(2026, 12, 1)
    # Exactly 15 months before 2026-12-01 is 2025-09-01
    assert is_within_15_months(date(2025, 9, 1), eval_date) is True
    assert is_within_15_months(date(2025, 8, 31), eval_date) is False

    test_15m = DischargeTest(bank_id="B1", test_date=date(2025, 9, 1), ah_delivered=240.0, electrolyte_temp_c=15.0)
    assert compute_discharge_capacity_percent(test_15m, rated_ah=300.0) == 85.0

    bank = _flooded_bank(cell_count=4, install_date=date(2020, 1, 1))
    reading = QuarterlyReading(
        bank_id="B1",
        quarter="2026-Q4",
        reading_date=eval_date,
        string_voltage=9.0,
        float_current_ma=300.0,
        temperature_c=27.0,
        cells=[CellReading(i, 2.25, 1.200) for i in range(1, 5)],
    )
    m_test = evaluate_bank_health(bank, reading, test_15m, eval_date)
    assert m_test.soh_source == SohSource.DISCHARGE_TEST
    assert m_test.soh_percent == 85.0

    # Stale test (15 months + 1 day) -> estimated SoH = 100 - 4*6 - 5*0 = 76.0
    stale_test = DischargeTest(bank_id="B1", test_date=date(2025, 8, 31), ah_delivered=240.0, electrolyte_temp_c=15.0)
    m_est = evaluate_bank_health(bank, reading, stale_test, eval_date)
    assert m_est.soh_source == SohSource.ESTIMATED
    assert m_est.soh_percent == 76.0


def test_estimated_soh_floor_at_zero_and_float_spread():
    bank = _flooded_bank(cell_count=3, install_date=date(1995, 1, 1))
    reading = QuarterlyReading(
        bank_id="B1",
        quarter="2026-Q4",
        reading_date=date(2026, 12, 1),
        string_voltage=6.75,
        float_current_ma=300.0,
        temperature_c=27.0,
        cells=[
            CellReading(1, 2.10, 1.140),  # faulty on both V and SG -> counts once
            CellReading(2, 2.35, 1.200),  # weak on V (0.10 exact)
            CellReading(3, 2.25, 1.175),  # weak on SG
        ],
    )
    assert whole_years_between(date(1995, 1, 1), date(2026, 12, 1)) == 31
    assert compute_float_voltage_spread(reading) == 0.25

    metrics = evaluate_bank_health(bank, reading, latest_discharge=None, eval_date=date(2026, 12, 1))
    assert metrics.faulty_count == 1
    assert metrics.weak_count == 2
    assert metrics.low_sg_count == 2
    assert metrics.soh_percent == 0.0
    assert metrics.float_voltage_spread == 0.25
