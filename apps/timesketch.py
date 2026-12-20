#!/usr/bin/env python3
"""ASTRA adapter for Timesketch Forensic Timeline (https://github.com/google/timesketch)."""
import argparse
import json
import os
import urllib.request
from astra_common import require_target


def status():
    return {
        "app": "timesketch",
        "repo": "https://github.com/google/timesketch",
        "role": "Collaborative Forensic Timeline Analysis",
        "configured": bool(os.getenv("TIMESKETCH_URL")),
        "url": os.getenv("TIMESKETCH_URL") or None,
    }


def list_sketches():
    base = os.getenv("TIMESKETCH_URL", "").rstrip("/")
    token = os.getenv("TIMESKETCH_TOKEN", "")
    if not base or not token:
        raise SystemExit("Set TIMESKETCH_URL and TIMESKETCH_TOKEN to query Timesketch.")
    require_target(base)
    req = urllib.request.Request(
        f"{base}/api/v1/sketches/",
        headers={"Authorization": f"Bearer {token}", "User-Agent": "ASTRA-OS/0.1"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            print(json.dumps(json.load(resp), indent=2, sort_keys=True))
    except OSError as error:
        raise SystemExit(f"Timesketch request failed: {error}")


def main():
    parser = argparse.ArgumentParser(description="ASTRA Timesketch forensic timeline adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status", help="Inspect Timesketch configuration")
    sub.add_parser("sketches", help="List sketches from configured Timesketch server")
    args = parser.parse_args()
    if not args.action or args.action == "status":
        print(json.dumps(status(), indent=2))
        return 0
    if args.action == "sketches":
        list_sketches()
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
