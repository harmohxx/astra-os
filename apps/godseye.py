#!/usr/bin/env python3
"""God's Eye: public NASA GIBS layer discovery and map-link generator.

This client uses NASA's public Global Imagery Browse Services endpoint.  It
does not claim access to classified imagery, satellite tasking, or 0.3m data.
"""
import argparse
import datetime as dt
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET


GIBS_CAPABILITIES = (
    "https://gibs.earthdata.nasa.gov/wmts/epsg4326/best/1.0.0/"
    "WMTSCapabilities.xml"
)
WORLDVIEW = "https://worldview.earthdata.nasa.gov/"
NS = {"wmts": "http://www.opengis.net/wmts/1.0"}


def fetch_layers():
    request = urllib.request.Request(GIBS_CAPABILITIES, headers={"User-Agent": "ASTRA-OS/0.1"})
    with urllib.request.urlopen(request, timeout=30) as response:
        root = ET.fromstring(response.read())
    layers = []
    for layer in root.findall(".//wmts:Layer", NS):
        identifier = layer.findtext("wmts:Identifier", namespaces=NS)
        title = layer.findtext("wmts:Title", namespaces=NS)
        if identifier and title:
            layers.append((identifier, title))
    return layers


def worldview_link(latitude, longitude, date):
    # Worldview accepts a location fragment; it remains user-controlled and
    # opens the public viewer rather than asserting that ASTRA hosts imagery.
    fragment = urllib.parse.urlencode({"v": f"{longitude},{latitude},{longitude},{latitude}", "t": date})
    return WORLDVIEW + "?" + fragment


def main():
    parser = argparse.ArgumentParser(description="Discover real public NASA GIBS imagery layers")
    parser.add_argument("--layers", action="store_true", help="fetch and list available GIBS layers")
    parser.add_argument("--coords", nargs=2, type=float, metavar=("LAT", "LON"), help="generate a NASA Worldview link")
    parser.add_argument("--date", default=dt.date.today().isoformat(), help="ISO-8601 imagery date")
    args = parser.parse_args()

    if args.layers:
        for identifier, title in fetch_layers():
            print(f"{identifier}\t{title}")
        return
    if args.coords:
        latitude, longitude = args.coords
        if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            raise SystemExit("Latitude must be [-90, 90] and longitude [-180, 180].")
        try:
            dt.date.fromisoformat(args.date)
        except ValueError:
            raise SystemExit("--date must use YYYY-MM-DD.")
        print(worldview_link(latitude, longitude, args.date))
        return
    parser.print_help()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ET.ParseError) as error:
        print(f"God's Eye data request failed: {error}", file=sys.stderr)
        sys.exit(1)
