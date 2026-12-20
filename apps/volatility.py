#!/usr/bin/env python3
"""ASTRA adapter for Volatility 3 Memory Forensics (https://github.com/volatilityfoundation/volatility3)."""
import argparse
import json
import os
import shutil
from astra_common import executable, find_binary, run


def status():
    path = find_binary("VOLATILITY_CMD", "vol")
    return {
        "app": "volatility",
        "repo": "https://github.com/volatilityfoundation/volatility3",
        "role": "RAM / Memory Dump Forensics & Malware Extraction",
        "installed": bool(path),
        "binary": path,
    }


def main():
    parser = argparse.ArgumentParser(description="ASTRA Volatility 3 memory forensics adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status", help="Inspect local Volatility 3 installation")
    sub.add_parser("version", help="Print installed Volatility 3 version")
    scan_p = sub.add_parser("run", help="Run a Volatility 3 plugin against a local memory image")
    scan_p.add_argument("image", help="Path to local RAM dump")
    scan_p.add_argument("plugin", default="linux.pslist.PsList", nargs="?")
    args = parser.parse_args()
    if not args.action or args.action == "status":
        print(json.dumps(status(), indent=2))
        return 0
    cmd = executable("VOLATILITY_CMD", "vol")
    if args.action == "version":
        return run([cmd, "-h"])
    if args.action == "run":
        if not os.path.isfile(args.image):
            raise SystemExit(f"Memory image not found: {args.image}")
        return run([cmd, "-f", args.image, args.plugin])
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
