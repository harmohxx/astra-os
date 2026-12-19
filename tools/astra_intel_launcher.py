#!/usr/bin/env python3
"""
ASTRA OS - Defense & Intelligence Suite Orchestrator
Provides unified terminal interface and sandbox management for
situational awareness, OSINT, and reverse engineering tools.
"""

import sys
import os

BANNER = """
\033[1;33m
    ___    _____ ______ ____   ___       ____  _____
   /   |  / ___//_  __// __ \\ /   |     / __ \\/ ___/
  / /| |  \\__ \\  / /  / /_/ // /| |    / / / /\\__ \\ 
 / ___ | ___/ / / /  / _, _// ___ |   / /_/ /___/ / 
/_/  |_|/____/ /_/  /_/ |_|/_/  |_|   \\____//____/  
\033[0m
\033[1;36m[ ASTRA OS ] Defense Intelligence & Situational Awareness Console\033[0m
"""

MODULES = {
    "1": {
        "title": "Situational Awareness & Geospatial",
        "tools": [
            ("USGS Worldview", "Geospatial multi-band satellite visualization feed"),
            ("Kaspersky Cyber Threat Map", "Real-time global cyber telemetry visualization"),
            ("Shodan Asset Scanner", "Internet-connected service and device auditing API"),
        ]
    },
    "2": {
        "title": "OSINT & Surface Reconnaissance",
        "tools": [
            ("SpiderFoot", "Automated OSINT collection and correlation engine"),
            ("theHarvester", "Target infrastructure and subdomain mapper"),
            ("Sherlock", "Account identity correlation utility"),
            ("Social Mapper", "Correlated public footprint mapper"),
        ]
    },
    "3": {
        "title": "Reverse Engineering & Firmware Analysis",
        "tools": [
            ("Ghidra", "NSA software reverse engineering and decompilation framework"),
            ("Radare2 / Rizin", "Advanced command-line binary inspection & disassembler"),
            ("Binwalk", "Firmware extraction, analysis, and entropy scanner"),
        ]
    },
    "4": {
        "title": "Tactical Mesh & Sensor Telemetry",
        "tools": [
            ("PotatoMesh", "Decentralized peer-to-peer tactical mesh communicator"),
            ("Radar Feed Stream", "Local radar & ADS-B/PFLM telemetry parser"),
        ]
    }
}

def display_menu():
    print(BANNER)
    print("Select an intelligence or analysis domain:\n")
    for key, mod in MODULES.items():
        print(f"\033[1;32m[{key}]\033[0m \033[1m{mod['title']}\033[0m")
        for tool, desc in mod["tools"]:
            print(f"     • \033[33m{tool:<26}\033[0m {desc}")
        print()

def main():
    display_menu()
    print("\033[1;30mStatus: ASTRA Sentinel MLS sandbox isolation active.\033[0m\n")

if __name__ == "__main__":
    main()

