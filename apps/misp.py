#!/usr/bin/env python3
"""ASTRA adapter for MISP Threat Sharing Platform (https://github.com/MISP/MISP)."""
import argparse
import json
import os
import urllib.request
from astra_common import require_target


def status():
    return {
        "app": "misp",
        "repo": "https://github.com/MISP/MISP",
        "role": "Malware Information Sharing Platform & IoC Exchange",
        "configured": bool(os.getenv("MISP_URL") and os.getenv("MISP_API_KEY")),
        "url": os.getenv("MISP_URL") or None,
    }


def query_version():
    base = os.getenv("MISP_URL", "").rstrip("/")
    key = os.getenv("MISP_API_KEY", "")
    if not base or not key:
        raise SystemExit("Set MISP_URL and MISP_API_KEY to query MISP.")
    require_target(base)
    req = urllib.request.Request(
        f"{base}/servers/getVersion.json",
        headers={
            "Authorization": key,
            "Accept": "application/json",
            "User-Agent": "ASTRA-OS/0.1",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            print(json.dumps(json.load(resp), indent=2, sort_keys=True))
    except OSError as error:
        raise SystemExit(f"MISP request failed: {error}")


def main():
    parser = argparse.ArgumentParser(description="ASTRA MISP threat sharing adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status", help="Inspect MISP configuration")
    sub.add_parser("version", help="Query MISP server version API")
    args = parser.parse_args()
    if not args.action or args.action == "status":
        print(json.dumps(status(), indent=2))
        return 0
    if args.action == "version":
        query_version()
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
