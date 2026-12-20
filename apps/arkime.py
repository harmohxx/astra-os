#!/usr/bin/env python3
"""ASTRA adapter for Arkime Full Packet Capture (https://github.com/arkime/arkime)."""
import argparse
import json
import os
import shutil
import urllib.request
from astra_common import executable, require_target, run


def status():
    binary = os.getenv("ARKIME_CMD", "capture")
    path = shutil.which(binary)
    return {
        "app": "arkime",
        "repo": "https://github.com/arkime/arkime",
        "role": "Large-Scale Full Packet Capture (PCAP) & Session Indexing",
        "installed": bool(path),
        "binary": path,
        "viewer_configured": bool(os.getenv("ARKIME_VIEWER_URL")),
    }


def query_health():
    base = os.getenv("ARKIME_VIEWER_URL", "").rstrip("/")
    if not base:
        raise SystemExit("Set ARKIME_VIEWER_URL to probe the Arkime viewer.")
    require_target(base)
    req = urllib.request.Request(f"{base}/api/health", headers={"User-Agent": "ASTRA-OS/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            print(resp.read().decode("utf-8", errors="replace"))
    except OSError as error:
        raise SystemExit(f"Arkime health probe failed: {error}")


def main():
    parser = argparse.ArgumentParser(description="ASTRA Arkime PCAP/NSM adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status", help="Inspect local Arkime installation and viewer config")
    sub.add_parser("version", help="Print installed Arkime capture version")
    sub.add_parser("health", help="Probe configured Arkime viewer health endpoint")
    args = parser.parse_args()
    if not args.action or args.action == "status":
        print(json.dumps(status(), indent=2))
        return 0
    if args.action == "version":
        return run([executable("ARKIME_CMD", "capture"), "--version"])
    if args.action == "health":
        query_health()
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
