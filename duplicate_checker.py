"""Local duplicate and collision checks against the JSON hostname registry.

The registry is a local JSON file shaped like:

    {
      "version": 1,
      "records": [
        {
          "hostname": "VDI-HYD-HYD-145",
          "ip_address": "10.20.30.145",
          "department": "VDI",
          "location": "HYD",
          "site": "HYD",
          "recorded_at": "2026-12-09T12:00:00Z"
        }
      ]
    }

Rules:

- Hostnames are compared case-insensitively.
- Full IPv4 addresses are compared after normalization.
- The final octet is not unique, so the same hostname with a different IP is a
  hostname collision, not a duplicate record.
- A missing registry file means "no records yet"; a malformed or unreadable
  file raises :class:`RegistryError` instead of being silently ignored.
"""

from __future__ import annotations

import ipaddress
import json
from dataclasses import dataclass
from pathlib import Path

from hostname_service import Hostname


class RegistryError(RuntimeError):
    """Raised when the local registry cannot be read or is malformed."""


@dataclass(frozen=True, slots=True)
class RegistryRecord:
    """One recorded hostname/IP entry."""

    hostname: str
    ip_address: str
    department: str = ""
    location: str = ""
    site: str = ""
    recorded_at: str = ""

    @property
    def normalized_hostname(self) -> str:
        return self.hostname.strip().upper()


@dataclass(frozen=True, slots=True)
class Registry:
    """The loaded local registry."""

    records: tuple[RegistryRecord, ...] = ()

    @property
    def is_empty(self) -> bool:
        return not self.records


@dataclass(frozen=True, slots=True)
class DuplicateReport:
    """Result of checking one candidate hostname against the registry."""

    candidate: Hostname
    exact: tuple[RegistryRecord, ...] = ()
    hostname_conflicts: tuple[RegistryRecord, ...] = ()
    ip_conflicts: tuple[RegistryRecord, ...] = ()

    @property
    def is_clear(self) -> bool:
        return not (self.exact or self.hostname_conflicts or self.ip_conflicts)


def _normalize_ipv4(value: str, context: str) -> str:
    """Validate and normalize one IPv4 string or raise :class:`RegistryError`."""
    try:
        address = ipaddress.ip_address(str(value).strip())
    except ValueError as exc:
        raise RegistryError(f"{context} has an invalid IP address: {value!r}") from exc
    if not isinstance(address, ipaddress.IPv4Address):
        raise RegistryError(f"{context} must use an IPv4 address: {value!r}")
    return str(address)


def load_registry(path: str | Path) -> Registry:
    """Read the registry file.

    A missing file is treated as an empty registry (first run). Malformed JSON,
    invalid records and read errors raise :class:`RegistryError` so existing
    records are never silently discarded.
    """
    registry_path = Path(path)
    if not registry_path.exists():
        return Registry()

    try:
        raw = json.loads(registry_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise RegistryError(f"Could not read registry file: {registry_path}") from exc
    except json.JSONDecodeError as exc:
        raise RegistryError(
            f"Registry file is not valid JSON: {registry_path}"
        ) from exc

    if not isinstance(raw, dict):
        raise RegistryError("Registry root must be a JSON object.")

    entries = raw.get("records", [])
    if not isinstance(entries, list):
        raise RegistryError("Registry 'records' must be a list.")

    records: list[RegistryRecord] = []
    for index, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            raise RegistryError(f"Registry record {index} must be a JSON object.")

        hostname = entry.get("hostname")
        if not isinstance(hostname, str) or not hostname.strip():
            raise RegistryError(
                f"Registry record {index} is missing a valid 'hostname'."
            )

        ip_address = entry.get("ip_address")
        if not isinstance(ip_address, str) or not ip_address.strip():
            raise RegistryError(
                f"Registry record {index} is missing a valid 'ip_address'."
            )
        normalized_ip = _normalize_ipv4(ip_address, f"Registry record {index}")

        records.append(
            RegistryRecord(
                hostname=hostname.strip(),
                ip_address=normalized_ip,
                department=str(entry.get("department", "")).strip(),
                location=str(entry.get("location", "")).strip(),
                site=str(entry.get("site", "")).strip(),
                recorded_at=str(entry.get("recorded_at", "")).strip(),
            )
        )

    return Registry(records=tuple(records))


def check_duplicates(candidate: Hostname, registry: Registry) -> DuplicateReport:
    """Compare a generated hostname and IP against local records.

    Classifies every matching record as one of:

    - ``exact``: same hostname and same full IP (already recorded).
    - ``hostname_conflicts``: same hostname, different IP (final-octet collision).
    - ``ip_conflicts``: same full IP, different hostname.
    """
    candidate_hostname = candidate.hostname.strip().upper()
    candidate_ip = _normalize_ipv4(candidate.ip_address, "Candidate hostname")

    exact: list[RegistryRecord] = []
    hostname_conflicts: list[RegistryRecord] = []
    ip_conflicts: list[RegistryRecord] = []

    for record in registry.records:
        same_hostname = record.normalized_hostname == candidate_hostname
        same_ip = record.ip_address == candidate_ip
        if same_hostname and same_ip:
            exact.append(record)
        elif same_hostname:
            hostname_conflicts.append(record)
        elif same_ip:
            ip_conflicts.append(record)

    return DuplicateReport(
        candidate=candidate,
        exact=tuple(exact),
        hostname_conflicts=tuple(hostname_conflicts),
        ip_conflicts=tuple(ip_conflicts),
    )
