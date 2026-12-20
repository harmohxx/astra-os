#!/usr/bin/env python3
"""ASTRA Connect: Integration & Hardware Peripheral Registry.

Manages authorized configurations for SDR, GPS, LoRa/Meshtastic,
and open intelligence feed adapters with strict parameter validation.
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = Path(os.getenv("ASTRA_CONNECT_CONFIG", ROOT / "runtime" / "connect_profiles.json"))

DEFAULT_PROFILES = {
    "cisa_feed": {
        "type": "feed",
        "name": "CISA Known Exploited Vulnerabilities",
        "url": "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json",
        "enabled": True,
        "interval_seconds": 3600,
    },
    "usgs_seismic": {
        "type": "feed",
        "name": "USGS Earthquake Hazards Feed",
        "url": "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson",
        "enabled": True,
        "interval_seconds": 900,
    },
    "noaa_alerts": {
        "type": "feed",
        "name": "NOAA / NWS Active Alerts",
        "url": "https://api.weather.gov/alerts/active",
        "enabled": True,
        "interval_seconds": 600,
    },
    "gps_serial": {
        "type": "hardware_serial",
        "name": "NMEA GPS Receiver",
        "device": "/dev/ttyUSB0",
        "baudrate": 9600,
        "enabled": False,
    },
    "sdr_adsb": {
        "type": "hardware_sdr",
        "name": "RTL-SDR ADS-B 1090MHz Receiver",
        "frequency_mhz": 1090.0,
        "gain": "auto",
        "enabled": False,
    },
    "lora_meshtastic": {
        "type": "hardware_mesh",
        "name": "LoRa Meshtastic Node",
        "interface": "serial",
        "device": "/dev/ttyACM0",
        "channel": "LongFast",
        "enabled": False,
    },
    "wazuh_manager": {
        "type": "siem_xdr",
        "name": "Wazuh SIEM/XDR Manager",
        "url_env": "WAZUH_API_URL",
        "enabled": False,
    },
    "opencti_tip": {
        "type": "threat_intel",
        "name": "OpenCTI Threat Intelligence Platform",
        "url_env": "OPENCTI_URL",
        "enabled": False,
    },
    "misp_sharing": {
        "type": "threat_intel",
        "name": "MISP Threat Sharing Platform",
        "url_env": "MISP_URL",
        "enabled": False,
    },
    "arkime_nsm": {
        "type": "nsm_pcap",
        "name": "Arkime Full Packet Capture Viewer",
        "url_env": "ARKIME_VIEWER_URL",
        "enabled": False,
    },
    "dfir_iris": {
        "type": "case_mgmt",
        "name": "DFIR-IRIS Incident Response Platform",
        "url_env": "DFIR_IRIS_URL",
        "enabled": False,
    },
    "timesketch": {
        "type": "forensics",
        "name": "Timesketch Collaborative Timeline",
        "url_env": "TIMESKETCH_URL",
        "enabled": False,
    },
    "kismet_sensor": {
        "type": "rf_sensor",
        "name": "Kismet Wireless/RF/SDR Sensor",
        "url_env": "KISMET_URL",
        "enabled": False,
    },
    "opentak_server": {
        "type": "tactical_sa",
        "name": "OpenTAKServer (ATAK/iTAK CoT Relay)",
        "url_env": "OPENTAK_URL",
        "enabled": False,
    },
    "prometheus_stack": {
        "type": "observability",
        "name": "Prometheus / Grafana / Netdata Telemetry",
        "url_env": "PROMETHEUS_URL",
        "enabled": False,
    },
}


def load_profiles(config_path=DEFAULT_CONFIG_PATH):
    if not config_path.exists():
        save_profiles(DEFAULT_PROFILES, config_path)
        return DEFAULT_PROFILES
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return DEFAULT_PROFILES


def save_profiles(profiles, config_path=DEFAULT_CONFIG_PATH):
    config_path.parent.mkdir(parents=True, exist_ok=True)
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(profiles, f, indent=2)


def main():
    parser = argparse.ArgumentParser(description="ASTRA Connect: Sensor & Integration Profile Registry")
    subparsers = parser.add_subparsers(dest="command")

    # list
    subparsers.add_parser("list", help="List all registered integrations and hardware profiles")

    # get
    get_p = subparsers.add_parser("get", help="Get configuration for a specific profile")
    get_p.add_argument("profile_name", help="Profile identifier")

    # toggle
    toggle_p = subparsers.add_parser("toggle", help="Enable or disable a profile")
    toggle_p.add_argument("profile_name", help="Profile identifier")
    toggle_p.add_argument("state", choices=["enable", "disable"], help="New state")

    args = parser.parse_args()
    profiles = load_profiles()

    if not args.command or args.command == "list":
        print("ASTRA Connect Integration Registry:")
        print(f"{'PROFILE ID':<20} | {'TYPE':<16} | {'STATUS':<10} | {'NAME'}")
        print("-" * 75)
        for pid, data in profiles.items():
            status = "ENABLED" if data.get("enabled") else "DISABLED"
            ptype = data.get("type", "unknown")
            name = data.get("name", pid)
            print(f"{pid:<20} | {ptype:<16} | {status:<10} | {name}")
        return

    if args.command == "get":
        if args.profile_name not in profiles:
            print(f"Error: Profile '{args.profile_name}' not found.", file=sys.stderr)
            sys.exit(1)
        print(json.dumps(profiles[args.profile_name], indent=2))

    if args.command == "toggle":
        if args.profile_name not in profiles:
            print(f"Error: Profile '{args.profile_name}' not found.", file=sys.stderr)
            sys.exit(1)
        profiles[args.profile_name]["enabled"] = (args.state == "enable")
        save_profiles(profiles)
        print(f"[+] Updated '{args.profile_name}' status to: {args.state.upper()}D")


if __name__ == "__main__":
    main()
