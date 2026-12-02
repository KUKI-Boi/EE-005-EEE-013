"""Member 1: Battery health analysis (BR-01, BR-03, BR-06)."""

from __future__ import annotations

from datetime import date

from .models import BankType, BatteryBank, DischargeTest, QuarterlyReading


def reference_cell_voltage(bank_type: BankType) -> float:
    """Return nominal float voltage per cell (BR-01)."""
    return 2.25 if bank_type == BankType.FLOODED else 2.27


def correct_specific_gravity(raw_sg: float, temp_c: float) -> float:
    """Correct FLOODED specific gravity to 27 °C (BR-03)."""
    return raw_sg + 0.0007 * (temp_c - 27.0)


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
    return max(voltages) - min(voltages)


def evaluate_bank_health(
    bank: BatteryBank,
    reading: QuarterlyReading,
    latest_discharge: DischargeTest | None,
    eval_date: date,
) -> dict[str, float | int]:
    """Placeholder entrypoint for Member 1's full bank health evaluation."""
    raise NotImplementedError("Member 1: implement full cell/SG/SoH evaluation per BR-01, BR-03, BR-04, BR-06.")
