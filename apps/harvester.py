#!/usr/bin/env python3
import argparse
from astra_common import executable, require_target, run

parser = argparse.ArgumentParser(description="Run theHarvester for an authorized domain")
parser.add_argument("domain")
parser.add_argument("--source", default="all")
args = parser.parse_args()
require_target(args.domain)
raise SystemExit(run([executable("THEHARVESTER_CMD", "theHarvester"), "-d", args.domain, "-b", args.source]))
