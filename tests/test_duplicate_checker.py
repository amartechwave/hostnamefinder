"""Tests for local duplicate, IP and hostname-collision detection."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from duplicate_checker import RegistryError, check_duplicates, load_registry
from hostname_service import Hostname, generate_hostname


@pytest.fixture
def candidate() -> Hostname:
    return generate_hostname("VDI", "Hyderabad", "HYD", "10.20.30.145")


def _write_registry(path: Path, records: list[dict[str, str]]) -> Path:
    path.write_text(
        json.dumps({"version": 1, "records": records}),
        encoding="utf-8",
    )
    return path


def test_missing_registry_is_empty_and_clear(tmp_path: Path, candidate: Hostname) -> None:
    registry = load_registry(tmp_path / "missing.json")

    assert registry.is_empty
    assert check_duplicates(candidate, registry).is_clear


def test_existing_hostname_is_flagged(tmp_path: Path, candidate: Hostname) -> None:
    path = _write_registry(
        tmp_path / "registry.json",
        [{"hostname": "VDI-HYD-HYD-145", "ip_address": "10.20.30.145"}],
    )

    report = check_duplicates(candidate, load_registry(path))

    assert len(report.exact) == 1
    assert not report.is_clear


def test_existing_full_ip_is_flagged(tmp_path: Path, candidate: Hostname) -> None:
    path = _write_registry(
        tmp_path / "registry.json",
        [{"hostname": "DBX-HYD-HYD-001", "ip_address": "10.20.30.145"}],
    )

    report = check_duplicates(candidate, load_registry(path))

    assert len(report.ip_conflicts) == 1
    assert not report.is_clear


def test_same_suffix_different_ip_is_a_hostname_collision(
    tmp_path: Path, candidate: Hostname
) -> None:
    path = _write_registry(
        tmp_path / "registry.json",
        [{"hostname": "VDI-HYD-HYD-145", "ip_address": "10.20.40.145"}],
    )

    report = check_duplicates(candidate, load_registry(path))

    assert len(report.hostname_conflicts) == 1
    assert not report.exact
    assert not report.is_clear


def test_duplicate_comparison_is_case_insensitive(
    tmp_path: Path, candidate: Hostname
) -> None:
    path = _write_registry(
        tmp_path / "registry.json",
        [{"hostname": "vdi-hyd-hyd-145", "ip_address": "10.20.30.145"}],
    )

    report = check_duplicates(candidate, load_registry(path))

    assert len(report.exact) == 1


def test_unrelated_records_are_clear(tmp_path: Path, candidate: Hostname) -> None:
    path = _write_registry(
        tmp_path / "registry.json",
        [{"hostname": "DBX-HYD-HYD-007", "ip_address": "10.20.30.7"}],
    )

    assert check_duplicates(candidate, load_registry(path)).is_clear


def test_malformed_registry_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text("{not valid json", encoding="utf-8")

    with pytest.raises(RegistryError, match="not valid JSON"):
        load_registry(path)


def test_unreadable_registry_is_reported(tmp_path: Path) -> None:
    with pytest.raises(RegistryError, match="Could not read"):
        load_registry(tmp_path)


def test_registry_root_must_be_an_object(tmp_path: Path) -> None:
    path = tmp_path / "list.json"
    path.write_text("[]", encoding="utf-8")

    with pytest.raises(RegistryError, match="root must be a JSON object"):
        load_registry(path)


@pytest.mark.parametrize(
    "record",
    [
        {"hostname": "", "ip_address": "10.20.30.145"},
        {"hostname": "   ", "ip_address": "10.20.30.145"},
        {"hostname": "VDI-HYD-HYD-145"},
        {"hostname": "VDI-HYD-HYD-145", "ip_address": ""},
        {"hostname": "VDI-HYD-HYD-145", "ip_address": "10.20.30.999"},
        {"hostname": "VDI-HYD-HYD-145", "ip_address": "2001:db8::1"},
        "not-an-object",
    ],
)
def test_invalid_registry_records_are_reported(
    tmp_path: Path, record: dict[str, str] | str
) -> None:
    path = _write_registry(tmp_path / "registry.json", [record])

    with pytest.raises(RegistryError):
        load_registry(path)


def test_records_list_must_be_a_list(tmp_path: Path) -> None:
    path = tmp_path / "registry.json"
    path.write_text(json.dumps({"version": 1, "records": {}}), encoding="utf-8")

    with pytest.raises(RegistryError, match="must be a list"):
        load_registry(path)
