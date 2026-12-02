"""Command-file CLI entrypoint for EEE-013."""

from __future__ import annotations

import argparse
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="battery-planner",
        description="EEE-013 Substation Battery Bank Health and Replacement Planner",
    )
    parser.add_argument(
        "command_file",
        type=Path,
        help="Path to the input command file.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command_file.exists():
        parser.error(f"Command file not found: {args.command_file}")
    print(f"Loaded command file: {args.command_file} (command runner pending Week 2 format)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
