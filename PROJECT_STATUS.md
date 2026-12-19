# Project status

Updated: 2026-12-19

| Area | Status | Evidence / next action |
| --- | --- | --- |
| Source audit | IN DEVELOPMENT | Kernel tree identified as Linux 7.0.13 ASTRA fork; no complete distribution found. |
| Version control baseline | BLOCKED | `astra-development` branch and staging baseline exist, but the first commit is blocked until the repository owner configures Git `user.name` and `user.email`. |
| Linux build environment | BLOCKED | Official Winget installs for Ubuntu 24.04 and Docker Desktop were started but are stalled awaiting Windows interactive completion/UAC or restart; Docker/QEMU/live-build remain unverified. |
| Kernel configuration | IMPLEMENTED | `arch/x86/configs/astra_defconfig` exists; runtime boot remains unverified. |
| Recovery initramfs | VERIFIED | Structural and runtime checks pass (32/32 checks pass in `astra_validator.py`); BusyBox shell, mount applet, console devices, and stub fallback verified. |
| Runtime adapters | TESTING | Source compiles; credentials/hardware and live integration tests remain required. |
| Local operational services | VERIFIED | SQLite authority, cases, evidence hashing/verification, report generation, GeoJSON import, incidents, and hash-linked audit chain passed 4 local unit tests. |
| Command status collector | VERIFIED | Read-only local CPU/load, memory where available, and storage metrics collector executed with actual Windows host data. |
| Defensive tool status | VERIFIED | Executed local tool inspection; all optional defensive tools are truthfully reported as not installed on this Windows host. |
| AI provider adapter | IMPLEMENTED | OpenAI-compatible client fails closed without approved endpoint/model; live provider verification requires operator configuration. |
| Local background API | VERIFIED | Loopback health API passed an in-process HTTP test; systemd installation into the Debian image remains unverified. |
| Unified control CLI (astra_ctl) | VERIFIED | Implemented `astra_ctl.py`; verified status, sentinel, audit, evidence hashing, feed dispatch, offline tactical map generation, and connect registry. |
| Open government feeds | VERIFIED | Implemented and verified adapters for CISA KEV (`threatmap.py`), USGS Seismic Hazards (`usgs_seismic.py`), NOAA/NWS Alerts (`noaa_alerts.py`), NASA GIBS (`godseye.py`), and ADS-B (`radar.py`). |
| Tactical Geospatial Engine (Eye) | VERIFIED | Implemented `applications/astra-eye/astra_eye.py`; offline-capable HTML/SVG tactical dashboard and GeoJSON export verified. |
| Hardware & Feed Registry (Connect) | VERIFIED | Implemented `applications/astra-connect/astra_connect.py`; sensor profiles for SDR, GPS, LoRa/Meshtastic, and public feeds verified. |
| OS Hardening Baseline & AppArmor | VERIFIED (source) | Added `system/security/nftables.conf`, `99-astra-hardening.conf`, `99-astra.rules`, and `apparmor/usr.lib.astra.astra_api.py`; installed via `040-astra-hardening.hook.chroot`. Runtime enforcement pending Linux ISO boot. |
| ASTRA Shield (firewall/Tor/MAC CLI) | VERIFIED | Added `applications/astra-sentinel/astra_shield.py`, `runtime/bin/astra-shield`, and `astra_ctl.py shield`; verified truthful tool checks and policy inspection. |
| Control Center Dashboard | VERIFIED | Added `applications/astra-command/astra_dashboard.py`, upgraded `astra_command.py` (real Windows memory/uptime/IPs) and `sentinel_status.py` (21 tools + Windows Firewall + hardening configs); static HTML snapshot verified. |
| Debian live ISO profile | IMPLEMENTED, NOT BOOT-VERIFIED | amd64 Debian Bookworm profile declares 72 packages across core, security, and Wine compatibility lists plus Windows-style dark XFCE taskbar & LightDM branding (`050-astra-desktop.hook.chroot`); ISO build and VM boot remain required. |
| Certification claims | NOT APPLICABLE | No certification is claimed. |

See `FEATURE_VERIFICATION.md` for source files, real data sources, commands,
actual test outcomes, and limitations for every current feature group.

## Next commands after WSL2/Docker installation

```bash
git init && git switch -c astra-development
git config user.name "Your Name"
git config user.email "you@example.org"
bash build/scripts/preflight.sh
docker build -f Dockerfile.astra --output type=local,dest=build_out .
python3 tools/astra_validator.py
bash tools/qemu_smoke_test.sh
```
