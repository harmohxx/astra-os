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

The repository now includes Secure Boot / TPM 2.0 attestation tooling and
architecture ([docs/SECURE_BOOT_ATTESTATION.md](docs/SECURE_BOOT_ATTESTATION.md)),
application-level classification labels (`UNCLASSIFIED` through `SENSITIVE`),
a CIS/NIST SP 800-53 self-assessment tool (`astra-compliance`), a zero-secret
integration onboarding template (`runtime/env.template`), and a GitHub Actions
ISO build + QEMU BIOS/UEFI+`swtpm` boot verification workflow.

It still **cannot** substitute for:
- Independent government/military certification (Common Criteria, FIPS 140-3,
  FedRAMP, or accredited MLS hardware/kernel evaluation).
- Operator-supplied API keys, approved target scope (`ASTRA_AUTHORIZED_SCOPE`),
  and host resources for external platforms (Shodan, AIS, Wazuh, OpenCTI, MISP).
- Physical hardware UEFI PK/KEK/db enrollment or Microsoft third-party UEFI CA
  signing using operator-managed private keys/HSMs.

## Secure Boot, Attestation, and Compliance

```bash
# Inspect UEFI Secure Boot, TPM 2.0 PCR measurements, and measured files
python3 astra_ctl.py attest status
python3 astra_ctl.py attest create-baseline --output /etc/astra/attestation-baseline.json
python3 astra_ctl.py attest verify-baseline --baseline /etc/astra/attestation-baseline.json

# Run security baseline self-assessment (no certification claimed)
python3 astra_ctl.py compliance

# Check readiness of all external feeds and monitoring integrations
cp runtime/env.template /etc/astra/astra.env && chmod 600 /etc/astra/astra.env
python3 astra_ctl.py monitor doctor
bash tools/bootstrap_gov_stack.sh --env /etc/astra/astra.env --profile observability --dry-run
```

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
| Domain Awareness | ADSB.lol public ADS-B + authorized AIS API | Internet access; for ships set `ASTRA_AIS_API_URL`, `ASTRA_AIS_API_TOKEN`, and include that API host in `ASTRA_AUTHORIZED_SCOPE` |
| GhostTrack | `traceroute` | Install tool; `ASTRA_AUTHORIZED_SCOPE` |

### Saving collected observations

Domain Awareness only saves data when requested.  A saved snapshot includes the
source metadata, raw normalized records, SHA-256 payload hash, and hash-linked
audit entry; valid positions also appear in ASTRA Eye's offline map.  Create an
authorized local user first, then collect:

```bash
astra-services-ctl init
astra-services-ctl user-add bootstrap analyst intelligence-analyst
astra-domain-awareness --aircraft -1.2864 36.8172 --distance 100 --save --actor analyst
astra-eye --output "$HOME/Documents/ASTRA/tactical_map.html"
```

Saved feed data remains unverified reporting, not evidence of an aircraft or
ship's identity, location, or intent.  Export and independently verify source
records before relying on them operationally.

## Government monitoring suite

Additional scope-gated adapters and deployment templates are cataloged in
[`runtime/gov_monitoring_catalog.json`](runtime/gov_monitoring_catalog.json)
and [`runtime/docker-compose.gov-monitoring.yml`](runtime/docker-compose.gov-monitoring.yml).
None of these external platforms are bundled or claimed active until installed
or deployed and configured by the operator.

| App | Upstream GitHub | Category | Activation |
| --- | --- | --- | --- |
| Wazuh | `wazuh/wazuh` | SIEM / XDR | Install binary or set `WAZUH_API_URL`, `WAZUH_API_TOKEN`, `ASTRA_AUTHORIZED_SCOPE` |
| Velociraptor | `Velocidex/velociraptor` | EDR / DFIR | Install `velociraptor` |
| Falco | `falcosecurity/falco` | Runtime Security | Install `falco` |
| Sigma | `SigmaHQ/sigma` | Detection Rules | Install `sigma` CLI; optional `ASTRA_SIGMA_RULES_DIR` |
| OpenCTI | `OpenCTI-Platform/opencti` | Threat Intelligence | Set `OPENCTI_URL`, `OPENCTI_TOKEN`, `ASTRA_AUTHORIZED_SCOPE` |
| MISP | `MISP/MISP` | Threat Sharing | Set `MISP_URL`, `MISP_API_KEY`, `ASTRA_AUTHORIZED_SCOPE` |
| Arkime | `arkime/arkime` | Full PCAP / NSM | Install `capture` or set `ARKIME_VIEWER_URL`, `ASTRA_AUTHORIZED_SCOPE` |
| DFIR-IRIS | `dfir-iris/iris-web` | Case Management | Set `DFIR_IRIS_URL`, `DFIR_IRIS_API_KEY`, `ASTRA_AUTHORIZED_SCOPE` |
| Timesketch | `google/timesketch` | Forensic Timeline | Set `TIMESKETCH_URL`, `TIMESKETCH_TOKEN`, `ASTRA_AUTHORIZED_SCOPE` |
| Volatility 3 | `volatilityfoundation/volatility3` | Memory Forensics | Install `vol` |
| Trivy | `aquasecurity/trivy` | Vuln & SBOM | Install `trivy` |
| Kismet | `kismetwireless/kismet` | RF / Wireless | Install `kismet` or set `KISMET_URL`, `KISMET_API_KEY`, `ASTRA_AUTHORIZED_SCOPE` |
| OpenTAKServer | `brian7704/OpenTAKServer` | Tactical SA | Set `OPENTAK_URL`, `ASTRA_AUTHORIZED_SCOPE` |
| Observability | `prometheus/prometheus`, `grafana/grafana`, `netdata/netdata` | Metrics & Dashboards | Install binaries or set `PROMETHEUS_URL` / `GRAFANA_URL` / `NETDATA_URL`, `ASTRA_AUTHORIZED_SCOPE` |
| Suricata | `OISF/suricata` | Network IDS / IPS | Included in the Linux profile; configure only authorized capture interfaces and rules |
| osquery | `osquery/osquery` | Endpoint Visibility | Install the official osquery package; local read-only queries only |
| Zeek | `zeek/zeek` | Network Security Monitoring | Install Zeek and configure an authorized passive capture interface |

Inspect all monitoring apps from the CLI:

```bash
python3 astra_ctl.py monitor list
python3 astra_ctl.py monitor status
```
