#!/usr/bin/env python3
"""ASTRA threat intelligence client for CISA's live KEV feed."""
import argparse
import json
import sys
import urllib.request

KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"


def load_kev():
    request = urllib.request.Request(KEV_URL, headers={"User-Agent": "ASTRA-OS/0.1", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description="Read CISA's live Known Exploited Vulnerabilities feed")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--cve", help="show one CVE from the feed")
    args = parser.parse_args()
    if args.limit < 1 or args.limit > 500:
        raise SystemExit("--limit must be between 1 and 500")
    records = load_kev().get("vulnerabilities", [])
    if args.cve:
        records = [item for item in records if item.get("cveID", "").upper() == args.cve.upper()]
    for item in records[:args.limit]:
        print(f"{item['cveID']} | {item['vendorProject']} {item['product']} | {item['vulnerabilityName']}")
    if not records:
        raise SystemExit("No matching CISA KEV record.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Threat feed request failed: {error}", file=sys.stderr)
        sys.exit(1)
