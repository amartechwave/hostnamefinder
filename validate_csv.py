"""Validate a hostname registry CSV file.

Designed for use in CI as well as locally:

    python validate_csv.py data/hostname_registry.example.csv

Exit codes:

    0 — CSV is valid
    1 — CSV is invalid or unreadable
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from registry_store import validate_csv_file


def main(argv: Sequence[str] | None = None) -> int:
    """Validate the given CSV and print a concise, CI-friendly result."""
    parser = argparse.ArgumentParser(
        description="Validate a LogicMonitor Hostname Generator registry CSV."
    )
    parser.add_argument(
        "path",
        nargs="?",
        default="data/hostname_registry.csv",
        help="CSV file to validate (default: data/hostname_registry.csv)",
    )
    args = parser.parse_args(argv)

    result = validate_csv_file(args.path)
    if not result.is_valid:
        print(f"CSV validation FAILED for {args.path}:")
        for error in result.errors:
            print(f"  - {error}")
        return 1

    print(f"CSV valid: {args.path} ({result.row_count} record(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
