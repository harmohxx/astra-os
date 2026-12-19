#!/usr/bin/env python3
import argparse
import os
from astra_common import executable, run

parser = argparse.ArgumentParser(description="Inspect a local binary with real tooling")
parser.add_argument("path")
parser.add_argument("--radare", action="store_true", help="open radare2 after ELF metadata inspection")
args = parser.parse_args()
if not os.path.isfile(args.path):
    raise SystemExit(f"File does not exist: {args.path}")
status = run([executable("READELF_CMD", "readelf"), "--all", args.path])
if status == 0 and args.radare:
    status = run([executable("RADARE2_CMD", "r2"), "-A", args.path])
raise SystemExit(status)
