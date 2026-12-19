#!/usr/bin/env python3
"""ASTRA Shield — real firewall, Tor privacy, and MAC-address controls.

Wraps native Linux security tools (nftables, tor/torsocks, macchanger,
usbguard). Fails closed and reports exact local availability; never
fabricates protection state.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(os.getenv("ASTRA_ROOT", Path(__file__).resolve().parents[2]))
NFT_POLICY_CANDIDATES = (
    ROOT / "system" / "security" / "nftables.conf",
    Path("/etc/astra/security/nftables.conf"),
    Path("/etc/nftables.conf"),
)


def _tool_state(binary, args=None):
    path = shutil.which(binary)
    if not path:
        return {"status": "not-installed", "path": None}
    if not args:
        return {"status": "available", "path": path}
    try:
        proc = subprocess.run(
            [binary, *args],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=10,
            check=False,
        )
        return {
            "status": "available" if proc.returncode == 0 else "error",
            "path": path,
            "returncode": proc.returncode,
            "output": (proc.stdout or proc.stderr).strip()[:1000],
        }
    except (OSError, subprocess.SubprocessError) as exc:
        return {"status": "error", "path": path, "output": str(exc)[:300]}


def _find_nft_policy():
    for candidate in NFT_POLICY_CANDIDATES:
        if candidate.is_file():
            return candidate
    return None


def get_status():
    policy = _find_nft_policy()
    return {
        "firewall_policy_file": str(policy) if policy else None,
        "nftables": _tool_state("nft", ["list", "ruleset"]),
        "tor": _tool_state("tor", ["--version"]),
        "torsocks": _tool_state("torsocks", ["--version"]),
        "macchanger": _tool_state("macchanger", ["--version"]),
        "usbguard": _tool_state("usbguard", ["--help"]),
    }


def cmd_status(_args):
    print(json.dumps(get_status(), indent=2, sort_keys=True))
    return 0


def cmd_firewall_policy(_args):
    policy = _find_nft_policy()
    if not policy:
        print("Error: nftables policy file not found.", file=sys.stderr)
        return 1
    print(policy.read_text(encoding="utf-8"))
    return 0


def cmd_firewall_check(_args):
    policy = _find_nft_policy()
    if not policy:
        print("Error: nftables policy file not found.", file=sys.stderr)
        return 1
    if not shutil.which("nft"):
        print(
            f"UNAVAILABLE: nft is not installed on this host. Policy file exists at {policy}.",
            file=sys.stderr,
        )
        return 2
    proc = subprocess.run(
        ["nft", "-c", "-f", str(policy)],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=10,
        check=False,
    )
    if proc.returncode == 0:
        print(f"PASS: nftables syntax check succeeded for {policy}")
        return 0
    print((proc.stderr or proc.stdout).strip(), file=sys.stderr)
    return proc.returncode


def cmd_tor_run(args):
    if not args.command:
        print("Error: provide a command to run through torsocks.", file=sys.stderr)
        return 1
    if not shutil.which("torsocks"):
        print("UNAVAILABLE: torsocks is not installed on this host.", file=sys.stderr)
        return 2
    return subprocess.run(["torsocks", *args.command], check=False).returncode


def cmd_mac(args):
    if not shutil.which("macchanger"):
        print("UNAVAILABLE: macchanger is not installed on this host.", file=sys.stderr)
        return 2
    flag = "-s" if args.action == "show" else "-r"
    return subprocess.run(["macchanger", flag, args.interface], check=False).returncode


def main():
    parser = argparse.ArgumentParser(description="ASTRA Shield privacy and firewall controls")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="Inspect real firewall, Tor, MAC, and USBGuard readiness")

    fw = sub.add_parser("firewall", help="Inspect or validate ASTRA nftables firewall policy")
    fw_sub = fw.add_subparsers(dest="fw_action", required=True)
    fw_sub.add_parser("policy", help="Print the ASTRA nftables policy file")
    fw_sub.add_parser("check", help="Validate nftables syntax using nft -c -f")

    tor_p = sub.add_parser("tor-run", help="Execute a command routed through torsocks")
    tor_p.add_argument("command", nargs=argparse.REMAINDER, help="Command and arguments")

    mac_p = sub.add_parser("mac", help="Show or randomize MAC address via macchanger")
    mac_p.add_argument("action", choices=["show", "randomize"])
    mac_p.add_argument("interface", help="Network interface name (e.g. wlan0, eth0)")

    args = parser.parse_args()
    if args.command == "status":
        return cmd_status(args)
    if args.command == "firewall":
        if args.fw_action == "policy":
            return cmd_firewall_policy(args)
        return cmd_firewall_check(args)
    if args.command == "tor-run":
        return cmd_tor_run(args)
    if args.command == "mac":
        return cmd_mac(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
