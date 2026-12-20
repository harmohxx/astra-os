#!/usr/bin/env python3
"""ASTRA adapter for Kismet RF/Wireless Monitor (https://github.com/kismetwireless/kismet)."""
import argparse
import json
import os
import shutil
import urllib.request
from astra_common import executable, require_target, run


def status():
    binary = os.getenv("KISMET_CMD", "kismet")
    path = shutil.which(binary)
    return {
        "app": "kismet",
        "repo": "https://github.com/kismetwireless/kismet",
        "role": "Wireless, Bluetooth, BLE, RF & SDR Sensor Monitoring",
        "installed": bool(path),
        "binary": path,
        "api_configured": bool(os.getenv("KISMET_URL")),
    }


def query_system_status():
    base = os.getenv("KISMET_URL", "").rstrip("/")
    token = os.getenv("KISMET_API_KEY", "")
    if not base or not token:
        raise SystemExit("Set KISMET_URL and KISMET_API_KEY to query Kismet.")
    require_target(base)
    req = urllib.request.Request(
        f"{base}/system/status.json",
        headers={"KISMET": token, "User-Agent": "ASTRA-OS/0.1"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            print(json.dumps(json.load(resp), indent=2, sort_keys=True))
    except OSError as error:
        raise SystemExit(f"Kismet request failed: {error}")


def main():
    parser = argparse.ArgumentParser(description="ASTRA Kismet RF/wireless monitoring adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status", help="Inspect local Kismet installation and API config")
    sub.add_parser("version", help="Print installed Kismet version")
    sub.add_parser("sensor-status", help="Query configured Kismet server status")
    args = parser.parse_args()
    if not args.action or args.action == "status":
        print(json.dumps(status(), indent=2))
        return 0
    if args.action == "version":
        return run([executable("KISMET_CMD", "kismet"), "--version"])
    if args.action == "sensor-status":
        query_system_status()
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
