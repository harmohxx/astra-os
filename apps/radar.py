#!/usr/bin/env python3
"""Read nearby public ADS-B reports from ADSB.lol; not primary radar or AIS."""
import argparse
import json
import sys
import urllib.request

parser = argparse.ArgumentParser(description="Read a live public ADS-B feed around coordinates")
parser.add_argument("latitude", type=float)
parser.add_argument("longitude", type=float)
parser.add_argument("--distance", type=int, default=50, help="radius in nautical miles (1-250)")
args = parser.parse_args()
if not -90 <= args.latitude <= 90 or not -180 <= args.longitude <= 180 or not 1 <= args.distance <= 250:
    raise SystemExit("Invalid coordinates or distance.")
url = f"https://api.adsb.lol/v2/lat/{args.latitude}/lon/{args.longitude}/dist/{args.distance}"
try:
    request = urllib.request.Request(url, headers={"User-Agent": "ASTRA-OS/0.1", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        aircraft = json.load(response).get("ac", [])
    for record in aircraft:
        print(json.dumps({key: record.get(key) for key in ("hex", "flight", "r", "t", "alt_baro", "gs", "track", "lat", "lon")}, sort_keys=True))
except (OSError, json.JSONDecodeError) as error:
    print(f"ADS-B feed request failed: {error}", file=sys.stderr)
    sys.exit(1)
