#!/usr/bin/env python3
"""ASTRA adapter for OpenTAKServer (https://github.com/brian7704/OpenTAKServer)."""
import argparse
import json
import os
import urllib.request
from astra_common import require_target


def status():
    return {
        "app": "opentak",
        "repo": "https://github.com/brian7704/OpenTAKServer",
        "role": "Tactical Situational Awareness Server (ATAK/iTAK/WinTAK CoT Relay)",
        "configured": bool(os.getenv("OPENTAK_URL")),
        "url": os.getenv("OPENTAK_URL") or None,
    }


def query_health():
    base = os.getenv("OPENTAK_URL", "").rstrip("/")
    if not base:
        raise SystemExit("Set OPENTAK_URL to probe OpenTAKServer.")
    require_target(base)
    req = urllib.request.Request(f"{base}/api/health", headers={"User-Agent": "ASTRA-OS/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            print(resp.read().decode("utf-8", errors="replace"))
    except OSError as error:
        raise SystemExit(f"OpenTAKServer health probe failed: {error}")


def main():
    parser = argparse.ArgumentParser(description="ASTRA OpenTAKServer tactical SA adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status", help="Inspect OpenTAKServer endpoint configuration")
    sub.add_parser("health", help="Probe configured OpenTAKServer health endpoint")
    args = parser.parse_args()
    if not args.action or args.action == "status":
        print(json.dumps(status(), indent=2))
        return 0
    if args.action == "health":
        query_health()
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
