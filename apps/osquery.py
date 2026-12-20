#!/usr/bin/env python3
"""ASTRA adapter for local osquery posture and inventory queries."""
import argparse
import json
from astra_common import executable, find_binary, run


def status():
    path = find_binary("OSQUERY_CMD", "osqueryi")
    return {"app": "osquery", "repo": "https://github.com/osquery/osquery", "role": "Local endpoint inventory and security posture queries",
            "installed": bool(path), "binary": path}


def main():
    parser = argparse.ArgumentParser(description="ASTRA local osquery adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status")
    sub.add_parser("version")
    query = sub.add_parser("query", help="Run a read-only SQL SELECT query on this host")
    query.add_argument("sql")
    args = parser.parse_args()
    if not args.action or args.action == "status":
        print(json.dumps(status(), indent=2)); return 0
    cmd = executable("OSQUERY_CMD", "osqueryi")
    if args.action == "version": return run([cmd, "--version"])
    if args.action == "query":
        if not args.sql.lstrip().lower().startswith("select"):
            raise SystemExit("Only read-only SELECT queries are permitted.")
        return run([cmd, "--json", args.sql])
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
