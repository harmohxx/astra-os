#!/usr/bin/env python3
"""ASTRA adapter for Trivy Vulnerability & SBOM Scanner (https://github.com/aquasecurity/trivy)."""
import argparse
import json
import os
import shutil
from astra_common import executable, find_binary, run


def status():
    path = find_binary("TRIVY_CMD", "trivy")
    return {
        "app": "trivy",
        "repo": "https://github.com/aquasecurity/trivy",
        "role": "Vulnerability, Misconfiguration, Secret & SBOM Scanner",
        "installed": bool(path),
        "binary": path,
    }


def main():
    parser = argparse.ArgumentParser(description="ASTRA Trivy vulnerability & SBOM adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status", help="Inspect local Trivy installation")
    sub.add_parser("version", help="Print installed Trivy version")
    fs_p = sub.add_parser("fs", help="Scan a local directory for CVEs, secrets, and misconfigs")
    fs_p.add_argument("path", help="Local directory path")
    sbom_p = sub.add_parser("sbom", help="Generate CycloneDX SBOM for a local directory")
    sbom_p.add_argument("path", help="Local directory path")
    args = parser.parse_args()
    if not args.action or args.action == "status":
        print(json.dumps(status(), indent=2))
        return 0
    cmd = executable("TRIVY_CMD", "trivy")
    if args.action == "version":
        return run([cmd, "--version"])
    if args.action == "fs":
        if not os.path.exists(args.path):
            raise SystemExit(f"Path not found: {args.path}")
        return run([cmd, "fs", args.path])
    if args.action == "sbom":
        if not os.path.exists(args.path):
            raise SystemExit(f"Path not found: {args.path}")
        return run([cmd, "fs", "--format", "cyclonedx", args.path])
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
