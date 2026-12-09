"""Tests for atomic registry saving and CSV export."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from duplicate_checker import Registry, RegistryError, RegistryRecord, load_registry
from hostname_service import generate_hostname
from registry_store import (
    CSV_COLUMNS,
    SaveError,
    export_csv,
    records_to_csv,
    save_record,
)

FIXED_TIME = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
EXPECTED_STAMP = "2026-12-09T12:00:00Z"


def _candidate(ip_address: str = "10.20.30.145"):
    return generate_hostname("VDI", "Hyderabad", "HYD", ip_address)


def test_save_appends_record_to_empty_registry(tmp_path: Path) -> None:
    path = tmp_path / "registry.json"

    record = save_record(_candidate(), path, recorded_at=FIXED_TIME)

    assert record.hostname == "VDI-HYD-HYD-145"
    assert record.ip_address == "10.20.30.145"
    assert record.recorded_at == EXPECTED_STAMP

    stored = load_registry(path)
    assert len(stored.records) == 1
    assert stored.records[0] == record


def test_save_creates_missing_folders_and_leaves_no_temp_files(
    tmp_path: Path,
) -> None:
    path = tmp_path / "nested" / "data" / "registry.json"

    save_record(_candidate(), path, recorded_at=FIXED_TIME)

    assert path.is_file()
    assert list(path.parent.glob("*.tmp")) == []


def test_save_preserves_existing_records(tmp_path: Path) -> None:
    path = tmp_path / "registry.json"
    save_record(_candidate("10.20.30.145"), path, recorded_at=FIXED_TIME)

    save_record(_candidate("10.20.30.7"), path, recorded_at=FIXED_TIME)

    stored = load_registry(path)
    assert [record.hostname for record in stored.records] == [
        "VDI-HYD-HYD-145",
        "VDI-HYD-HYD-007",
    ]


def test_saving_a_duplicate_raises_and_does_not_change_the_file(
    tmp_path: Path,
) -> None:
    path = tmp_path / "registry.json"
    save_record(_candidate(), path, recorded_at=FIXED_TIME)
    before = path.read_text(encoding="utf-8")

    with pytest.raises(SaveError, match="already recorded"):
        save_record(_candidate(), path, recorded_at=FIXED_TIME)

    assert path.read_text(encoding="utf-8") == before


def test_saving_a_hostname_collision_raises(tmp_path: Path) -> None:
    path = tmp_path / "registry.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "records": [
                    {"hostname": "VDI-HYD-HYD-145", "ip_address": "10.20.40.145"}
                ],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(SaveError, match="already exists with IP 10.20.40.145"):
        save_record(_candidate(), path, recorded_at=FIXED_TIME)


def test_saving_an_ip_conflict_raises(tmp_path: Path) -> None:
    path = tmp_path / "registry.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "records": [
                    {"hostname": "DBX-HYD-HYD-001", "ip_address": "10.20.30.145"}
                ],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(SaveError, match="already exists as"):
        save_record(_candidate(), path, recorded_at=FIXED_TIME)


def test_malformed_registry_is_not_overwritten(tmp_path: Path) -> None:
    path = tmp_path / "registry.json"
    path.write_text("{broken", encoding="utf-8")

    with pytest.raises(RegistryError):
        save_record(_candidate(), path, recorded_at=FIXED_TIME)

    assert path.read_text(encoding="utf-8") == "{broken"


def test_unwritable_location_raises_save_error(tmp_path: Path) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("this is a file, not a folder", encoding="utf-8")
    path = blocker / "registry.json"

    with pytest.raises(SaveError, match="Could not create registry folder"):
        save_record(_candidate(), path, recorded_at=FIXED_TIME)


def test_records_to_csv_uses_expected_columns_and_quoting() -> None:
    registry = Registry(
        records=(
            RegistryRecord(
                hostname="VDI-HYD-HYD-145",
                ip_address="10.20.30.145",
                department="Ops, Core",
                location="HYD",
                site="HYD",
                recorded_at=EXPECTED_STAMP,
            ),
            RegistryRecord(
                hostname="DBX-HYD-HYD-007",
                ip_address="10.20.30.7",
                department="DBX",
                location="HYD",
                site="HYD",
                recorded_at=EXPECTED_STAMP,
            ),
        )
    )

    csv_text = records_to_csv(registry)
    lines = csv_text.strip().splitlines()

    assert lines[0] == ",".join(CSV_COLUMNS)
    assert '"Ops, Core"' in lines[1]
    assert len(lines) == 3


def test_export_csv_writes_the_file(tmp_path: Path) -> None:
    registry_path = tmp_path / "registry.json"
    save_record(_candidate(), registry_path, recorded_at=FIXED_TIME)
    export_path = tmp_path / "exports" / "registry.csv"

    result = export_csv(load_registry(registry_path), export_path)

    assert result == export_path
    assert export_path.is_file()
    assert "VDI-HYD-HYD-145" in export_path.read_text(encoding="utf-8")


def test_export_csv_reports_write_failure(tmp_path: Path) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("not a folder", encoding="utf-8")

    with pytest.raises(SaveError, match="Could not export CSV"):
        export_csv(load_registry("missing.json"), blocker / "out.csv")
