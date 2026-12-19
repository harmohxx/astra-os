#!/usr/bin/env python3
import argparse
from astra_common import executable, require_target, run

parser = argparse.ArgumentParser(description="Trace an explicitly authorized network route")
parser.add_argument("target")
args = parser.parse_args()
require_target(args.target)
raise SystemExit(run([executable("TRACEROUTE_CMD", "traceroute"), "-n", "-w", "2", "-q", "1", args.target]))
