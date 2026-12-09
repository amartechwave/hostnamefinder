"""Tests for CSV validation entry point and CI exit codes."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _run_validator(path: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "validate_csv.py", path],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_example_csv_passes_cli_validation() -> None:
    result = _run_validator("data/hostname_registry.example.csv")

    assert result.returncode == 0, result.stderr
    assert "CSV valid" in result.stdout


def test_invalid_csv_fails_cli_validation(tmp_path: Path) -> None:
    path = tmp_path / "bad.csv"
    path.write_text(
        "hostname,ip_address,department,location,site,recorded_at\n"
        "BAD,999,VDI,HYD,HYD,bad\n",
        encoding="utf-8",
    )

    result = _run_validator(str(path))

    assert result.returncode == 1
    assert "CSV validation FAILED" in result.stdout
    assert "not in DDD-LLL-SSS-NNN format" in result.stdout
