# Feature verification records

This register is the only source for completion status. `VERIFIED` means the
listed command succeeded in the current development environment; it does not
certify production, ISO, hardware, or external-service behavior.

## Local Authority, Investigate, Evidence, Eye, and Emergency storage

- **Status:** VERIFIED
- **Source:** `applications/astra-services/astra_services.py`, `astra_ctl.py`
- **Dependencies:** Python 3 standard library and SQLite (bundled with Python)
- **Installation:** no installation required for source-level test; planned live
  image packaging is not yet implemented.
- **Actual data source:** local operator-created records and imported local files.
- **Execution:** `python tests/unit/test_astra_services.py`
- **Expected/actual output:** `Ran 3 tests ... OK`.
- **Test result:** pass on 2026-10-31.
- **Limitations:** CLI authentication/session handling and system-service
  installation are not implemented. File mode protection is platform-dependent;
  use a dedicated evidence volume and OS ACLs in deployment.

## ASTRA Command local metrics

- **Status:** VERIFIED
- **Source:** `applications/astra-command/astra_command.py`
- **Dependencies:** Python 3 standard library.
- **Actual data source:** local OS APIs (`/proc` on Linux; standard OS/platform
  APIs otherwise).
- **Execution:** `python applications/astra-command/astra_command.py`
- **Expected/actual output:** JSON contains host platform and actual storage data;
  unsupported metrics are `null`.
- **Test result:** pass on Windows on 2026-10-31.
- **Limitations:** no desktop dashboard or service integration yet.

## Public and government open data adapters

- **Status:** VERIFIED (unit/parser tests passed)
- **Source:** `apps/godseye.py` (NASA GIBS), `apps/threatmap.py` (CISA KEV),
  `apps/radar.py` (ADSB.lol), `apps/usgs_seismic.py` (USGS Earthquake Hazards),
  `apps/noaa_alerts.py` (NOAA/NWS Emergency Alerts)
- **Dependencies/data sources:** Public HTTPS endpoints for NASA, CISA, USGS,
  NOAA, and ADSB.lol. No classified, restricted, or private systems are accessed.
- **Test procedure:** `python tests/unit/test_adapters_and_ctl.py`
- **Result:** 3 tests passed on 2026-10-31; verified mock ingestion, feature
  extraction, and filtering.
- **Limitations:** feeds use open public government and community APIs only;
  availability and network connectivity apply.

## ASTRA Unified Control CLI (astra_ctl)

- **Status:** VERIFIED
- **Source:** `astra_ctl.py`
- **Dependencies:** Python 3 standard library, SQLite
- **Capabilities:** single entrypoint for status collection, defensive tool audit,
  cryptographic tamper-evident hash chain verification, evidence hashing, and feed dispatch.
- **Execution:** `python astra_ctl.py status`, `python astra_ctl.py sentinel`,
  `python astra_ctl.py audit`, `python astra_ctl.py evidence hash <file>`
- **Test result:** pass on 2026-10-31 (verified host JSON metrics, defensive posture,
  SQLite audit hash-chain integrity, and SHA-256 evidence hashing).
- **Limitations:** runs with current user host permissions; containerized systemd
  service dispatch is pending Linux ISO packaging.

## Authorized-tool and credential adapters

- **Status:** BLOCKED
- **Source:** `apps/spiderfoot.py`, `harvester.py`, `sherlock.py`, `shodan.py`,
  `reverse.py`, `potatomesh.py`, `ghosttrack.py`.
- **Dependencies:** the named installed tool, approved target scope, credentials,
  or authorized connected hardware as applicable.
- **Actual test result:** commands fail closed when scope, tool, credential, or
  hardware is absent.
- **Limitations:** live integration cannot be verified without those operator
  supplied dependencies.

## Defensive tool status inspection

- **Status:** VERIFIED
- **Source:** `applications/astra-sentinel/sentinel_status.py`
- **Dependencies:** optional local executables: nft, auditctl, clamscan, lynis,
  osqueryi, suricata, and zeek.
- **Actual data source:** local executable discovery and command output.
- **Execution:** `python applications/astra-sentinel/sentinel_status.py`
- **Expected/actual output:** JSON reports each actual local state. On this
  Windows host all listed tools returned `not-installed`.
- **Test result:** pass on 2026-10-31.
- **Limitations:** this reports tool state only; it does not start scanners or
  monitoring services.

## AI provider adapter

- **Status:** IMPLEMENTED
- **Source:** `applications/astra-ai/astra_ai.py`
- **Dependencies:** an approved OpenAI-compatible endpoint, selected model, and
  operator-provided secret where required.
- **Actual data source:** configured provider response only.
- **Execution:** `ASTRA_AI_ENDPOINT=... ASTRA_AI_MODEL=... python astra_ai.py "..."`
- **Test result:** missing-configuration handling was verified on 2026-10-31;
  live provider response is blocked pending an approved endpoint and credential.
- **Limitations:** no secrets storage or provider connection exists on this host.

## Local background API & interactive Control Center

- **Status:** VERIFIED (in-process HTTP tests; systemd install pending ISO boot)
- **Source:** `applications/astra-services/astra_api.py`,
  `applications/astra-command/astra_dashboard.py`,
  `system/services/astra-services.service`
- **Dependencies:** Python 3 standard library; systemd is required only for the
  production unit.
- **Actual data source:** local SQLite record store, `astra_command`,
  `sentinel_status`, `astra_shield`, `astra_compliance`, `astra_attest`, and
  `astra_connect`.
- **Execution:** `python tests/unit/test_astra_api.py` and
  `python tests/unit/test_dashboard_proxy.py`
- **Expected/actual output:** authenticated REST endpoints (`v0.2`) and
  loopback same-origin dashboard proxy pass RBAC, clearance, CRUD, GeoJSON,
  audit, and logout revocation checks.
- **Limitations:** production systemd installation is pending Debian ISO boot;
  both endpoints are loopback-only by design (`127.0.0.1:8765` / `:8787`).

## Tactical Geospatial Engine (Eye)

- **Status:** VERIFIED
- **Source:** `applications/astra-eye/astra_eye.py`
- **Dependencies:** Python 3 standard library
- **Actual data source:** local SQLite `geo_records` and `emergency_incidents`.
- **Execution:** `python astra_ctl.py map --output runtime/test_map.html`
- **Expected/actual output:** generates an offline-first HTML/SVG tactical dashboard
  with coordinate grid, incident priority coding, and GeoJSON export.
- **Test result:** pass on 2026-10-31 (verified in `tests/unit/test_adapters_and_ctl.py`).

## Hardware & Feed Registry (Connect)

- **Status:** VERIFIED
- **Source:** `applications/astra-connect/astra_connect.py`
- **Dependencies:** Python 3 standard library
- **Capabilities:** manages device parameters and operational state for SDR (RTL-SDR
  ADS-B), GPS receivers, LoRa/Meshtastic mesh nodes, and open government feeds.
- **Execution:** `python astra_ctl.py connect list`, `python astra_ctl.py connect toggle gps_serial enable`
- **Test result:** pass on 2026-10-31 (verified profile persistence and state toggling).

## Bootable ASTRA distribution / ISO

- **Status:** SOURCE PROFILE IMPLEMENTED; BUILD/BOOT BLOCKED
- **Source:** `build/live-build`, `Dockerfile.astra`, `build_astra.sh`.
- **Included profile:** XFCE desktop, NetworkManager, local ASTRA API, Command,
  Sentinel, Connect, Eye, God's Eye desktop launchers, and bundled offline map
  imagery. `python tools/validate_live_profile.py` validates that every desktop
  entry has an installed launcher and required desktop packages are declared.
- **Dependencies:** verified Linux/WSL2 host, Docker daemon, `live-build`, QEMU,
  BusyBox, and sufficient disk/RAM.
- **Test procedure:** `bash build/scripts/preflight.sh`, build ISO, then boot and
  install only in QEMU.
- **Actual test result:** not run; current Windows environment lacks the required
  verified toolchain.

## Windows development-host provisioning

- **Status:** BLOCKED
- **Dependencies:** interactive Windows installer completion/UAC and possibly a
  reboot for Ubuntu 24.04 LTS and Docker Desktop.
- **Attempted procedure:** official Winget installs were launched for
  `Canonical.Ubuntu.2404` and `Docker.DockerDesktop` after package hash
  verification.
- **Actual result:** installers remained active without spawning their package
  installers or making log progress; Docker is not available on PATH.
- **Next action:** complete or cancel the visible Windows installer/UAC flows,
  reboot if requested, then run `bash build/scripts/preflight.sh` from Ubuntu.
