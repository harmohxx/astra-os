# ASTRA OS

ASTRA OS is an experimental x86_64 Linux-kernel fork with a small ASTRA LSM and
a bootable BusyBox recovery initramfs. It is **not** certified, military-grade,
or a complete general-purpose distribution.

## What is implemented

- Kernel branding and an `astra_defconfig` hardening profile.
- Sentinel LSM hooks for ptrace and mount capability checks, plus execution and
  fork logging. This is not a multi-level-security implementation.
- A deterministic recovery initramfs containing BusyBox, `/bin/sh`, mount and
  inspection applets, and `/dev/console`, `/dev/null`, and `/dev/tty`.
- Python adapters for real public feeds, installed OSINT/reverse-engineering
  tools, the Shodan API, and Meshtastic radios. They require a full userland,
  credentials/hardware where applicable, and explicitly authorized targets.

Read [THREAT_MODEL.md](THREAT_MODEL.md) and [SECURITY.md](SECURITY.md) before
using or evaluating the project.

## Build

### Docker (recommended)

```bash
docker build -f Dockerfile.astra --output type=local,dest=build_out .
```

This produces `vmlinuz-astra`, `astra_initramfs.cpio.gz`,
`astra-kernel.config`, and `SHA256SUMS`.

### Native Linux

Install `build-essential bc bison flex libelf-dev libssl-dev python3
busybox-static`, then run:

```bash
chmod +x build_astra.sh
./build_astra.sh
```

Set `ASTRA_BUSYBOX=/path/to/busybox` when BusyBox is in a non-standard path.

## Verify and boot-test

```bash
python3 tools/astra_validator.py
tools/qemu_smoke_test.sh
```

The smoke test requires `qemu-system-x86_64` and checks that the recovery image
reaches its ready banner. It does not prove kernel security properties.

## Scope and limitations

The repository does not yet provide a signed release, trusted-key enrollment,
TPM attestation, a formal MLS policy, a desktop, containers, hardware drivers,
or integrations with external intelligence services. Those items require
separate design, credentials, hardware, and independent security assessment.

## Runnable integrations

The [runtime image](runtime/README.md) provides non-root, scope-gated adapters
for one-host Shodan lookups, traceroute, ELF inspection, and the public CISA KEV
feed. Release artifacts can be inventoried and signed with an operator-managed
OpenPGP key using `tools/sign_release.sh`.

## Application activation

| App | Real backend | Required activation |
| --- | --- | --- |
| God's Eye | NASA GIBS / Worldview | Internet access |
| Threat Map | CISA KEV | Internet access |
| SpiderFoot | `sf.py` | Install SpiderFoot; `ASTRA_AUTHORIZED_SCOPE` |
| theHarvester | `theHarvester` | Install tool; `ASTRA_AUTHORIZED_SCOPE` |
| Sherlock | `sherlock` | Install tool; `ASTRA_AUTHORIZED_HANDLES` |
| Shodan | Shodan Host API | `SHODAN_API_KEY`; `ASTRA_AUTHORIZED_SCOPE` |
| Reverse | `readelf`, optional `r2` | Install tools; local input file |
| PotatoMesh | Meshtastic CLI | Install CLI and connect authorized radio |
| Radar | ADSB.lol public feed | Internet access |
| GhostTrack | `traceroute` | Install tool; `ASTRA_AUTHORIZED_SCOPE` |
