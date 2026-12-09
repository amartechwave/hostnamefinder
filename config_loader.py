"""Load input defaults from ``config/inputs.json`` without depending on Streamlit.

The input fields (department, location, site, IP) are entered by the user in
the UI. Their default/prefilled values live in the config file, not in code.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

INPUT_KEYS = ("department", "location", "site", "ip_address")


class ConfigError(RuntimeError):
    """Raised when the input configuration cannot be used."""


def parse_inputs(raw: Any, source: str | Path = "config/inputs.json") -> dict[str, str]:
    """Validate already-parsed JSON and return normalized default inputs.

    Accepts either ``{"inputs": {...}}`` or a flat object with the input keys.
    Missing keys default to empty strings (the user can type them in the UI).
    """
    if not isinstance(raw, dict):
        raise ConfigError(f"{source}: configuration root must be a JSON object.")

    data = raw.get("inputs", raw)
    if not isinstance(data, dict):
        raise ConfigError(f"{source}: 'inputs' must be a JSON object.")

    defaults: dict[str, str] = {}
    for key in INPUT_KEYS:
        value = data.get(key, "")
        if value is None:
            value = ""
        if not isinstance(value, str):
            raise ConfigError(f"{source}: '{key}' must be a string.")
        defaults[key] = value.strip()
    return defaults


def load_inputs(path: str | Path) -> dict[str, str]:
    """Read and validate the input configuration file.

    A missing file is treated as empty defaults so the app can still run.
    """
    config_path = Path(path)
    if not config_path.exists():
        return {key: "" for key in INPUT_KEYS}
    if not config_path.is_file():
        raise ConfigError(f"Configuration path is not a file: {config_path}")

    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigError(f"Could not read configuration file: {config_path}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Configuration file is not valid JSON: {config_path}") from exc

    return parse_inputs(raw, config_path)
