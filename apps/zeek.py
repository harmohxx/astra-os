#!/usr/bin/env python3
"""ASTRA adapter for Zeek passive network security monitoring."""
import argparse
import json
from astra_common import executable, find_binary, run


def status():
    path = find_binary("ZEEK_CMD", "zeek")
    return {"app": "zeek", "repo": "https://github.com/zeek/zeek", "role": "Passive network security monitoring and protocol logs",
            "installed": bool(path), "binary": path}


def main():
    parser = argparse.ArgumentParser(description="ASTRA Zeek passive network monitor adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status"); sub.add_parser("plugins", help="List locally installed Zeek plugins")
    args = parser.parse_args()
    if not args.action or args.action == "status": print(json.dumps(status(), indent=2)); return 0
    if args.action == "plugins": return run([executable("ZEEK_CMD", "zeek"), "-N"])
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
