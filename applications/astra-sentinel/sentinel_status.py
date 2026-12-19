#!/usr/bin/env python3
"""Inspect actual locally installed defensive tools and hardening baseline.

Never fabricates tool availability, never starts scanners, and reports exact
local state.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(os.getenv("ASTRA_ROOT", Path(__file__).resolve().parents[2]))

TOOLS = {
    "nftables": ["nft", "list", "ruleset"],
    "audit": ["auditctl", "-s"],
    "clamav": ["clamscan", "--version"],
    "lynis": ["lynis", "--version"],
    "osquery": ["osqueryi", "--version"],
    "suricata": ["suricata", "--build-info"],
    "zeek": ["zeek", "--version"],
    "firejail": ["firejail", "--version"],
    "bubblewrap": ["bwrap", "--version"],
    "fail2ban": ["fail2ban-client", "--version"],
    "rkhunter": ["rkhunter", "--versioncheck"],
    "aide": ["aide", "--version"],
    "usbguard": ["usbguard", "--help"],
    "cryptsetup": ["cryptsetup", "--version"],
    "gnupg": ["gpg", "--version"],
    "keepassxc": ["keepassxc-cli", "--version"],
    "tor": ["tor", "--version"],
    "macchanger": ["macchanger", "--version"],
    "nmap": ["nmap", "--version"],
    "tcpdump": ["tcpdump", "--version"],
    "tshark": ["tshark", "--version"],
}

HARDENING_CONFIGS = {
    "nftables_policy": (
        ROOT / "system" / "security" / "nftables.conf",
        Path("/etc/astra/security/nftables.conf"),
        Path("/etc/nftables.conf"),
    ),
    "sysctl_hardening": (
        ROOT / "system" / "security" / "99-astra-hardening.conf",
        Path("/etc/astra/security/99-astra-hardening.conf"),
        Path("/etc/sysctl.d/99-astra-hardening.conf"),
    ),
    "auditd_rules": (
        ROOT / "system" / "security" / "99-astra.rules",
        Path("/etc/astra/security/99-astra.rules"),
        Path("/etc/audit/rules.d/99-astra.rules"),
    ),
}


def _check_windows_firewall():
    if sys.platform != "win32" or not shutil.which("netsh"):
        return None
    try:
        result = subprocess.run(
            ["netsh", "advfirewall", "show", "allprofiles", "state"],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=10,
            check=False,
        )
        output = (result.stdout or result.stderr).strip()
        return {
            "status": "available" if result.returncode == 0 else "error",
            "returncode": result.returncode,
            "summary": " | ".join(
                line.strip()
                for line in output.splitlines()
                if "Profile Settings" in line or "State" in line
            )[:500],
        }
    except (OSError, subprocess.SubprocessError) as exc:
        return {"status": "error", "summary": str(exc)[:200]}


def _check_hardening_configs():
    results = {}
    for name, candidates in HARDENING_CONFIGS.items():
        found = next((str(p) for p in candidates if p.is_file()), None)
        results[name] = {
            "status": "present" if found else "missing",
            "path": found,
        }
    return results


def inspect():
    tools = {}
    for name, command in TOOLS.items():
        if not shutil.which(command[0]):
            tools[name] = {"status": "not-installed"}
            continue
        try:
            result = subprocess.run(
                command,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=15,
                check=False,
            )
            tools[name] = {
                "status": "available" if result.returncode == 0 else "error",
                "returncode": result.returncode,
                "output": (result.stdout or result.stderr).strip()[:2000],
            }
        except (OSError, subprocess.SubprocessError) as exc:
            tools[name] = {"status": "error", "output": str(exc)[:500]}

    hardening = _check_hardening_configs()
    available_count = sum(1 for item in tools.values() if item["status"] == "available")
    present_configs = sum(1 for item in hardening.values() if item["status"] == "present")

    output = dict(tools)
    output["_hardening_configs"] = hardening
    output["_windows_firewall"] = _check_windows_firewall()
    output["_summary"] = {
        "available_tools": available_count,
        "total_tools": len(tools),
        "hardening_configs_present": present_configs,
        "hardening_configs_total": len(hardening),
    }
    return output


if __name__ == "__main__":
    print(json.dumps(inspect(), indent=2, sort_keys=True))
