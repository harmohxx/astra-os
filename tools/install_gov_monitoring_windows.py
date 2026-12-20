#!/usr/bin/env python3
"""Download and install real, native Windows monitoring binaries into runtime/tools/.

Installs only lightweight, portable, officially released open-source tools
that run natively on Windows without admin/UAC or Linux kernel dependencies:
  - Trivy (aquasecurity/trivy)
  - Velociraptor (Velocidex/velociraptor)
  - Prometheus (prometheus/prometheus)
"""
import io
import json
import os
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "runtime" / "tools"
HEADERS = {"User-Agent": "ASTRA-OS-Installer/0.1", "Accept": "application/vnd.github+json"}


def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def download_file(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "ASTRA-OS-Installer/0.1"})
    with urllib.request.urlopen(req, timeout=180) as resp, open(dest, "wb") as out:
        shutil.copyfileobj(resp, out)


def find_asset(release, matcher):
    for asset in release.get("assets", []):
        name = asset.get("name", "")
        if matcher(name):
            return name, asset.get("browser_download_url")
    return None, None


def install_trivy():
    dest = TOOLS_DIR / "trivy.exe"
    if dest.exists():
        print(f"[SKIP] trivy already installed at {dest}")
        return True
    rel = fetch_json("https://api.github.com/repos/aquasecurity/trivy/releases/latest")
    name, url = find_asset(
        rel,
        lambda n: n.lower().endswith(".zip") and "windows-64bit" in n.lower(),
    )
    if not url:
        print("[FAIL] Could not find Trivy Windows 64-bit zip asset.")
        return False
    print(f"[DOWN] {name}")
    zip_path = TOOLS_DIR / name
    download_file(url, zip_path)
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.namelist():
            if member.lower().endswith("trivy.exe"):
                with zf.open(member) as src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out)
                break
    zip_path.unlink(missing_ok=True)
    print(f"[OK]   trivy -> {dest}")
    return dest.exists()


def install_velociraptor():
    dest = TOOLS_DIR / "velociraptor.exe"
    if dest.exists():
        print(f"[SKIP] velociraptor already installed at {dest}")
        return True
    rel = fetch_json("https://api.github.com/repos/Velocidex/velociraptor/releases/latest")
    name, url = find_asset(
        rel,
        lambda n: "windows-amd64.exe" in n.lower() and not n.lower().endswith(".sig"),
    )
    if not url:
        print("[FAIL] Could not find Velociraptor Windows amd64 exe asset.")
        return False
    print(f"[DOWN] {name}")
    download_file(url, dest)
    print(f"[OK]   velociraptor -> {dest}")
    return dest.exists()


def install_prometheus():
    dest = TOOLS_DIR / "prometheus.exe"
    if dest.exists():
        print(f"[SKIP] prometheus already installed at {dest}")
        return True
    rel = fetch_json("https://api.github.com/repos/prometheus/prometheus/releases/latest")
    name, url = find_asset(
        rel,
        lambda n: n.lower().endswith(".zip") and "windows-amd64" in n.lower(),
    )
    if not url:
        print("[FAIL] Could not find Prometheus Windows amd64 zip asset.")
        return False
    print(f"[DOWN] {name}")
    zip_path = TOOLS_DIR / name
    download_file(url, zip_path)
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.namelist():
            base = os.path.basename(member).lower()
            if base in ("prometheus.exe", "promtool.exe"):
                with zf.open(member) as src, open(TOOLS_DIR / base, "wb") as out:
                    shutil.copyfileobj(src, out)
    zip_path.unlink(missing_ok=True)
    print(f"[OK]   prometheus -> {dest}")
    return dest.exists()


def main():
    TOOLS_DIR.mkdir(parents=True, exist_ok=True)
    results = {}
    for label, fn in (
        ("trivy", install_trivy),
        ("velociraptor", install_velociraptor),
        ("prometheus", install_prometheus),
    ):
        try:
            results[label] = fn()
        except Exception as exc:
            print(f"[ERR]  {label}: {exc}")
            results[label] = False
    print("\nSummary:", json.dumps(results, indent=2))
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
