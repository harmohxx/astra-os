#!/usr/bin/env python3
"""ASTRA adapter for Sigma detection rules (https://github.com/SigmaHQ/sigma)."""
import argparse
import json
import os
import shutil
from astra_common import executable, find_binary, run


def status():
    path = find_binary("SIGMA_CMD", "sigma")
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    default_rules = os.path.join(repo_root, "runtime", "sigma-rules", "rules")
    rules_dir = os.getenv("ASTRA_SIGMA_RULES_DIR") or (default_rules if os.path.isdir(default_rules) else "")
    return {
        "app": "sigma_rules",
        "repo": "https://github.com/SigmaHQ/sigma",
        "role": "Generic SIEM Signature & Threat Detection Rule Engine",
        "installed": bool(path),
        "binary": path,
        "rules_dir": rules_dir or None,
        "rules_dir_present": bool(rules_dir and os.path.isdir(rules_dir)),
    }


def main():
    parser = argparse.ArgumentParser(description="ASTRA Sigma detection rule adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status", help="Inspect local sigma-cli and rules directory")
    sub.add_parser("version", help="Print installed sigma-cli version")
    check_p = sub.add_parser("check", help="Validate a Sigma rule file or directory")
    check_p.add_argument("target", help="Rule file or directory path")
    args = parser.parse_args()

    if not args.action or args.action == "status":
        print(json.dumps(status(), indent=2))
        return 0
    cmd = executable("SIGMA_CMD", "sigma")
    if args.action == "version":
        return run([cmd, "version"])
    if args.action == "check":
        if not os.path.exists(args.target):
            raise SystemExit(f"Path not found: {args.target}")
        return run([cmd, "check", args.target])
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
