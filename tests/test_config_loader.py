"""Tests for configuration loading, normalization and validation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from config_loader import ConfigError, load_options, parse_options

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _write_config(tmp_path: Path, raw: object) -> Path:
    path = tmp_path / "options.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path


def _valid_raw() -> dict[str, object]:
    return {
        "departments": ["VDI", "Database"],
        "locations": ["Hyderabad", "Bengaluru"],
        "sites": ["HYD", "BLR"],
    }


def test_project_configuration_loads_with_expected_defaults() -> None:
    options = load_options(PROJECT_ROOT / "config" / "options.json")

    assert options["defaults"] == {
        "department": "VDI",
        "location": "Hyderabad",
        "site": "HYD",
        "ip_address": "10.20.30.145",
    }
    assert len(options["departments"]) >= 3


def test_valid_configuration_without_defaults(tmp_path: Path) -> None:
    options = load_options(_write_config(tmp_path, _valid_raw()))

    assert options["defaults"] == {}
    assert options["departments"] == ["VDI", "Database"]


def test_values_are_trimmed_and_defaults_are_canonicalized(tmp_path: Path) -> None:
    raw = _valid_raw()
    raw["departments"] = ["  vdi  ", "Database"]
    raw["defaults"] = {"department": "VDI", "location": "hyderabad", "site": " hyd "}

    options = load_options(_write_config(tmp_path, raw))

    assert options["departments"] == ["vdi", "Database"]
    assert options["defaults"] == {
        "department": "vdi",
        "location": "Hyderabad",
        "site": "HYD",
    }


@pytest.mark.parametrize("missing_key", ["departments", "locations", "sites"])
def test_missing_list_is_rejected(tmp_path: Path, missing_key: str) -> None:
    raw = _valid_raw()
    del raw[missing_key]

    with pytest.raises(ConfigError, match="non-empty list"):
        load_options(_write_config(tmp_path, raw))


@pytest.mark.parametrize("bad_value", ["VDI", [], ["VDI", ""], ["VDI", 3]])
def test_invalid_lists_are_rejected(tmp_path: Path, bad_value: object) -> None:
    raw = _valid_raw()
    raw["departments"] = bad_value

    with pytest.raises(ConfigError):
        load_options(_write_config(tmp_path, raw))


def test_duplicate_values_are_rejected_case_insensitively(tmp_path: Path) -> None:
    raw = _valid_raw()
    raw["locations"] = ["Hyderabad", "hyderabad"]

    with pytest.raises(ConfigError, match="duplicate"):
        load_options(_write_config(tmp_path, raw))


def test_default_outside_the_option_list_is_rejected(tmp_path: Path) -> None:
    raw = _valid_raw()
    raw["defaults"] = {"department": "Unknown"}

    with pytest.raises(ConfigError, match="is not in 'departments'"):
        load_options(_write_config(tmp_path, raw))


@pytest.mark.parametrize("bad_defaults", ["VDI", [], {"department": ""}, {"site": 3}])
def test_invalid_defaults_are_rejected(tmp_path: Path, bad_defaults: object) -> None:
    raw = _valid_raw()
    raw["defaults"] = bad_defaults

    with pytest.raises(ConfigError):
        load_options(_write_config(tmp_path, raw))


def test_missing_configuration_file_is_reported(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not found"):
        load_options(tmp_path / "missing.json")


def test_malformed_configuration_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "options.json"
    path.write_text("{not json", encoding="utf-8")

    with pytest.raises(ConfigError, match="not valid JSON"):
        load_options(path)


@pytest.mark.parametrize("root", [[], "text", 3, None])
def test_root_must_be_an_object(tmp_path: Path, root: object) -> None:
    with pytest.raises(ConfigError, match="root must be a JSON object"):
        parse_options(root)


def test_unreadable_configuration_path_is_reported(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not found"):
        load_options(tmp_path)  # a directory is not a file
