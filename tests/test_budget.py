"""Starter unit tests for Member 3 (costing & budget allocation)."""

from datetime import date

from battery_planner.budget import allocate_budget, compute_replacement_cost
from battery_planner.models import BankEvaluation, BankType, BatteryBank, RiskClass


def test_exact_age_6_years_gets_full_bank_cost():
    bank = BatteryBank("B1", "S1", 110, 55, 300.0, BankType.FLOODED, date(2020, 1, 1), 1.0)
    cost_age_5 = compute_replacement_cost(bank, faulty_count=2, age_years=5.9)
    cost_age_6 = compute_replacement_cost(bank, faulty_count=2, age_years=6.0)
    assert cost_age_5 == (2800.0 * 2) + 2000.0
    assert cost_age_6 == (55 * 2800.0) * 1.06


def test_budget_skips_unaffordable_replace_now_for_cheaper_replace_plan():
    now_expensive = BankEvaluation("B_NOW", "S1", 0, 3, 0, 50.0, RiskClass.REPLACE_NOW, 80.0, False, False, 500000.0, date(2018, 1, 1))
    plan_cheap = BankEvaluation("B_PLAN", "S2", 0, 1, 0, 75.0, RiskClass.REPLACE_PLAN, 40.0, False, False, 50000.0, date(2019, 1, 1))
    result = allocate_budget([now_expensive, plan_cheap], total_budget=100000.0)
    assert [b.bank_id for b in result.funded_main] == ["B_PLAN"]
    assert [b.bank_id for b in result.carry_forward] == ["B_NOW"]
