"""Member 2: Bank classification, fault checks, and priority scoring (BR-02, BR-05, BR-07, BR-08)."""

from __future__ import annotations

from .health import reference_cell_voltage
from .models import BankHealthMetrics, BatteryBank, RiskClass, Substation


def is_charger_fault(bank: BatteryBank, measured_float_current_ma: float) -> bool:
    """Return True if float current > 2x expected (BR-05)."""
    expected_ma = bank.expected_float_ma_per_ah * bank.rated_ah
    return measured_float_current_ma > 2.0 * expected_ma


def is_string_voltage_nc(bank: BatteryBank, measured_string_voltage: float) -> bool:
    """Return True if string voltage is outside ±2% of cell_count * V_ref (BR-02)."""
    expected = bank.cell_count * reference_cell_voltage(bank.bank_type)
    return measured_string_voltage < 0.98 * expected or measured_string_voltage > 1.02 * expected


def classify_risk(
    bank: BatteryBank,
    metrics: BankHealthMetrics,
    age_years: float,
) -> RiskClass:
    """Classify bank into REPLACE_NOW, REPLACE_PLAN, or MONITOR (BR-07)."""
    if metrics.soh_percent < 60.0 or metrics.faulty_count >= 3:
        return RiskClass.REPLACE_NOW

    weak_threshold = 0.10 * bank.cell_count
    if (
        60.0 <= metrics.soh_percent <= 80.0
        or metrics.faulty_count in (1, 2)
        or metrics.weak_count >= weak_threshold
    ):
        return RiskClass.REPLACE_PLAN

    if age_years > 12.0:
        return RiskClass.REPLACE_PLAN

    return RiskClass.MONITOR


def compute_priority_score(
    substation: Substation,
    metrics: BankHealthMetrics,
) -> float:
    """Compute replacement priority score (BR-08)."""
    voltage_bonus_map = {220: 30.0, 132: 15.0, 66: 0.0}
    voltage_bonus = voltage_bonus_map.get(substation.voltage_class_kv, 0.0)
    redundancy_bonus = 0.0 if substation.has_redundant_bank else 10.0
    return (
        (100.0 - metrics.soh_percent)
        + voltage_bonus
        + (5.0 * metrics.faulty_count)
        + redundancy_bonus
    )
