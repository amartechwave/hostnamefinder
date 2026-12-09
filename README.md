# LogicMonitor Hostname Generator

A lightweight, local-first Python application for infrastructure administrators to generate server hostnames consistently and check them against a local registry.

> **Current direction:** Python + Streamlit. The initial application does not require Node.js, npm, React or a separate JavaScript frontend.

## Quick start — run and see the application

Everything runs locally in Python. No Node.js, npm or separate frontend is required.

### 1. Open PowerShell in the project folder

```powershell
cd "C:\Users\tamaranadhareddy\OneDrive - TECHWAVE\Desktop\MyProjects\hostname_generator"
```

### 2. Install the dependencies (once)

```powershell
python -m pip install -r requirements.txt
```

`streamlit` is required to run the app; `pytest` is only needed for the tests.

### 3. Start the application

```powershell
python -m streamlit run app.py
```

Expected terminal output (the port and network address may differ):

```text
  You can now view your Streamlit app in your browser.

  Local URL: http://localhost:8501
  Network URL: http://192.168.0.10:8501
```

### 4. Open it in the browser

- Streamlit normally opens `http://localhost:8501` automatically.
- If it does not, open that URL manually.
- If port 8501 is already in use, run
  `python -m streamlit run app.py --server.port 8502`
  and open `http://localhost:8502`.

### 5. Try the first flow

1. Keep the defaults (**VDI / Hyderabad / HYD / 10.20.30.145**) or select your own values.
2. Click **Generate hostname** → the page shows `VDI-HYD-HYD-145`.
3. Review **Local duplicate check** → with an empty registry you will see
   “No duplicate hostname or IP found in the local registry.”
4. Click **Save to local registry** → the status becomes **Recorded** and the
   entry appears under **Local registry**.
5. Use the copy icon on the code block to copy the hostname, and
   **Download CSV** to export the saved records.

### 6. Stop the application

Press `Ctrl+C` in the PowerShell window running Streamlit.

> `data/hostname_registry.json` is local and excluded from Git. If it is
> missing, the app treats the registry as empty; it is created on the first
> successful save.

### Run the automated tests

```powershell
python -m pip install pytest
python -m pytest -v
```

### Validate the registry CSV

```powershell
python validate_csv.py data/hostname_registry.example.csv
# or, for the real local registry after saves:
python validate_csv.py data/hostname_registry.csv
```

The command exits with code 0 when the CSV is valid and 1 when it is missing or invalid (suitable for CI).

Detailed setup, virtual-environment notes and troubleshooting are in
Section 7 and Section 12.

## 1. Purpose

During server builds, administrators commonly assemble hostnames manually from department, location, site and the server's IPv4 address. This application automates that repeatable step and helps identify duplicate hostnames or IP addresses before a record is saved.

The application is a helper for hostname generation and checking. It does **not** provision servers, allocate IP addresses, change DNS, or create/modify LogicMonitor devices.

## 2. Hostname naming convention

The agreed format is:

```text
DDD-LLL-SSS-NNN
```

| Segment | Meaning | Rule |
|---|---|---|
| DDD | Department | First three characters |
| LLL | Location | First three characters |
| SSS | Site | First three characters |
| NNN | IPv4 suffix | Final IPv4 octet, formatted to three digits |

Text inputs are trimmed and converted to uppercase. Segments are separated by hyphens.

### Example

| Input | Value |
|---|---|
| Department | VDI |
| Location | Hyderabad |
| Site | HYD |
| Server IP | 10.20.30.145 |

Generated hostname:

```text
VDI-HYD-HYD-145
```

Additional suffix examples:

| Server IP | Suffix |
|---|---|
| 10.20.30.7 | 007 |
| 10.20.30.45 | 045 |
| 10.20.30.145 | 145 |

### Validation and collision rules

- Validate addresses as IPv4 using Python's standard-library `ipaddress` module.
- Reject invalid addresses, blank text values and department/location/site values shorter than three characters.
- Do not invent missing characters or silently change the naming format.
- Compare hostnames case-insensitively.
- Check both the generated hostname and the complete IP address against local records.
- The final octet is not globally unique. For example, `10.20.30.145` and `10.20.40.145` both have suffix `145`. If the other hostname segments are the same, the application must report a hostname conflict.
- Never silently select another suffix to avoid a collision.

## 3. Main workflow

1. Open the Streamlit application.
2. Select a department, location and site.
3. Enter the server IPv4 address.
4. Generate the hostname.
5. Review validation and local duplicate-check results.
6. If there is no conflict, explicitly save/record the hostname when that feature is available.
7. Copy the hostname for use during server provisioning.

The application distinguishes between:

- **Generated:** the hostname has been calculated.
- **Checked:** local duplicate checks have been performed.
- **Recorded:** the administrator explicitly saved the entry successfully.

A hostname shown on screen is not automatically reserved or recorded.

## 4. Technology stack

### Initial implementation

| Layer | Technology |
|---|---|
| Language/runtime | Python 3.15.2 (current development environment) |
| UI | Streamlit |
| IPv4 validation | Python standard library: `ipaddress` |
| Initial local data | JSON and CSV |
| Tests | pytest |
| Logging | Python `logging` |
| Version control | Git / GitHub |

The UI and application logic are written in Python. No Node.js, npm, React or Vite setup is required.

### Planned, optional enhancements

| Component | When it may be added |
|---|---|
| SQLite | If structured persistence or concurrent access requires it |
| FastAPI + Pydantic | If a separate API is needed by another client or service |
| Docker | After local application behavior is stable |
| GitHub Actions | After automated tests are established |
| LogicMonitor REST API | Later read-only device lookup and verification |
| LLM-assisted suggestions | Optional future assistance, never the authority for hostname rules |

These items are not prerequisites for the initial release. Do not treat a planned feature as implemented until it has been built and tested.

## 5. Project structure

The initial structure is intentionally small and may evolve as features are added.

```text
hostname-generator/
├── app.py
├── config_loader.py
├── hostname_service.py
├── duplicate_checker.py
├── registry_store.py
├── config/
│   └── inputs.json
├── data/
│   ├── hostname_registry.example.json
│   └── hostname_registry.json
├── tests/
│   ├── test_config_loader.py
│   ├── test_hostname_service.py
│   ├── test_duplicate_checker.py
│   └── test_registry_store.py
├── pytest.ini
├── requirements.txt
├── .gitignore
├── .env.example
├── DEVELOPMENT_PROMPT.md
└── README.md
```

`data/hostname_registry.example.json` is a committed empty template. The real
`data/hostname_registry.json` is excluded from Git because it may contain
internal infrastructure details.

Do not create empty modules or folders before they are needed. Keep real registry data and infrastructure-sensitive information out of source control.

## 6. Prerequisites

- Windows 10/11 or another supported Python environment.
- Python installed and available as `python`.
- pip available through `python -m pip`.
- Streamlit installed in the project's virtual environment.

The current development machine reports Python 3.15.2. Confirm package compatibility in that environment when installing dependencies.

## 7. Setup on Windows PowerShell

Open PowerShell and change to the project directory:

```powershell
cd "D:\path\to\hostname-generator"
```

Check Python and pip:

```powershell
python --version
python -m pip --version
```

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install project dependencies after `requirements.txt` is created:

```powershell
python -m pip install -r requirements.txt
```

If Streamlit is not yet listed in the requirements file and you are setting up the initial prototype, install it in the active virtual environment:

```powershell
python -m pip install streamlit
```

Run the application from the project root:

```powershell
python -m streamlit run app.py
```

Streamlit will display a local URL in the terminal. Open that URL in your browser.

To verify Streamlit is installed:

```powershell
python -m streamlit --version
```

> Use the project's virtual environment for dependencies. Do not install packages globally unless there is a specific reason.

## 8. Configuration and local data

The initial version uses local configuration and registry files.

- `config/inputs.json` — default/prefilled input values for department,
  location, site and server IP (editable outside the code).
- `data/hostname_registry.json` — locally recorded hostname/IP entries.
- `data/hostname_registry.csv` — CSV copy kept in sync on every successful save (local, gitignored).
- `data/hostname_registry.example.json` / `data/hostname_registry.example.csv` — committed empty/example templates; copy to create a fresh local registry.
- `validate_csv.py` — validates a registry CSV (used locally and later in CI).

The application should handle missing, malformed or inaccessible files with a clear message. It must not silently discard existing records. Keep sample data distinct from real registry data. When saving, the record is validated and the JSON + CSV are only written after the CSV passes validation.

Input defaults are loaded from `config/inputs.json`. If the file is missing,
the app still starts with empty inputs. Malformed configuration stops the app
with a clear message instead of guessing.

A missing registry file is treated as an empty registry (first run). Malformed
JSON, invalid hostname/IP entries and read errors are reported clearly, and
hostname generation continues to work even when duplicate checking is
unavailable.

A record should be written only after the administrator explicitly chooses to save it and the save operation succeeds. Writes are atomic (temporary file plus replace), conflicting or duplicate hostnames are rejected at save time, and a failed save is never reported as recorded.

## 9. Testing

Install the test dependency in the project's virtual environment:

```powershell
python -m pip install pytest
```

Run tests from the project root:

```powershell
python -m pytest -v
```

Minimum test coverage should include:

1. Reference input produces `VDI-HYD-HYD-145`.
2. Final octets 7 and 45 are formatted as `007` and `045`.
3. Invalid IPv4 and IPv6 inputs are rejected.
4. Empty or too-short department/location/site values are rejected.
5. Whitespace is trimmed and output is uppercase.
6. Existing hostname and existing full IP are detected.
7. Different IPs with the same final octet produce a hostname collision when the other segments match.
8. Duplicate comparisons are case-insensitive.
9. Missing/malformed registry files and read/write errors are handled safely.
10. Failed saves are not reported as successful records.

## 10. Security and operational considerations

- Do not hardcode LogicMonitor credentials, API tokens or other secrets.
- Do not commit `.env` files, local registry data or sensitive infrastructure details.
- Use least-privilege credentials if an external integration is introduced.
- Avoid logging credentials, tokens or sensitive infrastructure details.
- Show clear user-facing errors without exposing stack traces or secrets.
- Keep LogicMonitor integration isolated from the core hostname-generation logic.
- Local generation and local duplicate checks must continue to work if LogicMonitor is unavailable.
- Do not send infrastructure data to an external LLM without explicit approval and a security review.

## 11. Current implementation status

This document describes the intended application and staged development plan. Update this section as work is completed; do not mark a feature complete until it has been implemented and verified.

| Capability | Status |
|---|---|
| Agreed naming convention | Defined |
| Python + Streamlit direction | Selected |
| Streamlit UI | Implemented — Phase 1 (inputs, generate, copy, reset, error messages) |
| Hostname-generation service | Implemented — verified by automated tests |
| Duplicate checking | Implemented — read-only local checks verified |
| Input defaults in config | Implemented — editable `config/inputs.json` (not hardcoded in code) |
| Local history and save | Implemented — explicit save, atomic JSON+CSV write, CSV validation, search and CSV export verified |
| Automated tests | Implemented — Phase 2–4, 80+ pytest tests + CSV validator CLI |
| SQLite | Optional future phase |
| FastAPI API | Optional future phase |
| Docker | Future phase |
| GitHub Actions | Future phase |
| LogicMonitor lookup/verification | Future phase |
| LLM-assisted suggestions | Optional future phase |

## 12. Troubleshooting

### `python` is not recognized

Confirm Python is installed and available on PATH. Reopen PowerShell after installation and run:

```powershell
python --version
```

### `No module named streamlit`

Activate the project's virtual environment and install dependencies:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Or, for the initial prototype:

```powershell
python -m pip install streamlit
```

### Streamlit command is not found

Run Streamlit as a Python module:

```powershell
python -m streamlit run app.py
```

### Virtual environment activation is blocked

Use the project's Python executable directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

This avoids changing machine-wide PowerShell execution policy.

## 13. Development guide

`DEVELOPMENT_PROMPT.md` is the companion master instruction for incremental implementation. It defines the mandatory task sequence, code quality rules, validation cases and stop-for-confirmation workflow.

Build and verify the Streamlit/local workflow first. Add optional storage, API, container, CI/CD and LogicMonitor capabilities only in their planned phases.
