"""Member 3: Replacement costing and budget allocation (BR-09, BR-10)."""

from __future__ import annotations

from typing import Sequence

from .models import (
    BankEvaluation,
    BankType,
    BatteryBank,
    BudgetAllocationResult,
    RiskClass,
)


def per_cell_rate(bank: BatteryBank) -> float:
    """Return per-cell replacement rate in INR (BR-09)."""
    base = 2800.0 if bank.rated_ah <= 300.0 else 4200.0
    return base * 1.3 if bank.bank_type == BankType.VRLA else base


def compute_replacement_cost(
    bank: BatteryBank,
    faulty_count: int,
    age_years: float,
) -> float:
    """Compute cell-only vs. full-bank replacement cost (BR-09)."""
    rate = per_cell_rate(bank)
    if faulty_count <= 2 and age_years < 6.0:
        return (rate * faulty_count) + 2000.0
    return (bank.cell_count * rate) * 1.06


def allocate_budget(
    evaluations: Sequence[BankEvaluation],
    total_budget: float,
) -> BudgetAllocationResult:
    """Allocate 85% main pool and 15% emergency reserve (BR-10)."""
    main_pool = 0.85 * total_budget
    reserve_pool = 0.15 * total_budget
    main_remaining = main_pool
    reserve_remaining = reserve_pool

    charger_fault_list = [e for e in evaluations if e.charger_fault]
    eligible = [
        e for e in evaluations if not e.charger_fault and e.risk_class != RiskClass.MONITOR
    ]

    def sort_key(e: BankEvaluation) -> tuple[float, object]:
        return (-e.priority_score, e.install_date)

    replace_now = sorted(
        [e for e in eligible if e.risk_class == RiskClass.REPLACE_NOW],
        key=sort_key,
    )
    replace_plan = sorted(
        [e for e in eligible if e.risk_class == RiskClass.REPLACE_PLAN],
        key=sort_key,
    )

    funded_main: list[BankEvaluation] = []
    funded_reserve: list[BankEvaluation] = []
    carry_forward: list[BankEvaluation] = []

    for bank_eval in replace_now:
        if bank_eval.replacement_cost <= main_remaining:
            funded_main.append(bank_eval)
            main_remaining -= bank_eval.replacement_cost
        elif bank_eval.replacement_cost <= reserve_remaining:
            funded_reserve.append(bank_eval)
            reserve_remaining -= bank_eval.replacement_cost
        else:
            carry_forward.append(bank_eval)

    for bank_eval in replace_plan:
        if bank_eval.replacement_cost <= main_remaining:
            funded_main.append(bank_eval)
            main_remaining -= bank_eval.replacement_cost
        else:
            carry_forward.append(bank_eval)

    return BudgetAllocationResult(
        total_budget=total_budget,
        main_pool_budget=main_pool,
        reserve_budget=reserve_pool,
        funded_main=funded_main,
        funded_reserve=funded_reserve,
        carry_forward=carry_forward,
        charger_fault_list=charger_fault_list,
        main_remaining=main_remaining,
        reserve_remaining=reserve_remaining,
    )
