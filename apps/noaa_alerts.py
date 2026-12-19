#!/usr/bin/env python3
"""ASTRA open government feed adapter: NOAA / National Weather Service Alerts API.

Connects to the public NWS API (api.weather.gov/alerts/active) for civil,
weather, tsunami, and environmental emergency hazard alerts.
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request

NWS_ALERTS_URL = "https://api.weather.gov/alerts/active"


def fetch_nws_alerts(severity=None, area=None, event=None):
    url = NWS_ALERTS_URL
    params = []
    if severity:
        params.append(f"severity={severity}")
    if area:
        params.append(f"area={area}")
    if event:
        params.append(f"event={urllib.parse.quote(event)}")
    if params:
        url += "?" + "&".join(params)

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "(ASTRA-OS Incident Response, contact@astra-os.local)",
            "Accept": "application/geo+json"
        }
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def parse_alerts(data):
    features = data.get("features", [])
    alerts = []
    for item in features:
        props = item.get("properties", {})
        alerts.append({
            "id": props.get("id"),
            "event": props.get("event"),
            "headline": props.get("headline"),
            "severity": props.get("severity"),
            "urgency": props.get("urgency"),
            "certainty": props.get("certainty"),
            "area_desc": props.get("areaDesc"),
            "effective": props.get("effective"),
            "expires": props.get("expires"),
            "instruction": props.get("instruction"),
        })
    return alerts


def main():
    parser = argparse.ArgumentParser(description="Query public NOAA/NWS active emergency and hazard alerts")
    parser.add_argument(
        "--severity",
        choices=["Extreme", "Severe", "Moderate", "Minor"],
        help="filter by alert severity"
    )
    parser.add_argument("--area", help="two-letter US state or marine zone code (e.g. CA, FL, TX)")
    parser.add_argument("--limit", type=int, default=15, help="maximum alerts to display")
    parser.add_argument("--json", action="store_true", help="output formatted JSON")
    args = parser.parse_args()

    data = fetch_nws_alerts(severity=args.severity, area=args.area)
    alerts = parse_alerts(data)

    if args.json:
        print(json.dumps(alerts[:args.limit], indent=2))
        return

    print(f"NOAA / NWS Active Alerts - {len(alerts)} active alerts found:")
    for a in alerts[:args.limit]:
        print(f"[{a['severity'].upper()}] {a['event']} | Areas: {a['area_desc'][:60]}... | Effective: {a['effective']}")
        if a["headline"]:
            print(f"  Headline: {a['headline']}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, json.JSONDecodeError) as err:
        print(f"NOAA alerts request failed: {err}", file=sys.stderr)
        sys.exit(1)
