"""Tests for the deterministic DDD-LLL-SSS-NNN hostname convention."""

from __future__ import annotations

import pytest

from hostname_service import HostnameError, generate_hostname


def _inputs(**overrides: str) -> dict[str, str]:
    values = {
        "department": "VDI",
        "location": "Hyderabad",
        "site": "HYD",
        "ip_address": "10.20.30.145",
    }
    values.update(overrides)
    return values


def test_reference_input_produces_expected_hostname() -> None:
    result = generate_hostname("VDI", "Hyderabad", "HYD", "10.20.30.145")

    assert result.hostname == "VDI-HYD-HYD-145"
    assert result.department == "VDI"
    assert result.location == "HYD"
    assert result.site == "HYD"
    assert result.suffix == "145"
    assert result.ip_address == "10.20.30.145"


@pytest.mark.parametrize(
    ("ip_address", "expected_suffix"),
    [
        ("10.20.30.7", "007"),
        ("10.20.30.45", "045"),
        ("10.20.30.145", "145"),
        ("192.168.0.0", "000"),
        ("10.20.30.255", "255"),
    ],
)
def test_final_octet_is_formatted_as_three_digits(
    ip_address: str, expected_suffix: str
) -> None:
    result = generate_hostname("VDI", "Hyderabad", "HYD", ip_address)

    assert result.suffix == expected_suffix
    assert result.hostname == f"VDI-HYD-HYD-{expected_suffix}"


@pytest.mark.parametrize(
    "ip_address",
    [
        "",
        "   ",
        "10.20.30",
        "10.20.30.999",
        "300.1.1.1",
        "not-an-ip",
        "10.20.30.145/24",
    ],
)
def test_invalid_ipv4_is_rejected(ip_address: str) -> None:
    with pytest.raises(HostnameError):
        generate_hostname("VDI", "Hyderabad", "HYD", ip_address)


@pytest.mark.parametrize("ip_address", ["2001:db8::1", "::1", "fe80::1"])
def test_ipv6_is_rejected(ip_address: str) -> None:
    with pytest.raises(HostnameError, match="IPv4"):
        generate_hostname("VDI", "Hyderabad", "HYD", ip_address)


@pytest.mark.parametrize("field", ["department", "location", "site"])
@pytest.mark.parametrize("value", ["", "   ", "\t\n"])
def test_blank_text_fields_are_rejected(field: str, value: str) -> None:
    with pytest.raises(HostnameError, match="required"):
        generate_hostname(**_inputs(**{field: value}))


@pytest.mark.parametrize("field", ["department", "location", "site"])
@pytest.mark.parametrize("value", ["V", "VD", " H "])
def test_too_short_text_fields_are_rejected(field: str, value: str) -> None:
    with pytest.raises(HostnameError, match="at least 3"):
        generate_hostname(**_inputs(**{field: value}))


def test_whitespace_is_trimmed_and_output_is_uppercase() -> None:
    result = generate_hostname("  vdi ", " hyderabad  ", "\thyd\n", " 10.20.30.145 ")

    assert result.hostname == "VDI-HYD-HYD-145"
    assert result.department == "VDI"
    assert result.location == "HYD"
    assert result.site == "HYD"


def test_only_the_first_three_characters_are_used() -> None:
    result = generate_hostname("VDIEngineering", "HyderabadCity", "HYDCAMPUS", "10.20.30.145")

    assert result.hostname == "VDI-HYD-HYD-145"
