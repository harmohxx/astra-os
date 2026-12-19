#!/usr/bin/env python3
import argparse
import json
import os
import urllib.parse
import urllib.request
from astra_common import require_target

parser = argparse.ArgumentParser(description="Query one authorized host through the real Shodan API")
parser.add_argument("host")
args = parser.parse_args()
require_target(args.host)
key = os.getenv("SHODAN_API_KEY")
if not key:
    raise SystemExit("Set SHODAN_API_KEY.")
url = "https://api.shodan.io/shodan/host/" + urllib.parse.quote(args.host) + "?key=" + urllib.parse.quote(key)
try:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ASTRA-OS/0.1"}), timeout=30) as response:
        print(json.dumps(json.load(response), indent=2, sort_keys=True))
except OSError as error:
    raise SystemExit(f"Shodan request failed: {error}")
