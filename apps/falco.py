#!/usr/bin/env python3
"""ASTRA adapter for Falco runtime security (https://github.com/falcosecurity/falco)."""
import argparse
import json
import os
import shutil
from astra_common import executable, run


def status():
    binary = os.getenv("FALCO_CMD", "falco")
    path = shutil.which(binary)
    return {
        "app": "falco",
        "repo": "https://github.com/falcosecurity/falco",
        "role": "Cloud-Native & Kernel eBPF Runtime Threat Detection",
        "installed": bool(path),
        "binary": path,
    }


def main():
    parser = argparse.ArgumentParser(description="ASTRA Falco eBPF runtime monitor adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status", help="Inspect local Falco installation")
    sub.add_parser("version", help="Print installed Falco version")
    sub.add_parser("validate", help="Validate Falco configuration and rules")
    args = parser.parse_args()

    if not args.action or args.action == "status":
        print(json.dumps(status(), indent=2))
        return 0
    cmd = executable("FALCO_CMD", "falco")
    if args.action == "version":
        return run([cmd, "--version"])
    if args.action == "validate":
        return run([cmd, "--validate"])
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
