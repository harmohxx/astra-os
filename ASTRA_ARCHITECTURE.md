# ASTRA architecture

## Audited baseline

The repository contains a customized Linux 7.0.13 source tree for x86_64 plus
an ASTRA defconfig and Sentinel LSM. It does not contain a bootloader,
distribution userspace, package repository, installer, desktop environment, or
complete root filesystem.

## Selected foundation

ASTRA will use Debian stable userspace with systemd and XFCE/LXQt as a
lightweight desktop. The ASTRA kernel remains a separately built package.
Debian live-build is the planned ISO mechanism; a BusyBox initramfs remains a
recovery component, not the desktop OS.

## Modular components

1. **Core:** kernel, bootloader, systemd, networking, package management.
2. **Command:** local dashboard backed by real `/proc`, systemd, and audit data.
3. **Eye:** offline-capable GeoJSON/SQLite mapping and authorized data imports.
4. **Sentinel:** configurable defensive integrations, disabled by default.
5. **Investigate/Evidence/Emergency:** SQLite-backed modules with role checks and
   tamper-evident audit records.
6. **AI/Connect/Authority:** optional provider adapters, integration registry,
   and backend-enforced roles.

No component may claim a live external connection, certification, or hardware
capability without successful runtime verification.
