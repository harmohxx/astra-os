#!/usr/bin/env python3
"""ASTRA adapter for OpenCTI Threat Intelligence Platform (https://github.com/OpenCTI-Platform/opencti)."""
import argparse
import json
import os
import urllib.request
from astra_common import require_target


def status():
    return {
        "app": "opencti",
        "repo": "https://github.com/OpenCTI-Platform/opencti",
        "role": "Cyber Threat Intelligence (CTI) Knowledge Graph & STIX2/MITRE ATT&CK",
        "configured": bool(os.getenv("OPENCTI_URL") and os.getenv("OPENCTI_TOKEN")),
        "url": os.getenv("OPENCTI_URL") or None,
    }


def query_about():
    base = os.getenv("OPENCTI_URL", "").rstrip("/")
    token = os.getenv("OPENCTI_TOKEN", "")
    if not base or not token:
        raise SystemExit("Set OPENCTI_URL and OPENCTI_TOKEN to query OpenCTI.")
    require_target(base)
    payload = json.dumps({"query": "{ about { version } }"}).encode("utf-8")
    req = urllib.request.Request(
        f"{base}/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "ASTRA-OS/0.1",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            print(json.dumps(json.load(resp), indent=2, sort_keys=True))
    except OSError as error:
        raise SystemExit(f"OpenCTI request failed: {error}")


def main():
    parser = argparse.ArgumentParser(description="ASTRA OpenCTI adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status", help="Inspect OpenCTI endpoint configuration")
    sub.add_parser("ping", help="Query OpenCTI GraphQL about.version")
    args = parser.parse_args()
    if not args.action or args.action == "status":
        print(json.dumps(status(), indent=2))
        return 0
    if args.action == "ping":
        query_about()
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
