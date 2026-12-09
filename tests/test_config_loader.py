"""Tests for input default configuration loading and validation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from config_loader import ConfigError, load_inputs, parse_inputs

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _write_config(tmp_path: Path, raw: object) -> Path:
    path = tmp_path / "inputs.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path


def test_project_inputs_file_loads_expected_defaults() -> None:
    defaults = load_inputs(PROJECT_ROOT / "config" / "inputs.json")

    assert defaults == {
        "department": "VDI",
        "location": "Hyderabad",
        "site": "HYD",
        "ip_address": "10.20.30.145",
    }


def test_flat_configuration_is_supported(tmp_path: Path) -> None:
    raw = {
        "department": " vdi ",
        "location": " Hyderabad ",
        "site": " hyd ",
        "ip_address": " 10.20.30.7 ",
    }

    defaults = load_inputs(_write_config(tmp_path, raw))

    assert defaults == {
        "department": "vdi",
        "location": "Hyderabad",
        "site": "hyd",
        "ip_address": "10.20.30.7",
    }


def test_missing_keys_default_to_empty_strings(tmp_path: Path) -> None:
    defaults = load_inputs(_write_config(tmp_path, {"inputs": {"department": "VDI"}}))

    assert defaults["department"] == "VDI"
    assert all(defaults[key] == "" for key in ("location", "site", "ip_address"))


def test_missing_file_returns_empty_defaults(tmp_path: Path) -> None:
    defaults = load_inputs(tmp_path / "missing.json")

    assert defaults == {
        "department": "",
        "location": "",
        "site": "",
        "ip_address": "",
    }


def test_malformed_configuration_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "inputs.json"
    path.write_text("{not json", encoding="utf-8")

    with pytest.raises(ConfigError, match="not valid JSON"):
        load_inputs(path)


@pytest.mark.parametrize("root", [[], "text", 3, None])
def test_root_must_be_an_object(tmp_path: Path, root: object) -> None:
    with pytest.raises(ConfigError, match="root must be a JSON object"):
        parse_inputs(root)


@pytest.mark.parametrize("bad_value", [3, [], {}, True])
def test_input_values_must_be_strings(tmp_path: Path, bad_value: object) -> None:
    raw = {"inputs": {"department": bad_value}}

    with pytest.raises(ConfigError, match="must be a string"):
        load_inputs(_write_config(tmp_path, raw))


def test_inputs_object_must_be_an_object(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="'inputs' must be a JSON object"):
        parse_inputs({"inputs": []})
