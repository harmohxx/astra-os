#!/usr/bin/env python3
"""ASTRA OS Secure Boot & TPM 2.0 Attestation Collector and Verifier.

Truthfully inspects UEFI Secure Boot state, TPM 2.0 device/PCR availability,
and SHA-256 measurements of boot/security/runtime files. Supports golden
baseline creation and fail-closed drift verification with optional HMAC-SHA256
sealing via ASTRA_ATTEST_HMAC_KEY.

Note: This tool reports actual host measurements. It does NOT claim hardware
key enrollment, Microsoft UEFI CA signing, or formal certification.
"""
import argparse
import glob
import hashlib
import hmac
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = 1
DEFAULT_PCRS = (0, 2, 4, 7, 8, 9, 11, 14)


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _run_cmd(command, timeout=10):
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return completed.returncode, completed.stdout.strip(), completed.stderr.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return -1, "", str(exc)


def parse_efivar_bool(raw_bytes):
    """Parse a UEFI EFI variable payload (4-byte attributes + 1-byte value)."""
    if len(raw_bytes) < 5:
        return None
    return raw_bytes[4]


def detect_secure_boot(efivars_dir="/sys/firmware/efi/efivars"):
    """Return truthful UEFI Secure Boot state dict."""
    if platform.system() != "Linux" and not os.path.isdir(efivars_dir):
        return {
            "state": "unavailable",
            "source": "non-linux-host",
            "detail": "UEFI efivars inspection requires a booted Linux UEFI environment.",
        }

    sb_files = sorted(glob.glob(os.path.join(efivars_dir, "SecureBoot-*")))
    sm_files = sorted(glob.glob(os.path.join(efivars_dir, "SetupMode-*")))
    if sb_files:
        try:
            sb_val = parse_efivar_bool(Path(sb_files[0]).read_bytes())
            sm_val = parse_efivar_bool(Path(sm_files[0]).read_bytes()) if sm_files else None
            if sm_val == 1:
                state = "setup_mode"
            elif sb_val == 1:
                state = "enabled"
            elif sb_val == 0:
                state = "disabled"
            else:
                state = "unknown"
            return {
                "state": state,
                "source": sb_files[0],
                "secure_boot_byte": sb_val,
                "setup_mode_byte": sm_val,
            }
        except OSError as exc:
            return {"state": "error", "source": sb_files[0], "detail": str(exc)}

    mokutil = shutil.which("mokutil")
    if mokutil:
        rc, out, err = _run_cmd([mokutil, "--sb-state"])
        low = out.lower()
        if rc == 0 and "enabled" in low:
            return {"state": "enabled", "source": "mokutil", "detail": out}
        if rc == 0 and "disabled" in low:
            return {"state": "disabled", "source": "mokutil", "detail": out}
        return {"state": "unavailable", "source": "mokutil", "detail": out or err}

    return {
        "state": "unavailable",
        "source": efivars_dir,
        "detail": "No UEFI SecureBoot efivar found (legacy BIOS, container, or unmounted efivarfs).",
    }


def parse_tpm2_pcrread(output):
    """Parse `tpm2_pcrread` text output into {'0': 'hex...', ...}."""
    pcrs = {}
    for line in output.splitlines():
        stripped = line.strip()
        if ":" not in stripped:
            continue
        left, right = stripped.split(":", 1)
        idx = left.strip()
        val = right.strip().lower()
        if idx.isdigit() and val.startswith("0x") and len(val) > 2:
            pcrs[idx] = val[2:]
    return pcrs


def detect_tpm(pcrs=DEFAULT_PCRS, tpm_devices=("/dev/tpmrm0", "/dev/tpm0")):
    """Return truthful TPM 2.0 presence and PCR readings (when accessible)."""
    present_devs = [dev for dev in tpm_devices if os.path.exists(dev)]
    tpm2_pcrread = shutil.which("tpm2_pcrread")
    tpm2_getcap = shutil.which("tpm2_getcap")

    info = {
        "present": bool(present_devs),
        "devices": present_devs,
        "tools_installed": {
            "tpm2_pcrread": bool(tpm2_pcrread),
            "tpm2_getcap": bool(tpm2_getcap),
        },
        "pcr_bank": "sha256",
        "pcrs": {},
    }

    if not present_devs:
        info["state"] = "unavailable"
        info["detail"] = "No TPM character device (/dev/tpmrm0 or /dev/tpm0) detected."
        return info

    if not tpm2_pcrread:
        info["state"] = "present_no_tools"
        info["detail"] = "TPM device detected, but tpm2-tools (tpm2_pcrread) is not installed."
        return info

    spec = "sha256:" + ",".join(str(p) for p in pcrs)
    rc, out, err = _run_cmd([tpm2_pcrread, spec])
    if rc == 0:
        parsed = parse_tpm2_pcrread(out)
        info["pcrs"] = parsed
        info["state"] = "measured" if parsed else "present_empty_pcrs"
    else:
        info["state"] = "error"
        info["detail"] = err or out or f"tpm2_pcrread exited with {rc}"
    return info


def default_measured_paths():
    """Return critical security/boot/runtime files to hash for drift detection."""
    repo_root = Path(__file__).resolve().parents[2]
    is_installed_astra = os.path.isfile("/etc/astra/build-info") or os.path.isfile("/opt/astra/astra_ctl.py")
    if is_installed_astra:
        candidates = [
            "/etc/astra/build-info",
            "/etc/astra/security/nftables.conf",
            "/etc/astra/security/99-astra-hardening.conf",
            "/etc/astra/security/99-astra.rules",
            "/etc/nftables.conf",
            "/etc/sysctl.d/99-astra-hardening.conf",
            "/etc/audit/rules.d/99-astra.rules",
            "/opt/astra/astra_ctl.py",
            "/opt/astra/attest/astra_attest.py",
            "/usr/lib/astra/astra_services.py",
            "/usr/lib/astra/astra_api.py",
        ]
        found = [Path(p) for p in candidates if os.path.isfile(p)]
        if found:
            return found

    # Fallback to repository source files during development / CI checks
    repo_candidates = [
        "system/security/nftables.conf",
        "system/security/99-astra-hardening.conf",
        "system/security/99-astra.rules",
        "system/security/apparmor/usr.lib.astra.astra_api.py",
        "astra_ctl.py",
        "applications/astra-services/astra_services.py",
        "applications/astra-attest/astra_attest.py",
    ]
    return [repo_root / rel for rel in repo_candidates if (repo_root / rel).is_file()]


def measure_files(paths):
    measurements = {}
    for item in sorted({Path(p) for p in paths}, key=lambda x: str(x)):
        if item.is_file():
            try:
                measurements[str(item)] = sha256_file(item)
            except OSError as exc:
                measurements[str(item)] = f"ERROR:{exc}"
    return measurements


def collect_attestation(paths=None, efivars_dir="/sys/firmware/efi/efivars", tpm_devices=("/dev/tpmrm0", "/dev/tpm0")):
    target_paths = list(paths) if paths is not None else default_measured_paths()
    bundle = {
        "schema_version": SCHEMA_VERSION,
        "collected_at": utc_now(),
        "hostname": platform.node(),
        "os": platform.platform(),
        "secure_boot": detect_secure_boot(efivars_dir=efivars_dir),
        "tpm": detect_tpm(tpm_devices=tpm_devices),
        "measured_files": measure_files(target_paths),
        "certification_claim": "none",
    }
    digest = hashlib.sha256(canonical_json(bundle).encode("utf-8")).hexdigest()
    bundle["bundle_sha256"] = digest
    return bundle


def sign_bundle_hmac(bundle, key_material):
    payload = {k: v for k, v in bundle.items() if k != "hmac_sha256"}
    mac = hmac.new(key_material.encode("utf-8"), canonical_json(payload).encode("utf-8"), hashlib.sha256).hexdigest()
    signed = dict(payload)
    signed["hmac_sha256"] = mac
    return signed


def verify_bundle_hmac(bundle, key_material):
    provided = bundle.get("hmac_sha256")
    if not provided:
        return False
    expected = sign_bundle_hmac(bundle, key_material)["hmac_sha256"]
    return hmac.compare_digest(provided, expected)


def verify_baseline(current, baseline, require_secure_boot=False, require_tpm=False, hmac_key=None):
    """Compare current attestation bundle against golden baseline. Fails closed."""
    errors = []

    if hmac_key:
        if not verify_bundle_hmac(baseline, hmac_key):
            errors.append("baseline HMAC-SHA256 verification failed")
    elif baseline.get("hmac_sha256") and os.getenv("ASTRA_ATTEST_HMAC_KEY"):
        if not verify_bundle_hmac(baseline, os.getenv("ASTRA_ATTEST_HMAC_KEY")):
            errors.append("baseline HMAC-SHA256 verification failed (env key mismatch)")

    if require_secure_boot and current.get("secure_boot", {}).get("state") != "enabled":
        errors.append(f"Secure Boot required but state is {current.get('secure_boot', {}).get('state')!r}")

    if require_tpm and current.get("tpm", {}).get("state") != "measured":
        errors.append(f"TPM 2.0 measurement required but state is {current.get('tpm', {}).get('state')!r}")

    base_sb = baseline.get("secure_boot", {}).get("state")
    cur_sb = current.get("secure_boot", {}).get("state")
    if base_sb == "enabled" and cur_sb != "enabled":
        errors.append(f"Secure Boot downgrade detected: baseline={base_sb}, current={cur_sb}")

    base_pcrs = baseline.get("tpm", {}).get("pcrs", {})
    cur_pcrs = current.get("tpm", {}).get("pcrs", {})
    for pcr, expected_val in sorted(base_pcrs.items()):
        actual_val = cur_pcrs.get(pcr)
        if actual_val != expected_val:
            errors.append(f"PCR {pcr} mismatch: expected={expected_val}, actual={actual_val}")

    base_files = baseline.get("measured_files", {})
    cur_files = current.get("measured_files", {})
    for path, expected_hash in sorted(base_files.items()):
        actual_hash = cur_files.get(path)
        if actual_hash is None:
            errors.append(f"measured file missing: {path}")
        elif actual_hash != expected_hash:
            errors.append(f"measured file hash drift: {path}")

    return {
        "verified": len(errors) == 0,
        "checked_at": utc_now(),
        "secure_boot_state": cur_sb,
        "tpm_state": current.get("tpm", {}).get("state"),
        "checked_files": len(base_files),
        "checked_pcrs": len(base_pcrs),
        "errors": errors,
    }


def _write_json(path, data):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description="ASTRA OS Secure Boot & TPM 2.0 Attestation CLI")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("status", help="Show current Secure Boot, TPM 2.0, and file measurement summary")

    collect_p = sub.add_parser("collect", help="Collect an attestation evidence bundle")
    collect_p.add_argument("--output", "-o", help="Write JSON bundle to this path")
    collect_p.add_argument("--file", action="append", default=None, help="Override measured file paths (repeatable)")

    base_p = sub.add_parser("create-baseline", help="Create a golden baseline attestation file")
    base_p.add_argument("--output", "-o", required=True, help="Output baseline JSON path")
    base_p.add_argument("--file", action="append", default=None, help="Override measured file paths (repeatable)")

    ver_p = sub.add_parser("verify-baseline", help="Verify current host state against a golden baseline")
    ver_p.add_argument("--baseline", "-b", required=True, help="Golden baseline JSON path")
    ver_p.add_argument("--file", action="append", default=None, help="Override measured file paths (repeatable)")
    ver_p.add_argument("--require-secure-boot", action="store_true", help="Fail unless Secure Boot is enabled")
    ver_p.add_argument("--require-tpm", action="store_true", help="Fail unless TPM 2.0 PCRs are measured")

    args = parser.parse_args(argv)
    cmd = args.command or "status"
    hmac_key = os.getenv("ASTRA_ATTEST_HMAC_KEY")

    if cmd == "status":
        bundle = collect_attestation()
        summary = {
            "secure_boot": bundle["secure_boot"],
            "tpm": bundle["tpm"],
            "measured_file_count": len(bundle["measured_files"]),
            "bundle_sha256": bundle["bundle_sha256"],
            "certification_claim": "none",
        }
        print(json.dumps(summary, indent=2))
        return 0

    if cmd == "collect":
        bundle = collect_attestation(paths=args.file)
        if hmac_key:
            bundle = sign_bundle_hmac(bundle, hmac_key)
        if args.output:
            _write_json(args.output, bundle)
            print(f"Wrote attestation bundle: {args.output}")
        else:
            print(json.dumps(bundle, indent=2))
        return 0

    if cmd == "create-baseline":
        bundle = collect_attestation(paths=args.file)
        if hmac_key:
            bundle = sign_bundle_hmac(bundle, hmac_key)
        _write_json(args.output, bundle)
        print(f"Wrote golden baseline: {args.output}")
        return 0

    if cmd == "verify-baseline":
        base_path = Path(args.baseline)
        if not base_path.is_file():
            print(f"ERROR: Baseline not found: {base_path}", file=sys.stderr)
            return 1
        baseline = json.loads(base_path.read_text(encoding="utf-8"))
        paths = args.file if args.file is not None else list(baseline.get("measured_files", {}).keys())
        current = collect_attestation(paths=paths)
        result = verify_baseline(
            current,
            baseline,
            require_secure_boot=args.require_secure_boot,
            require_tpm=args.require_tpm,
            hmac_key=hmac_key,
        )
        print(json.dumps(result, indent=2))
        return 0 if result["verified"] else 1

    return 1


if __name__ == "__main__":
    sys.exit(main())
