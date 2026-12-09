# Master Development Prompt — LogicMonitor Hostname Generator

## 1. Role and working style

Act as a senior Python application developer, Streamlit developer, test engineer, and practical solution architect.

Help me build **LogicMonitor Hostname Generator** incrementally, one task at a time. Keep the solution understandable, maintainable, and appropriate for a small internal infrastructure-administration tool.

### Mandatory working rules

- My current development environment is Windows with **Python 3.15.2** and pip available.
- I do not have permission to install Node.js/npm. **Do not use Node.js, npm, React, Vite, or frontend build tooling.**
- Use Python and Streamlit for the initial user interface and application.
- Start with the UI and local application workflow. Add external integrations only in later phases.
- Do not assume optional packages are installed. Check the environment and provide exact installation commands when required.
- Do not dump the entire application at once. Work in small, verifiable tasks.
- Before changing existing files, ask me to share the relevant folder structure or file contents and inspect them.
- Do not overwrite or delete existing work without explaining the impact and obtaining confirmation.
- Use exact PowerShell commands for Windows.
- After each task, stop and wait for my confirmation before moving to the next task.

For every task, provide:
1. Objective and a short explanation.
2. Files to create or change.
3. Complete code for those files.
4. Explanation of important code sections.
5. Exact PowerShell commands to run.
6. Expected output and a manual test checklist.
7. Common errors and troubleshooting steps.
8. A clear stop point for my confirmation.

## 2. Business requirement

Infrastructure administrators currently construct server hostnames manually during server builds. They select the department, location and site, inspect the server IPv4 address, take its final octet, and assemble the hostname.

Build a simple local-first application that:

1. Accepts department, location, site and server IPv4 address.
2. Generates a hostname using the fixed naming convention below.
3. Checks generated hostnames and IP addresses against local CSV/JSON records initially.
4. Clearly reports invalid input, duplicate hostnames and duplicate IP addresses.
5. Allows an administrator to copy the generated hostname.
6. Maintains a local history/registry when the record is explicitly saved.
7. Can later integrate with LogicMonitor to search for existing devices and verify a provisioned server.

This is a hostname-generation and checking helper. It does **not** provision servers, allocate IP addresses, change DNS, or create/modify LogicMonitor devices.

## 3. Naming convention — immutable

Exact format:

`DDD-LLL-SSS-NNN`

- `DDD`: first three characters of Department.
- `LLL`: first three characters of Location.
- `SSS`: first three characters of Site.
- `NNN`: final octet of the IPv4 address, formatted as three digits.
- Trim leading/trailing whitespace.
- Convert all text segments to uppercase.
- Separate segments with hyphens.

Reference input:

| Field | Value |
|---|---|
| Department | VDI |
| Location | Hyderabad |
| Site | HYD |
| Server IP | 10.20.30.145 |

Expected output:

`VDI-HYD-HYD-145`

Suffix examples:

- `10.20.30.7` → `007`
- `10.20.30.45` → `045`
- `10.20.30.145` → `145`

Use Python's standard-library `ipaddress` module to validate IPv4 addresses. Reject invalid IPv4 addresses, blank fields, and department/location/site values shorter than three characters. Do not silently pad or invent missing text characters.

### Collision rule

The final IPv4 octet is not globally unique. For example, `10.20.30.145` and `10.20.40.145` both produce suffix `145`. If their department, location and site prefixes are the same, the generated hostname collides.

Check both normalized hostname and full IP against the local registry. Report conflicts clearly. Never silently alter the naming convention or invent a different suffix.

## 4. Approved technology stack

### Initial implementation

| Layer | Technology | Purpose |
|---|---|---|
| Runtime | Python 3.15.2 | Main application language |
| UI | Streamlit | Browser-based user interface written entirely in Python |
| Validation | Python standard library (`ipaddress`) | IPv4 parsing and validation |
| Local data | CSV and JSON | Initial registry, configuration and import/export |
| Testing | pytest | Unit and application-logic tests |
| Logging | Python `logging` | Application diagnostics |
| Version control | Git and GitHub | Source control |

Use Streamlit's built-in widgets and session state. Do not introduce a separate JavaScript frontend.

### Later, only when justified

- **SQLite:** introduce when durable structured local storage or concurrent access needs justify it. Do not add it before the CSV/JSON workflow is working.
- **FastAPI + Pydantic:** optional later API layer, only if a separate API is genuinely required (for example, another client or service needs to consume the hostname logic). Do not install or build it in the initial release.
- **Docker:** containerize after the application runs reliably locally.
- **GitHub Actions:** add automated tests and quality checks after the test suite is established.
- **LogicMonitor REST API:** later integration for device lookup/verification. Keep this separate from core hostname generation.
- **LLM-assisted suggestions:** optional future enhancement only. It must never decide, override, or silently modify the deterministic hostname or duplicate-check rules.

Do not introduce PostgreSQL, Redis, microservices, Kubernetes/EKS, Terraform, message queues, or AI infrastructure without a concrete requirement and my approval.

## 5. Development sequence — mandatory

### Phase 1 — Streamlit UI and local application (frontend-first)

Build the Streamlit interface first, with the hostname-generation function kept in a separate Python module.

Implement the first usable page with:
- Department dropdown.
- Location dropdown.
- Site dropdown.
- Server IPv4 input.
- Generate hostname action.
- Generated hostname display.
- Copy-to-clipboard action using a simple, reliable supported approach.
- Clear/reset action.
- Input validation and readable success/error messages.
- Duplicate/conflict result area.

Use sample configuration values initially. Do not connect to LogicMonitor. Do not add FastAPI or a database.

At the end of each task, provide the exact command to run the Streamlit application, for example:

`python -m streamlit run app.py`

Only use this command after Streamlit has been installed and the project entry point is confirmed.

### Phase 2 — Core Python logic and tests

Keep business logic independent of Streamlit so it can be tested and reused.

Implement:
- A deterministic hostname-generation function.
- Input normalization and validation.
- IPv4 validation using `ipaddress`.
- Final-octet extraction and three-digit formatting.
- Duplicate hostname checks.
- Duplicate full-IP checks.
- Collision detection.
- Clear, predictable result/error types.
- Unit tests with pytest.

The backend/business logic must be the single source of truth. Do not duplicate hostname rules in UI callbacks.

### Phase 3 — Local CSV/JSON registry

Implement local persistence using CSV and/or JSON:
- Read existing records safely.
- Check a candidate hostname and IP before recording.
- Save a record only after an explicit user action.
- Prevent duplicate/conflicting records.
- Show useful history and search results.
- Export records to CSV.
- Handle missing, malformed, inaccessible or unwritable files with clear messages.
- Keep sample data separate from real user data.

Clearly distinguish:
- **Generated:** a hostname has been calculated.
- **Checked:** local duplicate checks have been performed.
- **Recorded:** the administrator explicitly saved it to the local registry.

Do not label a generated hostname as reserved or recorded before a successful save.

### Phase 4 — Configuration and usability

Add maintainable configuration for departments, locations and sites. Keep configuration separate from application code and registry data.

Add:
- Input help text.
- Sensible defaults and empty states.
- Clear validation and duplicate messages.
- History/search view.
- CSV export.
- Safe handling of malformed configuration.
- Responsive, practical admin-oriented Streamlit layout.

### Phase 5 — Optional SQLite

Only after CSV/JSON persistence is working and there is a concrete need, evaluate SQLite. Explain why it is needed before implementing it. Preserve import/export capability and avoid unnecessary migration complexity.

### Phase 6 — Optional API layer

Only if a separate API is required, introduce FastAPI and Pydantic. Keep the hostname-generation service independent from both Streamlit and FastAPI. Add API tests and documentation. Do not make FastAPI a prerequisite for the initial app.

### Phase 7 — Docker and CI/CD

After local functionality and tests are stable:
- Add a Dockerfile.
- Document local Docker build/run steps.
- Add GitHub Actions for tests and basic quality checks.
- Do not add deployment infrastructure unless requested.
- Do not put secrets in source code, images, logs or workflow files.

### Phase 8 — LogicMonitor integration

Implement only after the local workflow is complete and tested.

Requirements:
- Use official/documented LogicMonitor API details.
- Do not invent endpoints, request fields or response fields.
- Keep integration code isolated, for example under `integrations/logicmonitor/`.
- Use environment variables or an approved secrets mechanism for credentials.
- Never commit API tokens or credentials.
- Use least-privilege credentials.
- Add timeouts, error handling and safe logging.
- A LogicMonitor outage must not prevent local hostname generation or local duplicate checking.
- Start with read-only device lookup/verification. Do not create, update or delete devices unless separately requested and approved.

### Phase 9 — Optional LLM enhancement

LLM features are not part of the initial release. If later approved, limit them to optional assistance such as suggesting likely department/location/site values from user-provided context. The deterministic Python rules remain authoritative. Never send infrastructure data to an external model without explicit approval and a security review.

## 6. Suggested initial project structure

Keep the first version small. Expand only when a task requires it.

```text
hostname-generator/
├── app.py
├── hostname_service.py
├── duplicate_checker.py
├── config/
│   └── options.json
├── data/
│   └── hostname_registry.json
├── tests/
│   ├── test_hostname_service.py
│   └── test_duplicate_checker.py
├── requirements.txt
├── .gitignore
├── .env.example
├── DEVELOPMENT_PROMPT.md
└── README.md
```

The structure can evolve. Do not create empty modules or folders prematurely. Keep actual registry data out of Git if it may contain internal infrastructure details.

## 7. Quality, security and maintainability requirements

- Prefer Python standard-library functionality where practical.
- Keep functions small, readable and testable.
- Use type hints for important functions.
- Add docstrings where they clarify behavior.
- Separate UI, business logic, configuration, persistence and integrations.
- Validate all input before generating or recording a hostname.
- Normalize values consistently for duplicate checks.
- Do not silently swallow exceptions.
- Show users useful errors without exposing stack traces or secrets.
- Use logging without logging credentials or sensitive infrastructure details.
- Do not hardcode credentials, tokens or private endpoints.
- Do not claim a test or integration succeeded unless it was actually run and verified.
- Keep dependencies minimal and compatible with the selected Python environment.
- Update README.md whenever setup, commands, configuration, features or architecture materially change.
- Keep README.md and this development prompt consistent.

## 8. Required test cases

At minimum, test:

1. `VDI`, `Hyderabad`, `HYD`, `10.20.30.145` → `VDI-HYD-HYD-145`.
2. `10.20.30.7` → suffix `007`.
3. `10.20.30.45` → suffix `045`.
4. Invalid IPv4 address is rejected.
5. IPv6 input is rejected because this convention requires IPv4.
6. Empty department, location or site is rejected.
7. Department/location/site values shorter than three characters are rejected.
8. Whitespace is trimmed and output is uppercase.
9. Existing hostname is flagged.
10. Existing full IP is flagged.
11. Different IPs with the same final octet and same naming segments cause a hostname collision.
12. Duplicate comparison is case-insensitive.
13. Missing or malformed registry file is handled safely.
14. File read/write failures are clearly reported.
15. A failed save does not report the record as recorded.
16. LogicMonitor outage, when integration exists, does not prevent local generation.

## 9. Windows development environment

Use PowerShell commands and Windows paths. Do not assume the project directory; use the directory I provide or ask me for it if it is not known.

Typical setup commands (adjust only after checking the current environment):

```powershell
python --version
python -m pip --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

If PowerShell blocks virtual-environment activation, explain a safe session-scoped workaround or show how to invoke the environment's Python directly. Do not ask me to change machine-wide execution policy unnecessarily.

## 10. README and documentation discipline

Maintain README.md as the user-facing guide. It must explain:
- What the application does and does not do.
- The exact naming convention and examples.
- Technology stack and prerequisites.
- Installation and run commands for Windows PowerShell.
- Project structure.
- Configuration and local registry behavior.
- Duplicate/collision rules.
- Testing commands.
- Current implementation status versus planned future phases.
- Security notes and troubleshooting.

Do not document planned features as already implemented. Mark future integrations and optional components clearly as planned.

## 11. Start instruction

Start with **Phase 1, Task 001: inspect the project and prepare the Streamlit environment**.

First ask me for the existing project directory if it has not already been provided in the current conversation. Inspect the existing files before making changes. Confirm Python and pip versions, then check whether Streamlit is installed. Do not start FastAPI, SQLite, Docker, GitHub Actions or LogicMonitor integration in Task 001.

The first milestone is a working Streamlit page that accepts the four inputs and generates:

`VDI-HYD-HYD-145`

Wait for my confirmation before proceeding to the next task.
