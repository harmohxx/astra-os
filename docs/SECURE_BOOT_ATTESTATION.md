# ASTRA OS Secure Boot & TPM 2.0 Attestation Architecture

> [!NOTE]
> This document defines the technical Secure Boot, measured boot, and TPM 2.0
> attestation architecture implemented in ASTRA OS. Repository code provides
> operator-run key generation, EFI/UKI signing, runtime measurement, golden
> baseline verification, and QEMU/OVMF + `swtpm` testing. **Production hardware
> enrollment, Microsoft third-party UEFI CA signing, and formal hardware
> accreditation require operator-managed HSM/private keys and target hardware.**

## 1. Threat Model & Goals

| Goal | Mechanism |
| --- | --- |
| Prevent unauthorized bootloaders/kernels | UEFI Secure Boot (PK → KEK → db) + `sbsign` signatures + `sbverify` validation |
| Detect boot-chain tampering | TPM 2.0 measured boot (PCRs 0, 2, 4, 7, 8, 9, 11, 14) |
| Verify runtime configuration integrity | `astra-attest` SHA-256 manifest covering kernel, config, AppArmor, nftables, sysctl, auditd, and ASTRA binaries |
| Revoke compromised keys/loaders | UEFI `dbx` forbidden signature database updates |
| Keep secrets out of source control | All private keys generated locally outside Git (`.gitignore`d) |

## 2. UEFI Key Hierarchy

```
Platform Key (PK) — Root of trust, self-signed by platform owner
  └── Key Exchange Key (KEK) — Authorizes db and dbx updates
        ├── Signature Database (db) — Authorized EFI signing certificates (ASTRA DB key)
        └── Forbidden Database (dbx) — Revoked hashes and compromised certificates
```

1. **Generate operator keys** (run offline on a trusted workstation):
   ```bash
   bash tools/secure_boot/generate_keys.sh /secure/astra-sb-keys
   ```
   Produces RSA-4096 / SHA-256 keypairs (`PK`, `KEK`, `db`, `release`) and UEFI
   signature lists (`.esl`) plus signed EFI variable update payloads (`.auth`)
   when `efitools` (`cert-to-efi-sig-list`, `sign-efi-sig-list`) is installed.

2. **Sign the boot chain** (GRUB, shim, kernel, or Unified Kernel Image):
   ```bash
   bash tools/secure_boot/sign_boot_chain.sh \
     --key /secure/astra-sb-keys/db.key \
     --cert /secure/astra-sb-keys/db.crt \
     --in build_out/vmlinuz-astra \
     --out build_out/vmlinuz-astra.efi
   ```
   Supports optional UKI bundling (kernel + initramfs + cmdline + `.osrel`) via
   `objcopy` when building a single signed EFI artifact.

3. **Verify signatures** before flashing or booting:
   ```bash
   sbverify --cert /secure/astra-sb-keys/db.crt build_out/vmlinuz-astra.efi
   ```

## 3. Measured Boot PCR Register Map

| PCR | Measured Component | Verification Purpose |
| --- | --- | --- |
| PCR 0 | Core system firmware (SRTM/BIOS/UEFI) | Firmware integrity |
| PCR 2 | Option ROMs / UEFI drivers | Peripheral driver integrity |
| PCR 4 | Boot manager / EFI bootloader (shim/GRUB/UKI) | Bootloader integrity |
| PCR 7 | Secure Boot state & enrolled keys (PK/KEK/db/dbx) | Secure Boot policy enforcement |
| PCR 8 | GRUB commands & kernel command line | Boot arguments integrity |
| PCR 9 | Initramfs & files read by GRUB | Initramfs integrity |
| PCR 11 | Unified Kernel Image (UKI) sections | UKI integrity (when using `systemd-stub`) |
| PCR 14 | MOK / shim state (when shim is used) | Machine Owner Key policy |

## 4. Runtime Attestation Flow (`astra-attest`)

`applications/astra-attest/astra_attest.py` (invoked via `astra-attest` or
`astra_ctl.py attest`) performs:

1. **UEFI Secure Boot Inspection**: reads `/sys/firmware/efi/efivars/SecureBoot-*`
   (or `mokutil --sb-state` fallback) and truthfully reports `enabled`,
   `disabled`, `setup_mode`, or `unavailable` (non-UEFI / Windows / container).
2. **TPM 2.0 Inspection**: checks `/dev/tpmrm0` / `/dev/tpm0`, queries
   `tpm2_getcap` and `tpm2_pcrread sha256:...` when installed and accessible.
3. **File & Policy Integrity Hashing**: computes deterministic SHA-256 digests
   of kernel artifacts, ASTRA runtime binaries, and `/etc/astra/security/*`
   policy files (or repo equivalents during development).
4. **Golden Baseline Creation & Verification**:
   ```bash
   astra-attest collect --output attestation.json
   astra-attest create-baseline --output /etc/astra/attestation-baseline.json
   astra-attest verify-baseline --baseline /etc/astra/attestation-baseline.json
   ```
   Optional HMAC-SHA256 sealing via `ASTRA_ATTEST_HMAC_KEY` protects baseline
   files against silent local modification. Verification **fails closed**
   (non-zero exit code) on any PCR mismatch, Secure Boot downgrade, or file
   hash drift.
5. **Boot-Time Enforcement**: `system/services/astra-attest.service` runs on
   boot, records an attestation snapshot to `/var/lib/astra/attestation/`, and
   validates against `/etc/astra/attestation-baseline.json` when present.

## 5. Key Rotation & Revocation

1. Generate a new `db` keypair (`db_next.key` / `db_next.crt`) signed by `KEK`.
2. Append `db_next.crt` to UEFI `db` before rolling out newly signed kernels.
3. After all devices migrate, add the superseded certificate or compromised EFI
   hashes to `dbx` via `sign-efi-sig-list` signed by `KEK`.
4. Re-generate the attestation golden baseline after legitimate firmware or
   kernel updates and record the change in the hash-linked audit log.

## 6. Automated VM Verification

Use `tools/secure_boot/qemu_secure_boot_test.sh` on a Linux host with
`qemu-system-x86_64`, `ovmf`, and optionally `swtpm` to verify UEFI boot and
software TPM 2.0 PCR measurements end to end without physical hardware.
