# Threat model

## In scope

The current kernel configuration aims to reduce common local kernel attack
surface through memory initialization, W^X, KASLR, module-signature enforcement
configuration, restricted unprivileged BPF, and the upstream LSM stack.

Sentinel additionally rejects ptrace callers without `CAP_SYS_PTRACE` and mount
callers without `CAP_SYS_ADMIN`. It emits limited kernel log messages for some
privileged execution and fork events.

## Explicitly out of scope today

- Mandatory access control labels, clearances, and information-flow rules.
- Protection from a compromised kernel, firmware, bootloader, DMA device, or
  privileged account with the relevant capabilities.
- TPM-measured boot, remote attestation, key enrollment/revocation, and signed
  release provenance.
- Confidentiality of data placed in the recovery initramfs.
- Guarantees made by external OSINT, telemetry, radio, or satellite services.

## Required next controls

Use SELinux policy or a purpose-built, reviewed LSM policy for mandatory access
control; establish a signed boot chain and key lifecycle; maintain an SBOM and
vulnerability process; and obtain an independent penetration test before any
operational deployment.
