"""Unit tests for Member 1 (command-file parsing and input validation)."""

from datetime import date

from battery_planner.ingestion import ValidationError, parse_command_lines
from battery_planner.models import BankType


def _assert_raises_validation(lines: list[str], expected_substring: str) -> None:
    try:
        parse_command_lines(lines)
    except ValidationError as exc:
        assert expected_substring in str(exc), f"Expected {expected_substring!r} in {str(exc)!r}"
        return
    raise AssertionError(f"Expected ValidationError containing {expected_substring!r}")


def test_parse_valid_command_lines():
    lines = [
        "# Sample command file",
        "",
        "REGISTER_SUBSTATION SS01 220 YES",
        "REGISTER_BANK B01 SS01 110 3 300 FLOODED 2020-05-01 1.0",
        "ADD_READING B01 2026-Q4 2026-12-01 6.75 300 27.0 1:2.25:1.200 2:2.35:1.175 3:NA:NA",
        "ADD_DISCHARGE_TEST B01 2026-06-01 255 18.0",
        "SET_BUDGET 1500000",
        "EVALUATE 2026-12-15",
    ]
    ds = parse_command_lines(lines)
    assert ds.substations["SS01"].voltage_class_kv == 220
    assert ds.substations["SS01"].has_redundant_bank is True
    assert ds.banks["B01"].bank_type == BankType.FLOODED
    assert len(ds.readings_by_bank["B01"]) == 1
    assert ds.readings_by_bank["B01"][0].cells[2].voltage is None
    assert ds.discharge_tests_by_bank["B01"][0].ah_delivered == 255.0
    assert ds.budget == 1500000.0
    assert ds.eval_date == date(2026, 12, 15)


def test_validation_rejects_bad_substation_and_bank():
    _assert_raises_validation(
        ["REGISTER_SUBSTATION SS01 33 YES"],
        "Unsupported voltage class 33 kV",
    )
    _assert_raises_validation(
        ["REGISTER_BANK B01 SS_MISSING 110 55 300 FLOODED 2020-01-01 1.0"],
        "Unknown substation ID",
    )
    _assert_raises_validation(
        [
            "REGISTER_SUBSTATION SS01 132 NO",
            "REGISTER_BANK B01 SS01 440 55 300 FLOODED 2020-01-01 1.0",
        ],
        "Unsupported nominal voltage 440 V",
    )


def test_validation_rejects_duplicate_or_out_of_range_cells():
    base = [
        "REGISTER_SUBSTATION SS01 66 NO",
        "REGISTER_BANK B01 SS01 110 2 300 VRLA 2021-01-01 0.8",
    ]
    _assert_raises_validation(
        base + ["ADD_READING B01 2026-Q4 2026-12-01 4.54 240 25.0 1:2.27 1:2.27"],
        "Duplicate cell number 1",
    )
    _assert_raises_validation(
        base + ["ADD_READING B01 2026-Q4 2026-12-01 4.54 240 25.0 3:2.27"],
        "Cell number 3 out of range 1..2",
    )


def test_validation_rejects_negative_budget_and_unknown_command():
    _assert_raises_validation(["SET_BUDGET -100"], "budget cannot be negative")
    _assert_raises_validation(["BAD_CMD 123"], "Unknown command")
