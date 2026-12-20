#!/usr/bin/env python3
"""ASTRA adapter for Prometheus, Grafana & Netdata observability stack."""
import argparse
import json
import os
import shutil
import urllib.request
from astra_common import find_binary, require_target

STACK = {
    "prometheus": {
        "repo": "https://github.com/prometheus/prometheus",
        "binary": "prometheus",
        "env_url": "PROMETHEUS_URL",
        "health_path": "/-/healthy",
    },
    "grafana": {
        "repo": "https://github.com/grafana/grafana",
        "binary": "grafana-server",
        "env_url": "GRAFANA_URL",
        "health_path": "/api/health",
    },
    "netdata": {
        "repo": "https://github.com/netdata/netdata",
        "binary": "netdata",
        "env_url": "NETDATA_URL",
        "health_path": "/api/v1/info",
    },
}


def status():
    result = {}
    for name, info in STACK.items():
        path = find_binary(f"{name.upper()}_CMD", info["binary"])
        result[name] = {
            "repo": info["repo"],
            "installed": bool(path),
            "binary": path,
            "url_configured": bool(os.getenv(info["env_url"])),
            "url": os.getenv(info["env_url"]) or None,
        }
    return {
        "app": "observability",
        "role": "Fleet Metrics, Time-Series Telemetry, Alerting & Dashboards",
        "components": result,
    }


def probe(component):
    info = STACK[component]
    base = os.getenv(info["env_url"], "").rstrip("/")
    if not base:
        raise SystemExit(f"Set {info['env_url']} to probe {component}.")
    require_target(base)
    req = urllib.request.Request(
        f"{base}{info['health_path']}",
        headers={"User-Agent": "ASTRA-OS/0.1"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            print(resp.read().decode("utf-8", errors="replace")[:2000])
    except OSError as error:
        raise SystemExit(f"{component} probe failed: {error}")


def main():
    parser = argparse.ArgumentParser(description="ASTRA Observability Stack adapter")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("status", help="Inspect local Prometheus/Grafana/Netdata status")
    probe_p = sub.add_parser("probe", help="Probe a configured observability endpoint")
    probe_p.add_argument("component", choices=list(STACK.keys()))
    args = parser.parse_args()
    if not args.action or args.action == "status":
        print(json.dumps(status(), indent=2))
        return 0
    if args.action == "probe":
        probe(args.component)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
