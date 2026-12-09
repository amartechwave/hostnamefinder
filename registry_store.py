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
import ipaddress
import json
import os
import tempfile
from dataclasses import asdict, dataclass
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
TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


class SaveError(RuntimeError):
    """Raised when a hostname cannot be recorded or exported."""


@dataclass(frozen=True, slots=True)
class CsvValidation:
    """Outcome of validating a registry CSV file."""

    errors: tuple[str, ...] = ()
    row_count: int = 0

    @property
    def is_valid(self) -> bool:
        return not self.errors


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


def _atomic_write_text(path: Path, text: str) -> None:
    """Write text through a temporary file, then replace the target atomically."""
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
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
        temp_name = None
    except OSError as exc:
        raise SaveError(f"Could not write file: {path}") from exc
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
    # Validate the CSV representation before writing anything, so a bad
    # record never lands in either file.
    csv_path = registry_path.with_suffix(".csv")
    csv_text = records_to_csv(Registry(records=tuple((*registry.records, record))))
    validation = validate_csv_text(csv_text)
    if not validation.is_valid:
        raise SaveError("CSV validation failed; record not saved: " + " | ".join(validation.errors))

    _atomic_write_text(registry_path, json.dumps(payload, indent=2) + "\n")
    _atomic_write_text(csv_path, csv_text)

    return record


def records_to_csv(registry: Registry) -> str:
    """Render all records as CSV text."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    for record in registry.records:
        writer.writerow({column: getattr(record, column) for column in CSV_COLUMNS})
    return buffer.getvalue()


def _record_from_row(row: dict[str, str]) -> RegistryRecord:
    """Convert a CSV row into a RegistryRecord with clear error messages."""
    hostname = str(row.get("hostname", "")).strip().upper()
    ip_address = str(row.get("ip_address", "")).strip()
    return RegistryRecord(
        hostname=hostname,
        ip_address=ip_address,
        department=str(row.get("department", "")).strip().upper(),
        location=str(row.get("location", "")).strip().upper(),
        site=str(row.get("site", "")).strip().upper(),
        recorded_at=str(row.get("recorded_at", "")).strip(),
    )


def _expected_hostname(record: RegistryRecord) -> str | None:
    """Rebuild the hostname from the stored fields, or return None if invalid."""
    segments = (record.department, record.location, record.site)
    if any(len(segment) != 3 for segment in segments):
        return None
    try:
        address = ipaddress.IPv4Address(record.ip_address)
    except ValueError:
        return None
    return f"{segments[0]}-{segments[1]}-{segments[2]}-{address.packed[-1]:03d}"


def validate_csv_text(text: str) -> CsvValidation:
    """Validate the registry CSV content.

    Checks:
    - header is present and matches the expected columns
    - every row has the required columns (no missing/extra fields)
    - hostname matches DDD-LLL-SSS-NNN for its department/location/site/IP
    - ip_address is a valid IPv4 address
    - recorded_at is a UTC timestamp in YYYY-MM-DDTHH:MM:SSZ format
    - no duplicate hostnames and no duplicate full IP addresses
    """
    errors: list[str] = []
    try:
        reader = csv.DictReader(io.StringIO(text))
    except Exception as exc:  # noqa: BLE001
        return CsvValidation(errors=(f"Could not parse CSV: {exc}",))

    if reader.fieldnames is None:
        return CsvValidation(errors=("CSV header is missing or the file is empty.",))
    if list(reader.fieldnames) != list(CSV_COLUMNS):
        errors.append(
            f"CSV header must be: {', '.join(CSV_COLUMNS)} "
            f"(found: {', '.join(reader.fieldnames)})"
        )

    seen_hostnames: dict[str, int] = {}
    seen_ips: dict[str, int] = {}
    row_count = 0

    for index, row in enumerate(reader, start=2):  # header is line 1
        row_count += 1
        if row is None or any(key is None for key in row):
            errors.append(f"Row {index}: has a malformed column count.")
            continue

        record = _record_from_row(row)
        expected = _expected_hostname(record)
        if expected is None or record.hostname != expected:
            errors.append(
                f"Row {index}: hostname {record.hostname!r} is not in DDD-LLL-SSS-NNN "
                "format for its department/location/site/IP fields."
            )

        try:
            address = ipaddress.ip_address(record.ip_address)
        except ValueError:
            errors.append(f"Row {index}: ip_address {record.ip_address!r} is not a valid IP.")
            address = None
        if address is not None and not isinstance(address, ipaddress.IPv4Address):
            errors.append(f"Row {index}: ip_address {record.ip_address!r} must be IPv4.")

        try:
            parsed = datetime.strptime(record.recorded_at, TIMESTAMP_FORMAT)
        except ValueError:
            errors.append(
                f"Row {index}: recorded_at {record.recorded_at!r} must be YYYY-MM-DDTHH:MM:SSZ."
            )
        else:
            if parsed.strftime(TIMESTAMP_FORMAT) != record.recorded_at:
                errors.append(
                    f"Row {index}: recorded_at {record.recorded_at!r} is not a valid UTC timestamp."
                )

        if record.hostname in seen_hostnames:
            errors.append(
                f"Row {index}: duplicate hostname {record.hostname!r} "
                f"(first seen at row {seen_hostnames[record.hostname]})."
            )
        else:
            seen_hostnames[record.hostname] = index

        if record.ip_address in seen_ips:
            errors.append(
                f"Row {index}: duplicate IP {record.ip_address!r} "
                f"(first seen at row {seen_ips[record.ip_address]})."
            )
        else:
            seen_ips[record.ip_address] = index

    return CsvValidation(errors=tuple(errors), row_count=row_count)


def validate_csv_file(path: str | Path) -> CsvValidation:
    """Read and validate a registry CSV file from disk."""
    csv_path = Path(path)
    try:
        text = csv_path.read_text(encoding="utf-8")
    except OSError as exc:
        return CsvValidation(errors=(f"Could not read CSV file {csv_path}: {exc}",))
    return validate_csv_text(text)


def export_csv(registry: Registry, path: str | Path) -> Path:
    """Write the registry to a CSV file and return the export path."""
    export_path = Path(path)
    csv_text = records_to_csv(registry)
    validation = validate_csv_text(csv_text)
    if not validation.is_valid:
        raise SaveError("CSV validation failed: " + " | ".join(validation.errors))
    try:
        _atomic_write_text(export_path, csv_text)
    except SaveError as exc:
        raise SaveError(f"Could not export CSV file: {export_path} ({exc})") from exc
    return export_path
