#!/usr/bin/env python3
import argparse
from astra_common import executable, run

parser = argparse.ArgumentParser(description="Use a connected Meshtastic/LoRa node via its official CLI")
parser.add_argument("--port", required=True, help="serial device connected to the authorized radio")
parser.add_argument("--nodes", action="store_true", help="list nodes from the connected mesh")
parser.add_argument("--send", metavar="TEXT", help="send text over the configured mesh")
args = parser.parse_args()
if not args.nodes and not args.send:
    raise SystemExit("Choose --nodes or --send.")
command = [executable("MESHTASTIC_CMD", "meshtastic"), "--port", args.port]
command += ["--nodes"] if args.nodes else ["--sendtext", args.send]
raise SystemExit(run(command))
