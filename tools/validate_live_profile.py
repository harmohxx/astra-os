#!/usr/bin/env python3
"""Validate that the ASTRA live-build desktop profile is internally complete.

This is a source-level check. It does not claim an ISO was built or booted.
"""
from pathlib import Path
import configparser
import sys


ROOT = Path(__file__).resolve().parents[1]
DESKTOP_DIR = ROOT / "apps" / "desktop"
RUNTIME_BIN = ROOT / "runtime" / "bin"
PACKAGE_LIST_DIR = ROOT / "build" / "live-build" / "config" / "package-lists"
REQUIRED_FILES = (
    "applications/astra-eye/astra_eye.py",
    "applications/astra-connect/astra_connect.py",
    "applications/astra-command/astra_command.py",
    "applications/astra-command/astra_dashboard.py",
    "applications/astra-sentinel/sentinel_status.py",
    "applications/astra-sentinel/astra_shield.py",
    "assets/nasa_blue_marble_2048.jpg",
    "system/security/nftables.conf",
    "system/security/99-astra-hardening.conf",
    "system/security/99-astra.rules",
    "system/security/apparmor/usr.lib.astra.astra_api.py",
    "build/live-build/auto/config",
    "build/live-build/config/archives/debian-security.list.chroot",
    "build/live-build/config/archives/debian-security.list.binary",
    "build/live-build/config/hooks/normal/010-astra-identity.hook.chroot",
    "build/live-build/config/hooks/normal/020-astra-services.hook.chroot",
    "build/live-build/config/hooks/normal/030-astra-applications.hook.chroot",
    "build/live-build/config/hooks/normal/040-astra-hardening.hook.chroot",
    "build/live-build/config/hooks/normal/050-astra-desktop.hook.chroot",
    "build/live-build/config/package-lists/astra-core.list.chroot",
    "build/live-build/config/package-lists/astra-security.list.chroot",
    "build/live-build/config/package-lists/astra-wincompat.list.chroot",
)
REQUIRED_PACKAGES = {
    "xfce4",
    "xfce4-whiskermenu-plugin",
    "xfce4-taskmanager",
    "thunar",
    "lightdm",
    "lightdm-gtk-greeter",
    "network-manager-gnome",
    "xfce4-terminal",
    "pipewire",
    "firefox-esr",
    "xdg-utils",
    "nftables",
    "apparmor",
    "auditd",
    "firejail",
    "bubblewrap",
    "lynis",
    "cryptsetup",
    "wine",
}
REQUIRED_LAUNCHERS = (
    "astra-ctl",
    "astra-dashboard",
    "astra-shield",
    "astra-eye",
    "astra-command",
    "astra-sentinel",
    "astra-connect",
    "astra-godseye",
)


def _read_packages(directory):
    packages = set()
    for list_file in directory.glob("*.list.chroot"):
        for line in list_file.read_text(encoding="utf-8").splitlines():
            stripped = line.split("#", 1)[0].strip()
            if stripped:
                packages.update(stripped.split())
    return packages


def main():
    errors = []
    for relative in REQUIRED_FILES:
        if not (ROOT / relative).is_file():
            errors.append(f"missing required profile file: {relative}")

    packages = _read_packages(PACKAGE_LIST_DIR)
    errors.extend(
        f"required package missing from live profile: {package}"
        for package in sorted(REQUIRED_PACKAGES - packages)
    )

    for desktop_path in DESKTOP_DIR.glob("*.desktop"):
        parser = configparser.ConfigParser(interpolation=None)
        parser.read(desktop_path, encoding="utf-8")
        entry = parser["Desktop Entry"] if parser.has_section("Desktop Entry") else {}
        command = entry.get("Exec", "").split(maxsplit=1)[0]
        if command.startswith("astra-") and not (RUNTIME_BIN / command).is_file():
            errors.append(f"desktop launcher has no runtime command: {desktop_path.name} -> {command}")

    hook = (ROOT / "build/live-build/config/hooks/normal/030-astra-applications.hook.chroot").read_text(encoding="utf-8")
    for launcher in REQUIRED_LAUNCHERS:
        if f"runtime/bin/{launcher}" not in hook:
            errors.append(f"live-build hook does not install launcher: {launcher}")

    live_build_config = (ROOT / "build/live-build/auto/config").read_text(encoding="utf-8")
    if "--security false" not in live_build_config:
        errors.append("live-build profile does not disable the obsolete generated security archive")

    for archive_name in (
        "debian-security.list.chroot",
        "debian-security.list.binary",
    ):
        archive = ROOT / "build/live-build/config/archives" / archive_name
        if archive.is_file():
            source = archive.read_text(encoding="utf-8")
            if "@PARENT_DISTRIBUTION@-security" not in source:
                errors.append(f"security archive does not use the bookworm-security suite: {archive_name}")
            if "/updates" in source:
                errors.append(f"security archive uses obsolete /updates suite: {archive_name}")

    if errors:
        print("FAIL: ASTRA live profile validation")
        print(*[f"- {error}" for error in errors], sep="\n")
        return 1
    print(f"PASS: ASTRA live desktop profile is internally complete ({len(packages)} packages declared).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
