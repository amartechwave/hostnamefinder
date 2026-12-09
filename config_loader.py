"""Load and validate ``config/options.json`` without depending on Streamlit.

Keeping configuration parsing separate keeps the UI thin and lets the rules be
unit-tested. Configuration is deliberately independent from the registry data.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

LIST_KEYS = ("departments", "locations", "sites")
DEFAULT_PAIRS = (
    ("departments", "department"),
    ("locations", "location"),
    ("sites", "site"),
)


class ConfigError(RuntimeError):
    """Raised when the dropdown configuration cannot be used."""


def parse_options(raw: Any, source: str | Path = "config/options.json") -> dict[str, Any]:
    """Validate already-parsed JSON and return normalized options.

    Raises:
        ConfigError: The structure is wrong, a list is empty, an entry is not a
            non-empty string, values are duplicated, or a default is invalid.
    """
    if not isinstance(raw, dict):
        raise ConfigError(f"{source}: configuration root must be a JSON object.")

    options: dict[str, Any] = {}
    for key in LIST_KEYS:
        values = raw.get(key)
        if not isinstance(values, list) or not values:
            raise ConfigError(
                f"{source}: '{key}' must be a non-empty list of strings."
            )

        cleaned: list[str] = []
        seen: set[str] = set()
        for value in values:
            if not isinstance(value, str) or not value.strip():
                raise ConfigError(
                    f"{source}: '{key}' must contain only non-empty strings."
                )
            text = value.strip()
            if text.casefold() in seen:
                raise ConfigError(
                    f"{source}: '{key}' contains a duplicate value: {text!r}."
                )
            seen.add(text.casefold())
            cleaned.append(text)
        options[key] = cleaned

    defaults = raw.get("defaults", {})
    if defaults is None:
        defaults = {}
    if not isinstance(defaults, dict):
        raise ConfigError(f"{source}: 'defaults' must be a JSON object when present.")

    normalized_defaults: dict[str, str] = {}
    for key in (*("department", "location", "site"), "ip_address"):
        value = defaults.get(key)
        if value is None:
            continue
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(
                f"{source}: defaults.{key} must be a non-empty string when present."
            )
        normalized_defaults[key] = value.strip()

    for list_key, default_key in DEFAULT_PAIRS:
        value = normalized_defaults.get(default_key)
        if value is None:
            continue
        match = next(
            (
                option
                for option in options[list_key]
                if option.casefold() == value.casefold()
            ),
            None,
        )
        if match is None:
            raise ConfigError(
                f"{source}: default {default_key} {value!r} is not in '{list_key}'."
            )
        normalized_defaults[default_key] = match

    options["defaults"] = normalized_defaults
    return options


def load_options(path: str | Path) -> dict[str, Any]:
    """Read and validate the configuration file.

    Raises:
        ConfigError: The file is missing, unreadable, malformed or incomplete.
    """
    config_path = Path(path)
    if not config_path.is_file():
        raise ConfigError(f"Configuration file not found: {config_path}")

    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigError(
            f"Could not read configuration file: {config_path}"
        ) from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"Configuration file is not valid JSON: {config_path}"
        ) from exc

    return parse_options(raw, config_path)
