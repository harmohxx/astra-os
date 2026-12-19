#!/usr/bin/env python3
import argparse
from astra_common import executable, require_target, run

parser = argparse.ArgumentParser(description="Run SpiderFoot against an authorized target")
parser.add_argument("target")
parser.add_argument("--modules", default="", help="comma-separated SpiderFoot modules")
args = parser.parse_args()
require_target(args.target)
command = [executable("SPIDERFOOT_CMD", "sf.py"), "-s", args.target, "-q"]
if args.modules:
    command += ["-m", args.modules]
raise SystemExit(run(command))
