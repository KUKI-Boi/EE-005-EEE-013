"""Starter unit tests for Member 2 (classification & scoring)."""

from datetime import date

from battery_planner.classifier import classify_risk, is_charger_fault, is_string_voltage_nc
from battery_planner.models import (
    BankHealthMetrics,
    BankType,
    BatteryBank,
    RiskClass,
    SohSource,
)


def _sample_bank() -> BatteryBank:
    return BatteryBank(
        bank_id="B1",
        substation_id="S1",
        nominal_voltage=110,
        cell_count=55,
        rated_ah=300.0,
        bank_type=BankType.FLOODED,
        install_date=date(2020, 1, 1),
        expected_float_ma_per_ah=1.0,
    )


def test_soh_boundary_60_and_80_are_replace_plan():
    bank = _sample_bank()
    for soh in (60.0, 80.0):
        metrics = BankHealthMetrics("B1", "2026-Q1", False, 0, 0, 0, 0.01, soh, SohSource.DISCHARGE_TEST, 123.75, 300.0)
        assert classify_risk(bank, metrics, age_years=6.0) == RiskClass.REPLACE_PLAN


def test_string_voltage_nc_and_charger_fault():
    bank = _sample_bank()  # expected string V = 55 * 2.25 = 123.75 V
    assert is_string_voltage_nc(bank, 120.0) is True
    assert is_string_voltage_nc(bank, 123.75) is False
    assert is_charger_fault(bank, 601.0) is True
    assert is_charger_fault(bank, 600.0) is False
