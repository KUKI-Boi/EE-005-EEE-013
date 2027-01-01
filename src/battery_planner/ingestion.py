"""Member 1: Command-file ingestion, input validation, and reading fallback (BR-04)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Sequence

from .models import (
    BankType,
    BatteryBank,
    CellReading,
    DischargeTest,
    QuarterlyReading,
    Substation,
)


class ValidationError(ValueError):
    """Raised when command-file input violates domain or schema constraints."""


@dataclass
class ParsedDataset:
    substations: dict[str, Substation] = field(default_factory=dict)
    banks: dict[str, BatteryBank] = field(default_factory=dict)
    readings_by_bank: dict[str, list[QuarterlyReading]] = field(default_factory=dict)
    discharge_tests_by_bank: dict[str, list[DischargeTest]] = field(default_factory=dict)
    budget: float | None = None
    eval_date: date | None = None


def _parse_bool(raw: str, field_name: str) -> bool:
    val = raw.strip().upper()
    if val in {"YES", "Y", "TRUE", "1"}:
        return True
    if val in {"NO", "N", "FALSE", "0"}:
        return False
    raise ValidationError(f"Invalid boolean for {field_name}: {raw!r}")


def _parse_date(raw: str, field_name: str) -> date:
    try:
        return date.fromisoformat(raw.strip())
    except ValueError as exc:
        raise ValidationError(f"Invalid ISO date for {field_name}: {raw!r}") from exc


def _parse_float(raw: str, field_name: str) -> float:
    try:
        return float(raw.strip())
    except ValueError as exc:
        raise ValidationError(f"Invalid number for {field_name}: {raw!r}") from exc


def _parse_int(raw: str, field_name: str) -> int:
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ValidationError(f"Invalid integer for {field_name}: {raw!r}") from exc


def _parse_cell_token(token: str, expected_cell_count: int) -> CellReading:
    """Parse `<cell_no>:<voltage>[:<sg>]` where `NA` or empty means missing."""
    parts = token.split(":")
    if len(parts) not in (2, 3):
        raise ValidationError(f"Invalid cell token {token!r}; expected cell:voltage[:sg]")

    cell_no = _parse_int(parts[0], "cell_number")
    if cell_no < 1 or cell_no > expected_cell_count:
        raise ValidationError(
            f"Cell number {cell_no} out of range 1..{expected_cell_count}"
        )

    v_raw = parts[1].strip().upper()
    voltage = None if v_raw in {"", "NA", "NONE", "NULL"} else _parse_float(v_raw, "cell_voltage")
    if voltage is not None and voltage <= 0:
        raise ValidationError(f"Cell {cell_no} voltage must be positive, got {voltage}")

    sg: float | None = None
    if len(parts) == 3:
        sg_raw = parts[2].strip().upper()
        if sg_raw not in {"", "NA", "NONE", "NULL"}:
            sg = _parse_float(sg_raw, "cell_sg")
            if sg <= 0:
                raise ValidationError(f"Cell {cell_no} SG must be positive, got {sg}")

    return CellReading(cell_number=cell_no, voltage=voltage, sg=sg)


def parse_command_lines(lines: Sequence[str]) -> ParsedDataset:
    """Parse and validate command lines into a structured ParsedDataset."""
    dataset = ParsedDataset()

    for line_no, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        parts = stripped.split()
        cmd = parts[0].upper()
        args = parts[1:]

        try:
            if cmd == "REGISTER_SUBSTATION":
                if len(args) != 3:
                    raise ValidationError("Expected: REGISTER_SUBSTATION <id> <kv> <redundant>")
                sub_id = args[0]
                if sub_id in dataset.substations:
                    raise ValidationError(f"Duplicate substation ID: {sub_id}")
                kv = _parse_int(args[1], "voltage_class_kv")
                if kv not in (220, 132, 66):
                    raise ValidationError(f"Unsupported voltage class {kv} kV (expected 220/132/66)")
                redundant = _parse_bool(args[2], "has_redundant_bank")
                dataset.substations[sub_id] = Substation(sub_id, kv, redundant)

            elif cmd == "REGISTER_BANK":
                if len(args) != 8:
                    raise ValidationError(
                        "Expected: REGISTER_BANK <bank_id> <sub_id> <nom_v> <cells> <ah> <type> <install_date> <ma_per_ah>"
                    )
                bank_id, sub_id = args[0], args[1]
                if bank_id in dataset.banks:
                    raise ValidationError(f"Duplicate bank ID: {bank_id}")
                if sub_id not in dataset.substations:
                    raise ValidationError(f"Unknown substation ID {sub_id!r} for bank {bank_id}")
                nom_v = _parse_int(args[2], "nominal_voltage")
                if nom_v not in (110, 220):
                    raise ValidationError(f"Unsupported nominal voltage {nom_v} V (expected 110/220)")
                cells = _parse_int(args[3], "cell_count")
                if cells <= 0:
                    raise ValidationError(f"cell_count must be > 0, got {cells}")
                rated_ah = _parse_float(args[4], "rated_ah")
                if rated_ah <= 0:
                    raise ValidationError(f"rated_ah must be > 0, got {rated_ah}")
                try:
                    bank_type = BankType(args[5].upper())
                except ValueError as exc:
                    raise ValidationError(f"Invalid bank type {args[5]!r}; expected FLOODED or VRLA") from exc
                install_dt = _parse_date(args[6], "install_date")
                ma_per_ah = _parse_float(args[7], "expected_float_ma_per_ah")
                if ma_per_ah <= 0:
                    raise ValidationError(f"expected_float_ma_per_ah must be > 0, got {ma_per_ah}")

                dataset.banks[bank_id] = BatteryBank(
                    bank_id=bank_id,
                    substation_id=sub_id,
                    nominal_voltage=nom_v,
                    cell_count=cells,
                    rated_ah=rated_ah,
                    bank_type=bank_type,
                    install_date=install_dt,
                    expected_float_ma_per_ah=ma_per_ah,
                )

            elif cmd == "ADD_READING":
                if len(args) < 6:
                    raise ValidationError(
                        "Expected: ADD_READING <bank_id> <quarter> <date> <string_v> <float_ma> <temp_c> [cell_tokens...]"
                    )
                bank_id, quarter = args[0], args[1]
                bank = dataset.banks.get(bank_id)
                if bank is None:
                    raise ValidationError(f"Unknown bank ID {bank_id!r} in ADD_READING")
                r_date = _parse_date(args[2], "reading_date")
                string_v = _parse_float(args[3], "string_voltage")
                if string_v <= 0:
                    raise ValidationError(f"string_voltage must be > 0, got {string_v}")
                float_ma = _parse_float(args[4], "float_current_ma")
                if float_ma < 0:
                    raise ValidationError(f"float_current_ma cannot be negative, got {float_ma}")
                temp_c = _parse_float(args[5], "temperature_c")

                seen_cells: set[int] = set()
                cell_readings: list[CellReading] = []
                for token in args[6:]:
                    cell = _parse_cell_token(token, bank.cell_count)
                    if cell.cell_number in seen_cells:
                        raise ValidationError(f"Duplicate cell number {cell.cell_number} in reading")
                    seen_cells.add(cell.cell_number)
                    cell_readings.append(cell)

                dataset.readings_by_bank.setdefault(bank_id, []).append(
                    QuarterlyReading(
                        bank_id=bank_id,
                        quarter=quarter,
                        reading_date=r_date,
                        string_voltage=string_v,
                        float_current_ma=float_ma,
                        temperature_c=temp_c,
                        cells=cell_readings,
                    )
                )

            elif cmd == "ADD_DISCHARGE_TEST":
                if len(args) != 4:
                    raise ValidationError(
                        "Expected: ADD_DISCHARGE_TEST <bank_id> <test_date> <ah_delivered> <electrolyte_temp_c>"
                    )
                bank_id = args[0]
                if bank_id not in dataset.banks:
                    raise ValidationError(f"Unknown bank ID {bank_id!r} in ADD_DISCHARGE_TEST")
                t_date = _parse_date(args[1], "test_date")
                ah_delivered = _parse_float(args[2], "ah_delivered")
                if ah_delivered < 0:
                    raise ValidationError(f"ah_delivered cannot be negative, got {ah_delivered}")
                electrolyte_temp_c = _parse_float(args[3], "electrolyte_temp_c")

                dataset.discharge_tests_by_bank.setdefault(bank_id, []).append(
                    DischargeTest(
                        bank_id=bank_id,
                        test_date=t_date,
                        ah_delivered=ah_delivered,
                        electrolyte_temp_c=electrolyte_temp_c,
                    )
                )

            elif cmd == "SET_BUDGET":
                if len(args) != 1:
                    raise ValidationError("Expected: SET_BUDGET <amount>")
                budget = _parse_float(args[0], "budget")
                if budget < 0:
                    raise ValidationError(f"budget cannot be negative, got {budget}")
                dataset.budget = budget

            elif cmd == "EVALUATE":
                if len(args) != 1:
                    raise ValidationError("Expected: EVALUATE <YYYY-MM-DD>")
                dataset.eval_date = _parse_date(args[0], "eval_date")

            else:
                raise ValidationError(f"Unknown command: {cmd!r}")
        except ValidationError as exc:
            raise ValidationError(f"Line {line_no}: {exc}") from exc

    return dataset


def parse_command_file(path: Path) -> ParsedDataset:
    """Read and parse a command file from disk."""
    text = path.read_text(encoding="utf-8")
    return parse_command_lines(text.splitlines())


def count_missing_cells(reading: QuarterlyReading, expected_cell_count: int) -> int:
    """Count missing cells in a quarterly reading (BR-04)."""
    present_valid = sum(1 for cell in reading.cells if cell.voltage is not None)
    return max(0, expected_cell_count - present_valid)


def select_latest_valid_reading(
    readings: Sequence[QuarterlyReading],
    expected_cell_count: int,
) -> tuple[QuarterlyReading, bool]:
    """Return (latest_valid_reading, latest_was_invalid).

    BR-04:
    - <= 2 missing cells: valid (missing cells count as WEAK_CELL).
    - > 2 missing cells: INVALID_READING, fall back to previous quarter's valid reading.
    """
    if not readings:
        raise ValueError("No quarterly readings available for bank.")

    ordered = sorted(readings, key=lambda r: r.reading_date, reverse=True)
    latest = ordered[0]
    latest_invalid = count_missing_cells(latest, expected_cell_count) > 2

    for candidate in ordered:
        if count_missing_cells(candidate, expected_cell_count) <= 2:
            return candidate, latest_invalid

    raise ValueError(f"All readings for bank {latest.bank_id} are INVALID_READING.")
