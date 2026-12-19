#!/usr/bin/env python3
"""ASTRA OS Unified Management and Control CLI (astra_ctl).

Provides a single operational interface for host status, defensive tooling,
tamper-evident audit chain validation, forensic evidence hashing, and
public government/situational awareness feeds.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.getenv("ASTRA_ROOT", Path(__file__).resolve().parent))
if (ROOT / "applications").is_dir():
    SERVICES_DIR = ROOT / "applications" / "astra-services"
    COMMAND_DIR = ROOT / "applications" / "astra-command"
    SENTINEL_DIR = ROOT / "applications" / "astra-sentinel"
    EYE_DIR = ROOT / "applications" / "astra-eye"
    CONNECT_DIR = ROOT / "applications" / "astra-connect"
    APPS_DIR = ROOT / "apps"
    DEFAULT_STATE_DIR = ROOT / "runtime" / "store"
else:
    SERVICES_DIR = Path(os.getenv("ASTRA_SERVICES_DIR", "/usr/lib/astra"))
    COMMAND_DIR = ROOT / "command"
    SENTINEL_DIR = ROOT / "sentinel"
    EYE_DIR = ROOT / "eye"
    CONNECT_DIR = ROOT / "connect"
    APPS_DIR = ROOT / "apps"
    DEFAULT_STATE_DIR = Path("/var/lib/astra")


def cmd_status(args):
    script = COMMAND_DIR / "astra_command.py"
    if not script.exists():
        print(f"Error: {script} not found", file=sys.stderr)
        return 1
    return subprocess.run([sys.executable, str(script)]).returncode


def cmd_sentinel(args):
    script = SENTINEL_DIR / "sentinel_status.py"
    if not script.exists():
        print(f"Error: {script} not found", file=sys.stderr)
        return 1
    return subprocess.run([sys.executable, str(script)]).returncode


def cmd_audit(args):
    sys.path.insert(0, str(SERVICES_DIR))
    try:
        import astra_services
    except ImportError as e:
        print(f"Error importing astra_services: {e}", file=sys.stderr)
        return 1
    store_dir = Path(os.getenv("ASTRA_STATE_DIR", DEFAULT_STATE_DIR))
    if not (store_dir / "astra.db").exists():
        print(f"No store found at {store_dir / 'astra.db'}. Initializing new store...", file=sys.stderr)
        store = astra_services.AstraStore(store_dir)
        store.initialize()
        store.audit("system", "store.init", "system", "local", {"action": "initialize"})
    else:
        store = astra_services.AstraStore(store_dir)
        store.initialize()

    valid = store.verify_audit()
    store.close()
    if valid:
        print("PASS: Tamper-evident audit log hash chain verified successfully.")
        return 0
    else:
        print("FAIL: Audit log hash chain verification failed! Potential tampering detected.", file=sys.stderr)
        return 2


def cmd_evidence_hash(args):
    path = Path(args.file)
    if not path.is_file():
        print(f"Error: file not found: {path}", file=sys.stderr)
        return 1
    digest = hashlib.sha256()
    size = 0
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
    result = {
        "file": str(path.resolve()),
        "size_bytes": size,
        "sha256": digest.hexdigest(),
    }
    print(json.dumps(result, indent=2))
    return 0


def cmd_feed(args):
    feed = args.feed_name
    script_map = {
        "cisa": APPS_DIR / "threatmap.py",
        "usgs": APPS_DIR / "usgs_seismic.py",
        "noaa": APPS_DIR / "noaa_alerts.py",
        "nasa": APPS_DIR / "godseye.py",
        "adsb": APPS_DIR / "radar.py",
    }
    script = script_map.get(feed)
    if not script or not script.exists():
        print(f"Unknown feed '{feed}'. Available: {', '.join(script_map.keys())}", file=sys.stderr)
        return 1
    forward_args = [sys.executable, str(script)] + args.extra_args
    return subprocess.run(forward_args).returncode


def cmd_map(args):
    script = EYE_DIR / "astra_eye.py"
    if not script.exists():
        print(f"Error: {script} not found", file=sys.stderr)
        return 1
    forward_args = [sys.executable, str(script)]
    if args.output:
        forward_args.extend(["--output", args.output])
    if args.geojson:
        forward_args.extend(["--geojson-out", args.geojson])
    return subprocess.run(forward_args).returncode


def cmd_connect(args):
    script = CONNECT_DIR / "astra_connect.py"
    if not script.exists():
        print(f"Error: {script} not found", file=sys.stderr)
        return 1
    forward_args = [sys.executable, str(script)] + args.extra_args
    return subprocess.run(forward_args).returncode


def cmd_dashboard(args):
    script = COMMAND_DIR / "astra_dashboard.py"
    if not script.exists():
        print(f"Error: {script} not found", file=sys.stderr)
        return 1
    forward_args = [sys.executable, str(script)]
    if args.output:
        forward_args.extend(["--output", args.output])
    if args.serve:
        forward_args.extend(["--serve", "--port", str(args.port)])
    if args.json:
        forward_args.append("--json")
    return subprocess.run(forward_args).returncode


def cmd_shield(args):
    script = SENTINEL_DIR / "astra_shield.py"
    if not script.exists():
        print(f"Error: {script} not found", file=sys.stderr)
        return 1
    forward_args = [sys.executable, str(script)] + args.extra_args
    return subprocess.run(forward_args).returncode


def main():
    parser = argparse.ArgumentParser(
        description="ASTRA OS Unified Management and Control Interface",
        prog="astra_ctl"
    )
    subparsers = parser.add_subparsers(dest="command", help="Operational subcommands")

    # status
    subparsers.add_parser("status", help="Collect local host health and hardware telemetry")

    # sentinel
    subparsers.add_parser("sentinel", help="Inspect local defensive and security tooling")

    # audit
    subparsers.add_parser("audit", help="Verify cryptographic tamper-evident audit chain")

    # evidence
    evidence_parser = subparsers.add_parser("evidence", help="Forensic digital evidence operations")
    evidence_sub = evidence_parser.add_subparsers(dest="subaction")
    hash_p = evidence_sub.add_parser("hash", help="Compute SHA-256 integrity hash for evidence file")
    hash_p.add_argument("file", help="Path to evidence file")

    # feed
    feed_parser = subparsers.add_parser("feed", help="Query real-world open government feeds")
    feed_parser.add_argument("feed_name", choices=["cisa", "usgs", "noaa", "nasa", "adsb"], help="Public feed name")
    feed_parser.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments passed to feed adapter")

    # map
    map_parser = subparsers.add_parser("map", help="Generate offline tactical geospatial map")
    map_parser.add_argument("--output", "-o", default="tactical_map.html", help="HTML output file path")
    map_parser.add_argument("--geojson", "-g", help="Export GeoJSON path")

    # connect
    connect_parser = subparsers.add_parser("connect", help="Manage sensors, SDR, GPS, and integration profiles")
    connect_parser.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments passed to astra_connect")

    # dashboard
    dash_parser = subparsers.add_parser("dashboard", help="Generate or serve local ASTRA Control Center dashboard")
    dash_parser.add_argument("--output", "-o", help="Write HTML dashboard snapshot to path")
    dash_parser.add_argument("--serve", action="store_true", help="Serve live loopback dashboard on 127.0.0.1")
    dash_parser.add_argument("--port", type=int, default=8787, help="Port for --serve")
    dash_parser.add_argument("--json", action="store_true", help="Output dashboard snapshot as JSON")

    # shield
    shield_parser = subparsers.add_parser("shield", help="Firewall, Tor routing, MAC spoofing, and USBGuard controls")
    shield_parser.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments passed to astra_shield")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        return 0

    if args.command == "status":
        return cmd_status(args)
    elif args.command == "sentinel":
        return cmd_sentinel(args)
    elif args.command == "audit":
        return cmd_audit(args)
    elif args.command == "evidence":
        if args.subaction == "hash":
            return cmd_evidence_hash(args)
        evidence_parser.print_help()
        return 1
    elif args.command == "feed":
        return cmd_feed(args)
    elif args.command == "map":
        return cmd_map(args)
    elif args.command == "connect":
        return cmd_connect(args)
    elif args.command == "dashboard":
        return cmd_dashboard(args)
    elif args.command == "shield":
        return cmd_shield(args)

    return 0


if __name__ == "__main__":
    sys.exit(main())
