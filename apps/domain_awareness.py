#!/usr/bin/env python3
"""Public air and operator-configured AIS maritime domain awareness.

Aircraft data is received from the public ADS-B Exchange-compatible ADSB.lol
endpoint.  Ship data is deliberately not scraped: it is read only from an
operator-configured, HTTPS AIS API that is inside ``ASTRA_AUTHORIZED_SCOPE``.
Neither source is primary radar, nor is it guaranteed complete or current.
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
import urllib.parse
import urllib.request

from astra_common import require_target

ADSB_URL = "https://api.adsb.lol/v2/lat/{lat}/lon/{lon}/dist/{distance}"
USER_AGENT = "ASTRA-OS/0.1 domain-awareness"


def fetch_json(url, headers=None):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def aircraft_records(latitude, longitude, distance):
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180 or not 1 <= distance <= 250:
        raise ValueError("coordinates must be valid and distance must be 1-250 nautical miles")
    data = fetch_json(ADSB_URL.format(lat=latitude, lon=longitude, distance=distance))
    return [{"kind": "aircraft", "icao24": item.get("hex"), "callsign": (item.get("flight") or "").strip() or None,
             "registration": item.get("r"), "type": item.get("t"), "altitude_baro": item.get("alt_baro"),
             "ground_speed": item.get("gs"), "track": item.get("track"), "latitude": item.get("lat"),
             "longitude": item.get("lon"), "seen_seconds": item.get("seen")} for item in data.get("ac", [])]


def ship_records(api_url, token):
    """Normalize common REST AIS shapes; endpoint and credentials stay operator-owned."""
    parsed = urllib.parse.urlparse(api_url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("ASTRA_AIS_API_URL must be an absolute https URL")
    require_target(api_url)
    if not token:
        raise ValueError("ASTRA_AIS_API_TOKEN is required for live ship data")
    data = fetch_json(api_url, {"Authorization": f"Bearer {token}"})
    candidates = data.get("ships", data.get("vessels", data.get("data", data))) if isinstance(data, dict) else data
    if not isinstance(candidates, list):
        raise ValueError("AIS endpoint response must contain a ships, vessels, or data list")
    def first_value(item, *keys):
        for key in keys:
            if key in item and item[key] is not None:
                return item[key]
        return None

    records = []
    for item in candidates:
        if not isinstance(item, dict):
            continue
        records.append({"kind": "ship", "mmsi": first_value(item, "mmsi", "MMSI"),
                        "name": first_value(item, "name", "shipname", "NAME"),
                        "imo": first_value(item, "imo", "IMO"), "type": first_value(item, "type", "ship_type"),
                        "latitude": first_value(item, "lat", "latitude", "LAT"),
                        "longitude": first_value(item, "lon", "longitude", "LON"),
                        "speed": first_value(item, "sog", "speed"), "course": first_value(item, "cog", "course"),
                        "timestamp": first_value(item, "timestamp", "last_updated")})
    return records


def save_collection(state_dir, actor, sources, records):
    services_dir = Path(os.getenv("ASTRA_SERVICES_DIR", Path(__file__).resolve().parents[1] / "applications" / "astra-services"))
    if str(services_dir) not in sys.path:
        sys.path.insert(0, str(services_dir))
    from astra_services import AstraStore
    store = AstraStore(state_dir)
    try:
        store.initialize()
        return store.record_collection(actor, sources, records, datetime.now(timezone.utc).replace(microsecond=0).isoformat())
    finally:
        store.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description="ASTRA public ADS-B and authorized AIS monitor")
    parser.add_argument("--aircraft", nargs=2, type=float, metavar=("LAT", "LON"), help="query public ADS-B reports")
    parser.add_argument("--distance", type=int, default=50, help="aircraft radius in nautical miles (1-250)")
    parser.add_argument("--ships", action="store_true", help="query configured authorized AIS REST endpoint")
    parser.add_argument("--save", action="store_true", help="save the retrieved snapshot and map-ready observations locally")
    parser.add_argument("--actor", help="existing authorized ASTRA user; required with --save")
    parser.add_argument("--state-dir", default=os.getenv("ASTRA_STATE_DIR", "./astra-state"), help="ASTRA SQLite state directory")
    args = parser.parse_args(argv)
    if not args.aircraft and not args.ships:
        parser.error("select --aircraft LAT LON and/or --ships")
    if args.save and not args.actor:
        parser.error("--actor is required with --save")
    output = {"sources": [], "records": []}
    try:
        if args.aircraft:
            output["records"].extend(aircraft_records(*args.aircraft, args.distance))
            output["sources"].append({"name": "ADSB.lol", "kind": "public ADS-B", "limitations": "not primary radar; coverage and freshness vary"})
        if args.ships:
            output["records"].extend(ship_records(os.getenv("ASTRA_AIS_API_URL", ""), os.getenv("ASTRA_AIS_API_TOKEN", "")))
            output["sources"].append({"name": "operator-configured AIS API", "kind": "AIS", "limitations": "AIS is cooperative and may be incomplete or delayed"})
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Domain-awareness request failed: {error}", file=sys.stderr)
        return 1
    if args.save:
        try:
            collection_id, digest, mapped = save_collection(args.state_dir, args.actor, output["sources"], output["records"])
            output["saved"] = {"collection_id": collection_id, "payload_sha256": digest, "mapped_geo_records": mapped,
                               "state_dir": str(Path(args.state_dir).resolve())}
        except (OSError, ValueError, PermissionError) as error:
            print(f"Domain-awareness save failed: {error}", file=sys.stderr)
            return 1
    print(json.dumps(output, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
