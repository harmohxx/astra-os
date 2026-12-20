#!/usr/bin/env python3
"""ASTRA adapter for Velociraptor EDR & DFIR (https://github.com/Velocidex/velociraptor)."""
import argparse
import json
import os
import shutil
from astra_common import executable, find_binary, run


def status():
    path = find_binary("VELOCIRAPTOR_CMD", "velociraptor")
    return {
        "app": "velociraptor",
        "repo": "https://github.com/Velocidex/velociraptor",
        "role": "Endpoint Detection, Response (EDR) & VQL Live Forensics",
        "installed": bool(path),
        "binary": path,
        "config_configured": bool(os.getenv("VELOCIRAPTOR_API_CONFIG")),
    }


def main():
    parser = argparse.ArgumentParser(description="ASTRA Velociraptor EDR/DFIR adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status", help="Inspect local Velociraptor binary and API config")
    sub.add_parser("version", help="Print installed Velociraptor version")
    query_p = sub.add_parser("query", help="Run a local VQL query via velociraptor")
    query_p.add_argument("vql", help="VQL query string")
    args = parser.parse_args()

    if not args.action or args.action == "status":
        print(json.dumps(status(), indent=2))
        return 0
    cmd = executable("VELOCIRAPTOR_CMD", "velociraptor")
    if args.action == "version":
        return run([cmd, "version"])
    if args.action == "query":
        return run([cmd, "query", args.vql])
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
