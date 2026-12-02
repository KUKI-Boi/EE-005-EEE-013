"""Shared domain models and enumerations for EEE-013."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Optional


class BankType(str, Enum):
    FLOODED = "FLOODED"
    VRLA = "VRLA"


class RiskClass(str, Enum):
    REPLACE_NOW = "REPLACE_NOW"
    REPLACE_PLAN = "REPLACE_PLAN"
    MONITOR = "MONITOR"


class SohSource(str, Enum):
    DISCHARGE_TEST = "DISCHARGE_TEST"
    ESTIMATED = "ESTIMATED"


@dataclass(frozen=True)
class Substation:
    substation_id: str
    voltage_class_kv: int  # 220, 132, or 66
    has_redundant_bank: bool


@dataclass(frozen=True)
class BatteryBank:
    bank_id: str
    substation_id: str
    nominal_voltage: int  # 110 or 220
    cell_count: int
    rated_ah: float
    bank_type: BankType
    install_date: date
    expected_float_ma_per_ah: float


@dataclass(frozen=True)
class CellReading:
    cell_number: int
    voltage: Optional[float]
    sg: Optional[float] = None


@dataclass(frozen=True)
class QuarterlyReading:
    bank_id: str
    quarter: str
    reading_date: date
    string_voltage: float
    float_current_ma: float
    temperature_c: float
    cells: list[CellReading] = field(default_factory=list)


@dataclass(frozen=True)
class DischargeTest:
    bank_id: str
    test_date: date
    ah_delivered: float
    electrolyte_temp_c: float


@dataclass(frozen=True)
class BankHealthMetrics:
    bank_id: str
    valid_quarter: str
    is_invalid_latest_reading: bool
    weak_count: int
    faulty_count: int
    low_sg_count: int
    float_voltage_spread: float
    soh_percent: float
    soh_source: SohSource
    measured_string_voltage: float
    measured_float_current_ma: float


@dataclass(frozen=True)
class BankEvaluation:
    bank_id: str
    substation_id: str
    weak_count: int
    faulty_count: int
    low_sg_count: int
    soh_percent: float
    risk_class: RiskClass
    priority_score: float
    charger_fault: bool
    string_voltage_nc: bool
    replacement_cost: float
    install_date: date


@dataclass(frozen=True)
class BudgetAllocationResult:
    total_budget: float
    main_pool_budget: float
    reserve_budget: float
    funded_main: list[BankEvaluation]
    funded_reserve: list[BankEvaluation]
    carry_forward: list[BankEvaluation]
    charger_fault_list: list[BankEvaluation]
    main_remaining: float
    reserve_remaining: float
