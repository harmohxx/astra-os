#!/usr/bin/env python3
"""ASTRA adapter for Suricata network intrusion detection (authorized networks only)."""
import argparse
import json
import os
from astra_common import executable, find_binary, run


def status():
    path = find_binary("SURICATA_CMD", "suricata")
    return {"app": "suricata", "repo": "https://github.com/OISF/suricata", "role": "Network IDS/IPS and protocol telemetry",
            "installed": bool(path), "binary": path, "configured": os.path.isfile(os.getenv("SURICATA_CONFIG", "/etc/suricata/suricata.yaml"))}


def main():
    parser = argparse.ArgumentParser(description="ASTRA Suricata IDS adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status")
    validate = sub.add_parser("validate", help="Validate the local Suricata configuration")
    validate.add_argument("--config", default=os.getenv("SURICATA_CONFIG", "/etc/suricata/suricata.yaml"))
    args = parser.parse_args()
    if not args.action or args.action == "status":
        print(json.dumps(status(), indent=2)); return 0
    if args.action == "validate":
        if not os.path.isfile(args.config):
            raise SystemExit(f"Configuration not found: {args.config}")
        return run([executable("SURICATA_CMD", "suricata"), "-T", "-c", args.config])
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
