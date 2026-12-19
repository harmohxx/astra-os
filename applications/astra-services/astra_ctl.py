#!/usr/bin/env python3
"""Operator CLI for the local ASTRA services store."""
import argparse
from astra_services import AstraStore

parser = argparse.ArgumentParser()
parser.add_argument("--state-dir", default="./astra-state")
commands = parser.add_subparsers(dest="command", required=True)
commands.add_parser("init")
user = commands.add_parser("user-add"); user.add_argument("actor"); user.add_argument("username"); user.add_argument("role")
case = commands.add_parser("case-create"); case.add_argument("actor"); case.add_argument("title"); case.add_argument("scope")
evidence = commands.add_parser("evidence-add"); evidence.add_argument("actor"); evidence.add_argument("case_id"); evidence.add_argument("path")
report = commands.add_parser("case-report"); report.add_argument("actor"); report.add_argument("case_id"); report.add_argument("path")
verify = commands.add_parser("evidence-verify"); verify.add_argument("actor"); verify.add_argument("evidence_id")
geo = commands.add_parser("geo-import"); geo.add_argument("actor"); geo.add_argument("path")
incident = commands.add_parser("incident-create"); incident.add_argument("actor"); incident.add_argument("title"); incident.add_argument("category"); incident.add_argument("severity"); incident.add_argument("source"); incident.add_argument("--latitude", type=float); incident.add_argument("--longitude", type=float)
commands.add_parser("audit-verify")
args = parser.parse_args(); store = AstraStore(args.state_dir); store.initialize()
if args.command == "init": print("initialized")
elif args.command == "user-add": store.add_user(args.actor, args.username, args.role)
elif args.command == "case-create": print(store.create_case(args.actor, args.title, args.scope))
elif args.command == "evidence-add": print(*store.add_evidence(args.actor, args.case_id, args.path))
elif args.command == "case-report": print(store.case_report(args.actor, args.case_id, args.path))
elif args.command == "evidence-verify": print("verified" if store.verify_evidence(args.actor, args.evidence_id) else "FAILED")
elif args.command == "geo-import": print(store.import_geojson(args.actor, args.path))
elif args.command == "incident-create": print(store.create_incident(args.actor, args.title, args.category, args.severity, args.source, args.latitude, args.longitude))
elif args.command == "audit-verify": print("verified" if store.verify_audit() else "FAILED")
