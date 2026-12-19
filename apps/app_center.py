#!/usr/bin/env python3
"""
ASTRA OS - Master Application Launcher & Control Hub
Launches all defense, OSINT, reverse engineering, and situational awareness apps.
"""

import sys
import os
import subprocess

APPS = {
    "1":  ("God's Eye (USGS / Orbital / Earth Observation)", "godseye.py", "Geospatial, NASA Worldview & multi-band imagery"),
    "2":  ("Cyber Threat Map (Kaspersky Live Stream)",        "threatmap.py", "Global attack visualizer, DDoS & IOC feeds"),
    "3":  ("SpiderFoot Attack Surface Auditor",               "spiderfoot.py", "Automated OSINT asset discovery & correlation"),
    "4":  ("theHarvester Reconnaissance Engine",              "harvester.py", "Subdomain, infrastructure & DNS mapping"),
    "5":  ("Sherlock Handle & Identity Audit",                "sherlock.py", "Social identity and handle verification"),
    "6":  ("Shodan Exposed Device Scanner",                   "shodan.py", "Internet IoT, SCADA, and exposed port intelligence"),
    "7":  ("Reverse Engineering Suite (Ghidra/Radare2)",      "reverse.py", "Decompilation, binary disassembly & firmware audit"),
    "8":  ("PotatoMesh Tactical Mesh Communicator",           "potatomesh.py", "Decentralized P2P encrypted LoRa mesh radio"),
    "9":  ("PFLM Radar & Air Situation Stream",               "radar.py", "ADS-B, primary radar & marine tracking"),
    "10": ("GhostTrack Egress & Route Analyzer",              "ghosttrack.py", "Network route tracing & leak verification"),
}

def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    while True:
        print("\033[1;33m" + "═" * 70)
        print("          ★ ASTRA OS — DEFENSE APPLICATION LAUNCHER ★          ")
        print("═" * 70 + "\033[0m")
        print("\033[1;36mSelect an Application to Launch:\033[0m\n")
        
        for num, (name, _, desc) in APPS.items():
            print(f"  \033[1;32m[{num:>2}]\033[0m \033[1m{name:<42}\033[0m \033[30;1m{desc}\033[0m")
            
        print("\n  \033[1;31m[ 0]\033[0m Exit Launcher")
        print("\033[1;33m" + "═" * 70 + "\033[0m")
        
        choice = input("Enter application number: ").strip()
        if choice in ["0", "q", "exit"]:
            print("[*] Returning to ASTRA shell.")
            break
            
        if choice in APPS:
            name, filename, _ = APPS[choice]
            app_path = os.path.join(script_dir, filename)
            print(f"\n\033[1;32m[+] Launching {name}...\033[0m\n")
            if os.path.isfile(app_path):
                subprocess.run([sys.executable, app_path])
            else:
                # If deployed in rootfs /bin
                cmd = f"astra-{filename.replace('.py', '')}"
                subprocess.run([cmd], shell=True)
            print("\nPress ENTER to return to Application Launcher...")
            input()
        else:
            print("\033[1;31m[-] Invalid selection. Try again.\033[0m\n")

if __name__ == "__main__":
    main()

