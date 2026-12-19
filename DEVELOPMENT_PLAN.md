# Development plan

## Phase 1 — source audit: IN DEVELOPMENT

Audit documentation exists, but Phase 1 cannot be verified until a Git baseline
and backup are created. The root currently has no Git repository.

## Phase 2 — constrained development environment: BLOCKED

This Windows workspace currently exposes Bash but no verified Docker, QEMU, or
working Linux build environment. Install WSL2 Ubuntu or a Linux VM, Docker
BuildKit, QEMU, Git, and the documented build dependencies before kernel/ISO
work.

## Phase 3 — OS foundation: NOT STARTED

Use Debian stable, live-build, systemd, and a minimal XFCE/LXQt profile. Build
incrementally and test only in a VM. Do not modify physical disks.

## Phases 4–19: NOT STARTED

Branding, Command, Eye, Sentinel, Investigate, Evidence, Emergency, AI,
Authority, Connect, package catalogue, hardening, optimization, testing,
installer/ISO, and release remain gated on the prior phases.

## Application foundation: IN DEVELOPMENT

The local service library now provides auditable records and role checks for
later Authority, Investigate, Evidence, Eye, and Emergency modules. It is not
yet installed into the live image or exposed through an authenticated system
service, so those phases remain unverified.
