#!/usr/bin/env python3
"""ASTRA OS Security Baseline & Compliance Self-Assessment Tool.

Maps verifiable local configuration and runtime controls to CIS Debian and
NIST SP 800-53 reference control IDs. Produces truthful PASS, FAIL, or
NOT_VERIFIED results.

IMPORTANT: This is an automated engineering self-assessment tool. It is NOT
a government/military certification, ATO, Common Criteria evaluation, or
accredited MLS assessment.
"""
import argparse
import json
import os
import platform
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(os.getenv("ASTRA_ROOT", Path(__file__).resolve().parents[2]))


def _utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _find_security_file(runtime_path, repo_rel, astra_path=None):
    """Prefer ASTRA-managed policy files over stock host OS files (e.g. Ubuntu /etc/nftables.conf)."""
    candidates = []
    if astra_path:
        candidates.append(Path(astra_path))
    candidates.append(ROOT / repo_rel)
    candidates.append(Path(runtime_path))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _check_sysctl(content):
    required = {
        "kernel.kptr_restrict": "2",
        "kernel.dmesg_restrict": "1",
        "kernel.yama.ptrace_scope": "2",
        "kernel.randomize_va_space": "2",
        "fs.suid_dumpable": "0",
        "net.ipv4.tcp_syncookies": "1",
        "net.ipv4.conf.all.rp_filter": "1",
    }
    parsed = {}
    for line in content.splitlines():
        clean = line.split("#", 1)[0].strip()
        if "=" in clean:
            k, v = clean.split("=", 1)
            parsed[k.strip()] = v.strip()
    missing = [f"{k}={v} (got {parsed.get(k)!r})" for k, v in required.items() if parsed.get(k) != v]
    return len(missing) == 0, missing


def run_assessment():
    checks = []

    def add(control_id, framework, title, status, evidence):
        checks.append({
            "control_id": control_id,
            "framework": framework,
            "title": title,
            "status": status,
            "evidence": evidence,
        })

    # 1. Default-deny inbound firewall policy (nftables)
    nft = _find_security_file(
        "/etc/nftables.conf",
        "system/security/nftables.conf",
        astra_path="/etc/astra/security/nftables.conf",
    )
    if nft:
        text = nft.read_text(encoding="utf-8", errors="replace")
        has_drop = "policy drop" in text
        add("SC-7 / CIS-3.5", "NIST 800-53 / CIS", "Default-deny inbound firewall policy",
            "PASS" if has_drop else "FAIL", f"{nft} ({'policy drop present' if has_drop else 'no policy drop'})")
    else:
        add("SC-7 / CIS-3.5", "NIST 800-53 / CIS", "Default-deny inbound firewall policy",
            "FAIL", "nftables.conf not found")

    # 2. Kernel sysctl hardening
    sysctl = _find_security_file(
        "/etc/sysctl.d/99-astra-hardening.conf",
        "system/security/99-astra-hardening.conf",
        astra_path="/etc/astra/security/99-astra-hardening.conf",
    )
    if sysctl:
        ok, missing = _check_sysctl(sysctl.read_text(encoding="utf-8", errors="replace"))
        add("CM-6 / CIS-1.5", "NIST 800-53 / CIS", "Kernel & network sysctl hardening baseline",
            "PASS" if ok else "FAIL", f"{sysctl}" if ok else f"Missing/weak: {', '.join(missing)}")
    else:
        add("CM-6 / CIS-1.5", "NIST 800-53 / CIS", "Kernel & network sysctl hardening baseline",
            "FAIL", "99-astra-hardening.conf not found")

    # 3. Auditd rules
    audit_rules = _find_security_file(
        "/etc/audit/rules.d/99-astra.rules",
        "system/security/99-astra.rules",
        astra_path="/etc/astra/security/99-astra.rules",
    )
    if audit_rules:
        text = audit_rules.read_text(encoding="utf-8", errors="replace")
        rule_count = sum(1 for line in text.splitlines() if line.strip() and not line.strip().startswith("#"))
        add("AU-2 / CIS-4.1", "NIST 800-53 / CIS", "Auditd monitoring rules baseline",
            "PASS" if rule_count > 0 else "FAIL", f"{audit_rules} ({rule_count} rules)")
    else:
        add("AU-2 / CIS-4.1", "NIST 800-53 / CIS", "Auditd monitoring rules baseline",
            "FAIL", "99-astra.rules not found")

    # 4. AppArmor confinement profiles
    apparmor_dir = Path("/etc/apparmor.d")
    repo_apparmor = ROOT / "system" / "security" / "apparmor"
    profiles = list(apparmor_dir.glob("*astra*")) if apparmor_dir.is_dir() else []
    if not profiles and repo_apparmor.is_dir():
        profiles = [p for p in repo_apparmor.iterdir() if p.is_file()]
    add("AC-3 / CIS-1.6", "NIST 800-53 / CIS", "AppArmor confinement profiles present",
        "PASS" if len(profiles) >= 1 else "FAIL",
        f"{len(profiles)} ASTRA profile(s): {', '.join(sorted(p.name for p in profiles))}")

    # 5. Application-level classification label support
    svc = _find_security_file("/usr/lib/astra/astra_services.py", "applications/astra-services/astra_services.py")
    if svc:
        has_mac = "CLASSIFICATION_LEVELS" in svc.read_text(encoding="utf-8", errors="replace")
        add("AC-4 / AC-16", "NIST 800-53", "Application-level classification label enforcement (non-MLS)",
            "PASS" if has_mac else "FAIL", f"{svc} ({'present' if has_mac else 'missing'})")
    else:
        add("AC-4 / AC-16", "NIST 800-53", "Application-level classification label enforcement (non-MLS)",
            "NOT_VERIFIED", "astra_services.py not located")

    # 6. Secure Boot & TPM 2.0 runtime attestation (live hardware check)
    is_linux = platform.system() == "Linux"
    if not is_linux:
        add("SI-7 / SC-12", "NIST 800-53", "UEFI Secure Boot & TPM 2.0 runtime enforcement",
            "NOT_VERIFIED", "Requires booted Linux UEFI/TPM host (running on non-Linux dev host).")
    else:
        attest_mod = _find_security_file("/opt/astra/attest/astra_attest.py", "applications/astra-attest/astra_attest.py")
        if attest_mod:
            import importlib.util
            spec = importlib.util.spec_from_file_location("astra_attest", attest_mod)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            sb = mod.detect_secure_boot()
            tpm = mod.detect_tpm()
            sb_ok = sb.get("state") == "enabled"
            tpm_ok = tpm.get("state") == "measured"
            status = "PASS" if (sb_ok and tpm_ok) else "NOT_VERIFIED"
            add("SI-7 / SC-12", "NIST 800-53", "UEFI Secure Boot & TPM 2.0 runtime enforcement",
                status, f"secure_boot={sb.get('state')}, tpm={tpm.get('state')}")
        else:
            add("SI-7 / SC-12", "NIST 800-53", "UEFI Secure Boot & TPM 2.0 runtime enforcement",
                "FAIL", "astra_attest.py not installed")

    # 7. Formal government/military certification (explicitly truthful)
    add("CERT-01", "Accreditation", "Independent government/military/MLS certification",
        "NOT_APPLICABLE", "ASTRA OS is not certified (no Common Criteria, FIPS 140-3, FedRAMP, or accredited MLS).")

    counts = {}
    for c in checks:
        counts[c["status"]] = counts.get(c["status"], 0) + 1

    return {
        "schema_version": 1,
        "generated_at": _utc_now(),
        "platform": platform.platform(),
        "certification_claim": "none",
        "summary": counts,
        "checks": checks,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="ASTRA OS Security Baseline Self-Assessment")
    parser.add_argument("--output", "-o", help="Write JSON report to file")
    parser.add_argument("--fail-on-fail", action="store_true", help="Exit 1 if any check has status FAIL")
    args = parser.parse_args(argv)

    report = run_assessment()
    text = json.dumps(report, indent=2)
    if args.output:
        target = Path(args.output)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text + "\n", encoding="utf-8")
        print(f"Wrote compliance self-assessment: {target}")
    else:
        print(text)

    if args.fail_on_fail and report["summary"].get("FAIL", 0) > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
