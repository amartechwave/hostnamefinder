"""Atomic local persistence for the hostname registry (Phase 3).

Saving is an explicit action. A record is written only when the candidate is
clear of local conflicts, and a failed write raises :class:`SaveError` so the
UI never reports a record that was not stored.

Writes use a temporary file in the same folder plus ``os.replace`` so an
interrupted write cannot corrupt the existing registry.
"""

from __future__ import annotations

import csv
import io
import json
import os
import tempfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from duplicate_checker import (
    DuplicateReport,
    Registry,
    RegistryRecord,
    check_duplicates,
    load_registry,
)
from hostname_service import Hostname

CSV_COLUMNS = ("hostname", "ip_address", "department", "location", "site", "recorded_at")


class SaveError(RuntimeError):
    """Raised when a hostname cannot be recorded or exported."""


def build_record(
    candidate: Hostname, recorded_at: datetime | None = None
) -> RegistryRecord:
    """Create a registry record for a generated hostname."""
    moment = recorded_at or datetime.now(timezone.utc)
    return RegistryRecord(
        hostname=candidate.hostname,
        ip_address=candidate.ip_address,
        department=candidate.department,
        location=candidate.location,
        site=candidate.site,
        recorded_at=moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )


def _describe_conflicts(report: DuplicateReport) -> str:
    parts: list[str] = []
    for record in report.exact:
        parts.append(f"{record.hostname} with IP {record.ip_address} is already recorded")
    for record in report.hostname_conflicts:
        parts.append(
            f"hostname {record.hostname} already exists with IP {record.ip_address}"
        )
    for record in report.ip_conflicts:
        parts.append(
            f"IP {record.ip_address} already exists as {record.hostname}"
        )
    return "Cannot save: " + "; ".join(parts) + "."


def _atomic_write_json(path: Path, payload: dict[str, object]) -> None:
    """Write JSON through a temporary file, then replace the target atomically."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise SaveError(f"Could not create registry folder: {path.parent}") from exc

    temp_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f"{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temp_name = handle.name
            json.dump(payload, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
        temp_name = None
    except OSError as exc:
        raise SaveError(f"Could not write registry file: {path}") from exc
    finally:
        if temp_name is not None and os.path.exists(temp_name):
            try:
                os.unlink(temp_name)
            except OSError:
                pass


def save_record(
    candidate: Hostname,
    path: str | Path,
    *,
    recorded_at: datetime | None = None,
) -> RegistryRecord:
    """Append a generated hostname to the registry.

    The registry is re-read immediately before writing so stale in-memory data
    cannot overwrite records added by another process.

    Raises:
        RegistryError: The existing registry is malformed or unreadable.
        SaveError: The candidate conflicts with an existing record or the file
            could not be written.
    """
    registry_path = Path(path)
    registry = load_registry(registry_path)

    report = check_duplicates(candidate, registry)
    if not report.is_clear:
        raise SaveError(_describe_conflicts(report))

    record = build_record(candidate, recorded_at)
    payload = {
        "version": 1,
        "records": [asdict(existing) for existing in (*registry.records, record)],
    }
    _atomic_write_json(registry_path, payload)
    return record


def records_to_csv(registry: Registry) -> str:
    """Render all records as CSV text."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    for record in registry.records:
        writer.writerow({column: getattr(record, column) for column in CSV_COLUMNS})
    return buffer.getvalue()


def export_csv(registry: Registry, path: str | Path) -> Path:
    """Write the registry to a CSV file and return the export path."""
    export_path = Path(path)
    try:
        export_path.parent.mkdir(parents=True, exist_ok=True)
        export_path.write_text(
            records_to_csv(registry), encoding="utf-8", newline=""
        )
    except OSError as exc:
        raise SaveError(f"Could not export CSV file: {export_path}") from exc
    return export_path
