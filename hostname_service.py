"""Deterministic hostname generation for the LogicMonitor Hostname Generator.

Naming convention (immutable):

    DDD-LLL-SSS-NNN

- DDD: first three characters of the department
- LLL: first three characters of the location
- SSS: first three characters of the site
- NNN: final IPv4 octet formatted as three digits

This module is independent of Streamlit so the rules can be tested and reused.
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass

MIN_SEGMENT_LENGTH = 3
HOSTNAME_PATTERN = "DDD-LLL-SSS-NNN"


class HostnameError(ValueError):
    """Raised when an input cannot be used to generate a hostname."""


@dataclass(frozen=True, slots=True)
class Hostname:
    """A generated hostname together with its normalized inputs."""

    hostname: str
    department: str
    location: str
    site: str
    ip_address: str
    suffix: str


def _normalize_segment(value: str, field_name: str) -> str:
    """Trim, validate length and uppercase one department/location/site value."""
    text = "" if value is None else str(value).strip()
    if not text:
        raise HostnameError(f"{field_name} is required.")
    if len(text) < MIN_SEGMENT_LENGTH:
        raise HostnameError(
            f"{field_name} must be at least {MIN_SEGMENT_LENGTH} characters long."
        )
    return text[:MIN_SEGMENT_LENGTH].upper()


def validate_ipv4(value: str) -> ipaddress.IPv4Address:
    """Return a validated IPv4 address, rejecting blanks, IPv6 and bad input."""
    text = "" if value is None else str(value).strip()
    if not text:
        raise HostnameError("Server IP is required.")
    try:
        address = ipaddress.ip_address(text)
    except ValueError as exc:
        raise HostnameError(f"'{text}' is not a valid IPv4 address.") from exc
    if not isinstance(address, ipaddress.IPv4Address):
        raise HostnameError("Only IPv4 addresses are supported.")
    return address


def ipv4_suffix(address: ipaddress.IPv4Address) -> str:
    """Format the final octet of an IPv4 address as three digits (7 -> 007)."""
    return f"{address.packed[-1]:03d}"


def generate_hostname(
    department: str,
    location: str,
    site: str,
    ip_address: str,
) -> Hostname:
    """Build the DDD-LLL-SSS-NNN hostname or raise :class:`HostnameError`."""
    dep = _normalize_segment(department, "Department")
    loc = _normalize_segment(location, "Location")
    sit = _normalize_segment(site, "Site")
    address = validate_ipv4(ip_address)
    suffix = ipv4_suffix(address)
    return Hostname(
        hostname=f"{dep}-{loc}-{sit}-{suffix}",
        department=dep,
        location=loc,
        site=sit,
        ip_address=str(address),
        suffix=suffix,
    )
