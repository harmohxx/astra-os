#!/usr/bin/env python3
"""ASTRA adapter for DFIR-IRIS Case Management (https://github.com/dfir-iris/iris-web)."""
import argparse
import json
import os
import urllib.request
from astra_common import require_target


def status():
    return {
        "app": "dfir_iris",
        "repo": "https://github.com/dfir-iris/iris-web",
        "role": "Collaborative Incident Response & SOC Case Management",
        "configured": bool(os.getenv("DFIR_IRIS_URL") and os.getenv("DFIR_IRIS_API_KEY")),
        "url": os.getenv("DFIR_IRIS_URL") or None,
    }


def list_cases():
    base = os.getenv("DFIR_IRIS_URL", "").rstrip("/")
    key = os.getenv("DFIR_IRIS_API_KEY", "")
    if not base or not key:
        raise SystemExit("Set DFIR_IRIS_URL and DFIR_IRIS_API_KEY to query DFIR-IRIS.")
    require_target(base)
    req = urllib.request.Request(
        f"{base}/manage/cases/list",
        headers={"Authorization": f"Bearer {key}", "User-Agent": "ASTRA-OS/0.1"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            print(json.dumps(json.load(resp), indent=2, sort_keys=True))
    except OSError as error:
        raise SystemExit(f"DFIR-IRIS request failed: {error}")


def main():
    parser = argparse.ArgumentParser(description="ASTRA DFIR-IRIS adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status", help="Inspect DFIR-IRIS configuration")
    sub.add_parser("cases", help="List cases from configured DFIR-IRIS instance")
    args = parser.parse_args()
    if not args.action or args.action == "status":
        print(json.dumps(status(), indent=2))
        return 0
    if args.action == "cases":
        list_cases()
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
