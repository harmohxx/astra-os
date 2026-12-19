#!/usr/bin/env python3
"""ASTRA open government feed adapter: USGS Real-time Earthquake Hazards API.

Connects to the public USGS Earthquake Hazards GeoJSON summary feed
(earthquake.usgs.gov). Does not require credentials.
"""
import argparse
import json
import sys
import urllib.request
from datetime import datetime, timezone

FEED_URLS = {
    "significant_month": "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/significant_month.geojson",
    "4.5_day": "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson",
    "2.5_day": "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson",
    "all_hour": "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_hour.geojson",
}


def fetch_seismic_feed(feed_name="4.5_day"):
    url = FEED_URLS.get(feed_name, FEED_URLS["4.5_day"])
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ASTRA-OS/0.1 (Institutional/Defensive Operations)", "Accept": "application/geo+json"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def parse_features(data, min_mag=0.0):
    features = data.get("features", [])
    parsed = []
    for item in features:
        props = item.get("properties", {})
        mag = props.get("mag")
        if mag is None or mag < min_mag:
            continue
        geom = item.get("geometry", {})
        coords = geom.get("coordinates", [0.0, 0.0, 0.0])
        lon, lat, depth = coords[0], coords[1], coords[2] if len(coords) > 2 else 0.0
        time_ms = props.get("time", 0)
        iso_time = datetime.fromtimestamp(time_ms / 1000, tz=timezone.utc).isoformat()
        parsed.append({
            "id": item.get("id"),
            "magnitude": mag,
            "place": props.get("place", "Unknown"),
            "time": iso_time,
            "tsunami": bool(props.get("tsunami", 0)),
            "latitude": lat,
            "longitude": lon,
            "depth_km": depth,
            "url": props.get("url"),
            "alert": props.get("alert"),
        })
    return parsed


def main():
    parser = argparse.ArgumentParser(description="Query public USGS Earthquake Hazards GeoJSON feed")
    parser.add_argument(
        "--feed",
        choices=list(FEED_URLS.keys()),
        default="4.5_day",
        help="USGS feed window (default: 4.5_day)"
    )
    parser.add_argument("--min-mag", type=float, default=0.0, help="minimum magnitude filter")
    parser.add_argument("--json", action="store_true", help="output raw formatted JSON")
    parser.add_argument("--limit", type=int, default=20, help="maximum items to display")
    args = parser.parse_args()

    data = fetch_seismic_feed(args.feed)
    records = parse_features(data, min_mag=args.min_mag)

    if args.json:
        print(json.dumps(records[:args.limit], indent=2))
        return

    print(f"USGS Seismic Feed [{args.feed}] - {len(records)} events matching filter:")
    for r in records[:args.limit]:
        tsunami_flag = " [TSUNAMI WARNING]" if r["tsunami"] else ""
        alert_flag = f" [ALERT: {r['alert'].upper()}]" if r["alert"] else ""
        print(f"M{r['magnitude']:.1f} | {r['time']} | {r['place']} (Lat: {r['latitude']:.3f}, Lon: {r['longitude']:.3f}, Depth: {r['depth_km']}km){tsunami_flag}{alert_flag}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, json.JSONDecodeError) as err:
        print(f"USGS feed request failed: {err}", file=sys.stderr)
        sys.exit(1)

