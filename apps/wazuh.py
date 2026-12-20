#!/usr/bin/env python3
"""ASTRA adapter for Wazuh SIEM/XDR (https://github.com/wazuh/wazuh)."""
import argparse
import json
import os
import shutil
import urllib.request
from astra_common import executable, require_target, run

DEFAULT_CANDIDATES = ("wazuh-control", "wazuh-agentd", "wazuh-manager")


def status():
    found = {name: shutil.which(name) for name in DEFAULT_CANDIDATES if shutil.which(name)}
    return {
        "app": "wazuh",
        "repo": "https://github.com/wazuh/wazuh",
        "role": "SIEM / XDR / FIM / Compliance Monitoring (NIST SP 800-53, ISO 27001, CIS)",
        "installed": bool(found),
        "binaries": found,
        "api_configured": bool(os.getenv("WAZUH_API_URL")),
    }


def query_api(endpoint):
    base = os.getenv("WAZUH_API_URL", "").rstrip("/")
    token = os.getenv("WAZUH_API_TOKEN", "")
    if not base or not token:
        raise SystemExit("Set WAZUH_API_URL and WAZUH_API_TOKEN to query the Wazuh manager API.")
    require_target(base)
    url = base + "/" + endpoint.lstrip("/")
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {token}", "User-Agent": "ASTRA-OS/0.1"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            print(json.dumps(json.load(resp), indent=2, sort_keys=True))
    except OSError as error:
        raise SystemExit(f"Wazuh API request failed: {error}")


def main():
    parser = argparse.ArgumentParser(description="ASTRA Wazuh SIEM/XDR adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status", help="Inspect local Wazuh installation and API configuration")
    sub.add_parser("service-status", help="Run wazuh-control status locally")
    api_p = sub.add_parser("api", help="Query an authorized Wazuh API endpoint")
    api_p.add_argument("endpoint", default="manager/status", nargs="?")
    args = parser.parse_args()

    if not args.action or args.action == "status":
        print(json.dumps(status(), indent=2))
        return 0
    if args.action == "service-status":
        cmd = executable("WAZUH_CMD", "wazuh-control")
        return run([cmd, "status"])
    if args.action == "api":
        query_api(args.endpoint)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
