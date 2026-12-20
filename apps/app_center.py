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
    "9":  ("Public ADS-B Aircraft Feed",                     "radar.py", "Public ADS-B reports; not primary radar or AIS"),
    "25": ("Domain Awareness (Air / Authorized AIS)",       "domain_awareness.py", "Live public ADS-B plus operator-configured AIS"),
    "10": ("GhostTrack Egress & Route Analyzer",              "ghosttrack.py", "Network route tracing & leak verification"),
    "11": ("Wazuh SIEM / XDR & Compliance Monitor",           "wazuh.py", "Log aggregation, FIM, NIST/ISO/CIS auditing"),
    "12": ("Velociraptor EDR & Live Forensics",               "velociraptor.py", "Endpoint hunting & VQL forensic collection"),
    "13": ("Falco eBPF Runtime Threat Detection",             "falco.py", "Kernel syscall monitoring & anomaly alerts"),
    "14": ("Sigma Detection Rule Engine",                     "sigma_rules.py", "Vendor-neutral SIEM detection signatures"),
    "15": ("OpenCTI Threat Intelligence Platform",            "opencti.py", "STIX2/MITRE ATT&CK knowledge graph"),
    "16": ("MISP Threat Sharing & IoC Exchange",              "misp.py", "Inter-agency malware & IoC sharing"),
    "17": ("Arkime Full Packet Capture (NSM)",                "arkime.py", "PCAP indexing & session forensic search"),
    "18": ("DFIR-IRIS Case Management",                       "dfir_iris.py", "Collaborative SOC incident casework"),
    "19": ("Timesketch Forensic Timeline",                    "timesketch.py", "Multi-source timeline correlation"),
    "20": ("Volatility 3 Memory Forensics",                   "volatility.py", "RAM dump inspection & malware extraction"),
    "21": ("Trivy Vulnerability & SBOM Scanner",              "trivy.py", "CVE, secret, misconfig & CycloneDX SBOM"),
    "22": ("Kismet RF / Wireless Sensor Monitor",             "kismet.py", "Wi-Fi, Bluetooth, BLE & SDR WIDS"),
    "23": ("OpenTAKServer Tactical SA Relay",                 "opentak.py", "ATAK/iTAK/WinTAK Cursor-on-Target server"),
    "24": ("Prometheus / Grafana / Netdata Stack",            "observability.py", "Fleet metrics, alerting & SOC dashboards"),
    "26": ("Suricata Network IDS",                           "suricata.py", "Authorized network intrusion detection and telemetry"),
    "27": ("osquery Endpoint Inventory",                     "osquery.py", "Local endpoint posture queries"),
    "28": ("Zeek Network Security Monitor",                  "zeek.py", "Passive protocol and network-security logging"),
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

