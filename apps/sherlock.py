#!/usr/bin/env python3
import argparse
import os
from astra_common import executable, run

parser = argparse.ArgumentParser(description="Run Sherlock for an explicitly authorized public handle")
parser.add_argument("username")
args = parser.parse_args()
allowed = {item.strip() for item in os.getenv("ASTRA_AUTHORIZED_HANDLES", "").split(",") if item.strip()}
if args.username not in allowed:
    raise SystemExit("Handle is not listed in ASTRA_AUTHORIZED_HANDLES.")
raise SystemExit(run([executable("SHERLOCK_CMD", "sherlock"), args.username]))
