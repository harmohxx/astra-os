# Project status

Updated: 2026-12-26

| Area | Status | Evidence / next action |
| --- | --- | --- |
| Source audit | IN DEVELOPMENT | Kernel tree identified as Linux 7.0.13 ASTRA fork; Git baseline active on `astra-development` (`harmohxx/astra-os`). |
| Linux build environment | BLOCKED (local Windows host) | Docker, `live-build`, and QEMU are not installed locally on Windows; GitHub Actions workflows build both the ISO and custom kernel `.deb` in `debian:bookworm`. |
| Custom kernel `.deb` & APT repo | IMPLEMENTED | `tools/build_kernel_deb.sh`, `tools/build_apt_repo.sh`, `.github/workflows/build-kernel-deb.yml`, and `astra.list.template` ready; optional `include_custom_kernel` toggle wired into `build-iso.yml`. |
| Recovery initramfs | VERIFIED | Structural and runtime checks pass (`astra_validator.py`); BusyBox shell, mount applet, console devices, and stub fallback verified. |
| Local operational services & REST API v0.2 | VERIFIED | `astra_services.py` + `astra_api.py` provide authenticated endpoints for sessions/logout, cases, timeline, incidents, entities, GeoJSON, collections, audit logs, Shield, and Compliance with RBAC and clearance enforcement. |
| Control Center interactive UI | VERIFIED | `astra_dashboard.py` serves a tabbed offline-first web app (`Overview`, `Hardening & Tools`, `Shield & Firewall`, `Compliance & Attest`, `Cases & Records`, `Tactical Map`, `Connect`) with same-origin loopback API proxy (`127.0.0.1:8765`). |
| Debian live ISO profile (166 packages) | VALIDATED (source); CI BUILD READY | `validate_live_profile.py` passes (166 packages): XFCE + `Papirus-Dark` + `Inter`, Plymouth silent boot splash, direct-to-Calamares autostart, BitLocker/RST/EFI preflight warnings, `zstd` squashfs/initramfs, `shim-signed`/`grub-efi-amd64-signed`, `Synaptic`, `Timeshift`, `zram`, `LibreOffice`, `VLC`, `wine`/`winetricks`, `astra-extras`, and hardware firmware/microcode. |
| ISO structural & QEMU boot checks | WIRED | `tools/secure_boot/qemu_secure_boot_test.sh` checks ISO layout via `xorriso`, flags kernel panics/Oops, and boots BIOS and UEFI+`swtpm`. |
| Certification / production keys | NOT APPLICABLE | No government/military certification, operator API keys, or HSM/Microsoft UEFI CA signing keys are included. |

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
