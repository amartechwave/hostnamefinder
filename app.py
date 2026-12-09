"""Streamlit UI for the LogicMonitor Hostname Generator.

The UI only collects input and displays results. All naming, validation,
duplicate and persistence rules live in their own modules so the deterministic
logic stays the single source of truth.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import streamlit as st

from config_loader import ConfigError, load_options
from duplicate_checker import DuplicateReport, RegistryError, check_duplicates, load_registry
from hostname_service import Hostname, HostnameError, generate_hostname
from registry_store import SaveError, records_to_csv, save_record

LOGGER = logging.getLogger("hostname_generator")

CONFIG_PATH = Path(__file__).resolve().parent / "config" / "options.json"
REGISTRY_PATH = Path(__file__).resolve().parent / "data" / "hostname_registry.json"


def _configure_logging() -> None:
    """Configure logging once without ever logging sensitive values."""
    if not LOGGER.handlers:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        )


@st.cache_data(show_spinner=False)
def _load_options_cached(path: str) -> dict[str, Any]:
    """Cache the small configuration file across reruns."""
    return load_options(path)


def _init_state(options: dict[str, Any], defaults: dict[str, Any]) -> None:
    """Seed widget state from config defaults on first load and after reset."""
    pairs = (
        ("departments", "department"),
        ("locations", "location"),
        ("sites", "site"),
    )
    for list_key, state_key in pairs:
        default_value = defaults.get(state_key)
        if default_value not in options[list_key]:
            default_value = options[list_key][0]
        st.session_state.setdefault(state_key, default_value)
    st.session_state.setdefault("ip_address", str(defaults.get("ip_address", "")))


def _reset_form() -> None:
    """Clear inputs and previous results before the next rerun."""
    for key in (
        "department",
        "location",
        "site",
        "ip_address",
        "result",
        "error",
        "report",
        "check_error",
        "registry_empty",
        "recorded",
        "save_error",
        "saved_record",
        "history_search",
    ):
        st.session_state.pop(key, None)


def _render_result() -> None:
    """Show validation errors or the most recently generated hostname."""
    result: Hostname | None = st.session_state.get("result")
    error: str | None = st.session_state.get("error")

    st.subheader("Result")
    if error:
        st.error(error)
        return
    if not result:
        st.caption("No hostname generated yet.")
        return

    st.success("Hostname generated.")
    st.code(result.hostname, language=None)
    st.caption(
        "Use the copy icon in the top-right corner of the code block to copy the hostname."
    )

    columns = st.columns(4)
    columns[0].metric("Department", result.department)
    columns[1].metric("Location", result.location)
    columns[2].metric("Site", result.site)
    columns[3].metric("Suffix", result.suffix)
    st.caption(f"Normalized IP: `{result.ip_address}`")


def _render_check() -> None:
    """Show the local registry comparison for the generated hostname."""
    report: DuplicateReport | None = st.session_state.get("report")
    check_error: str | None = st.session_state.get("check_error")
    registry_empty = bool(st.session_state.get("registry_empty", False))

    st.divider()
    st.subheader("Local duplicate check")
    if check_error:
        st.warning(f"Local duplicate check unavailable: {check_error}")
        st.caption(
            "Fix the registry file to enable duplicate checking. "
            "Hostname generation still works locally."
        )
        return
    if report is None:
        st.caption("Generate a hostname to run the local duplicate check.")
        return
    if report.is_clear:
        if registry_empty:
            st.info("The local registry is empty, so there is nothing to compare yet.")
        else:
            st.success("No duplicate hostname or IP found in the local registry.")
        return

    for record in report.exact:
        when = f" (recorded {record.recorded_at})" if record.recorded_at else ""
        st.error(
            f"Already recorded: {record.hostname} with IP {record.ip_address}{when}."
        )
    for record in report.hostname_conflicts:
        st.error(
            f"Hostname conflict: {record.hostname} is already recorded with IP "
            f"{record.ip_address}. The final octet is not globally unique."
        )
    for record in report.ip_conflicts:
        st.error(
            f"IP conflict: {record.ip_address} is already recorded as {record.hostname}."
        )
    st.caption(
        "Review the existing record instead of changing the naming convention to "
        "avoid a collision."
    )


def _save_current() -> None:
    """Button callback: persist the generated hostname before the rerun."""
    result: Hostname | None = st.session_state.get("result")
    if result is None:
        st.session_state["save_error"] = "Generate a hostname before saving."
        return

    try:
        record = save_record(result, REGISTRY_PATH)
    except (SaveError, RegistryError) as exc:
        st.session_state["save_error"] = str(exc)
        st.session_state["recorded"] = False
        LOGGER.error("Save to local registry failed.")
    else:
        st.session_state["saved_record"] = record
        st.session_state["recorded"] = True
        st.session_state["save_error"] = None
        LOGGER.info("Hostname recorded.")


def _render_save() -> None:
    """Offer an explicit save action and report the real outcome."""
    result: Hostname | None = st.session_state.get("result")
    if not result:
        return

    report: DuplicateReport | None = st.session_state.get("report")
    recorded = bool(st.session_state.get("recorded"))
    save_error: str | None = st.session_state.get("save_error")
    blocked = st.session_state.get("check_error") or report is None or not report.is_clear

    st.divider()
    st.subheader("Record")
    if recorded:
        saved = st.session_state.get("saved_record")
        if saved is not None:
            st.success(
                f"Recorded: {saved.hostname} with IP {saved.ip_address} "
                f"at {saved.recorded_at}."
            )
    elif save_error:
        st.error(f"{save_error} The hostname was not recorded.")

    st.button(
        "Save to local registry",
        type="primary",
        key="save_button",
        disabled=bool(blocked) or recorded,
        on_click=_save_current,
        help="Writes this hostname and IP to data/hostname_registry.json.",
    )

    if not recorded:
        st.caption(
            "A generated hostname is not reserved until the save succeeds. "
            "Conflicting or unchecked hostnames cannot be saved."
        )


def _render_history() -> None:
    """Show the local registry with case-insensitive search and CSV export."""
    st.divider()
    st.subheader("Local registry")
    try:
        registry = load_registry(REGISTRY_PATH)
    except RegistryError as exc:
        st.warning(f"Local registry unavailable: {exc}")
        return

    if registry.is_empty:
        st.caption(
            "No records yet. Generate a hostname, review it, then save it explicitly."
        )
        return

    search = st.text_input(
        "Search by hostname or IP",
        key="history_search",
        placeholder="VDI or 10.20.30",
    )
    needle = search.strip().upper()
    records = [
        record
        for record in registry.records
        if not needle
        or needle in record.normalized_hostname
        or needle in record.ip_address
    ]

    st.caption(f"Showing {len(records)} of {len(registry.records)} record(s).")
    if records:
        st.dataframe(
            [
                {
                    "Hostname": record.hostname,
                    "IP address": record.ip_address,
                    "Department": record.department,
                    "Location": record.location,
                    "Site": record.site,
                    "Recorded at": record.recorded_at,
                }
                for record in records
            ],
            hide_index=True,
            width="stretch",
        )
    else:
        st.info("No records match the search.")

    st.download_button(
        "Download CSV",
        data=records_to_csv(registry),
        file_name="hostname_registry_export.csv",
        mime="text/csv",
        key="download_csv",
    )


def _render_status() -> None:
    """Render the Generated / Checked / Recorded distinction."""
    if not st.session_state.get("result"):
        return

    report: DuplicateReport | None = st.session_state.get("report")
    if st.session_state.get("check_error"):
        checked = "⚠️ unavailable"
    elif report is None:
        checked = "⏳ not checked"
    elif report.is_clear:
        checked = "✅ no conflicts"
    else:
        checked = "❌ conflict found"

    if st.session_state.get("recorded"):
        recorded = "✅ recorded"
    elif st.session_state.get("save_error"):
        recorded = "❌ save failed"
    else:
        recorded = "⏳ not saved"

    st.caption(
        f"Status: **Generated** ✅ · **Checked** {checked} · **Recorded** {recorded}"
    )


def _render_sidebar(options: dict[str, Any]) -> None:
    """Persistent context: convention, status meanings and config summary."""
    with st.sidebar:
        st.header("About")
        st.markdown(
            "Generate server hostnames as **DDD-LLL-SSS-NNN** and check them "
            "against a local registry."
        )
        st.markdown(
            "**Status**\n"
            "- **Generated** — calculated\n"
            "- **Checked** — compared with local records\n"
            "- **Recorded** — saved successfully"
        )
        st.divider()
        st.caption(f"Departments: {len(options['departments'])}")
        st.caption(f"Locations: {len(options['locations'])}")
        st.caption(f"Sites: {len(options['sites'])}")
        st.caption("Config: `config/options.json`")
        st.caption("Registry: `data/hostname_registry.json`")
        st.divider()
        st.caption(
            "This helper does not provision servers, allocate IP addresses, "
            "change DNS or modify LogicMonitor devices."
        )


def main() -> None:
    """Render the hostname-generation page."""
    _configure_logging()

    st.set_page_config(
        page_title="LogicMonitor Hostname Generator",
        page_icon="🖥️",
        layout="centered",
    )
    st.title("LogicMonitor Hostname Generator")
    st.caption(
        "Generate a hostname as DDD-LLL-SSS-NNN and review the result before saving it."
    )
    st.info(
        "Local hostname generation, duplicate checks and explicit saving. "
        "Saved records are listed below and can be exported to CSV."
    )
    with st.expander("Naming convention"):
        st.markdown(
            "| Segment | Rule |\n"
            "|---|---|\n"
            "| DDD | First three characters of the department |\n"
            "| LLL | First three characters of the location |\n"
            "| SSS | First three characters of the site |\n"
            "| NNN | Final IPv4 octet, formatted as three digits |"
        )
        st.caption(
            "Example: VDI / Hyderabad / HYD / 10.20.30.145 → `VDI-HYD-HYD-145`"
        )

    try:
        options = _load_options_cached(str(CONFIG_PATH))
    except ConfigError as exc:
        LOGGER.error("Configuration error: %s", exc)
        st.error(str(exc))
        st.stop()

    _render_sidebar(options)
    defaults = options["defaults"]
    _init_state(options, defaults)

    with st.form("hostname_form"):
        col_department, col_location, col_site = st.columns(3)
        department = col_department.selectbox(
            "Department",
            options["departments"],
            key="department",
            help="The first three characters are used as DDD.",
        )
        location = col_location.selectbox(
            "Location",
            options["locations"],
            key="location",
            help="The first three characters are used as LLL.",
        )
        site = col_site.selectbox(
            "Site",
            options["sites"],
            key="site",
            help="The first three characters are used as SSS.",
        )
        ip_address = st.text_input(
            "Server IPv4 address",
            key="ip_address",
            placeholder="10.20.30.145",
            help="Only IPv4 addresses are supported. The final octet becomes NNN.",
        )
        submitted = st.form_submit_button("Generate hostname", type="primary")

    if not st.session_state.get("result") and not st.session_state.get("error"):
        st.caption(
            "Nothing is saved automatically. Generate a hostname, review the "
            "local check, then save it explicitly."
        )

    if submitted:
        st.session_state["recorded"] = False
        st.session_state["save_error"] = None
        st.session_state["saved_record"] = None
        try:
            result = generate_hostname(department, location, site, ip_address)
        except HostnameError as exc:
            st.session_state["result"] = None
            st.session_state["error"] = str(exc)
            st.session_state["report"] = None
            st.session_state["check_error"] = None
            st.session_state["registry_empty"] = False
            LOGGER.info("Hostname generation rejected by input validation.")
        else:
            st.session_state["result"] = result
            st.session_state["error"] = None
            LOGGER.info("Hostname generated.")
            try:
                registry = load_registry(REGISTRY_PATH)
                st.session_state["report"] = check_duplicates(result, registry)
                st.session_state["registry_empty"] = registry.is_empty
                st.session_state["check_error"] = None
                LOGGER.info("Local duplicate check completed.")
            except RegistryError as exc:
                st.session_state["report"] = None
                st.session_state["registry_empty"] = False
                st.session_state["check_error"] = str(exc)
                LOGGER.warning("Local duplicate check unavailable: %s", exc)

    _render_result()
    _render_check()
    _render_save()
    _render_status()
    _render_history()
    st.button("Reset", on_click=_reset_form)


if __name__ == "__main__":
    main()
