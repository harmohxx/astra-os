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
    "applications/astra-sentinel/astra_compliance.py",
    "applications/astra-attest/astra_attest.py",
    "assets/nasa_blue_marble_2048.jpg",
    "assets/astra_logo.jpg",
    "assets/branding/astra-icon-256.png",
    "assets/branding/calamares-welcome.png",
    "assets/branding/splash-640x480.png",
    "assets/branding/splash-800x600.png",
    "system/security/nftables.conf",
    "system/security/99-astra-hardening.conf",
    "system/security/99-astra.rules",
    "system/security/apparmor/usr.lib.astra.astra_api.py",
    "system/security/apparmor/usr.lib.astra.astra_ctl.py",
    "system/security/apparmor/opt.astra.astra_attest.py",
    "system/services/astra-attest.service",
    "runtime/env.template",
    "tools/secure_boot/generate_keys.sh",
    "tools/secure_boot/sign_boot_chain.sh",
    "tools/secure_boot/qemu_secure_boot_test.sh",
    "tools/bootstrap_gov_stack.sh",
    "tools/build_kernel_deb.sh",
    "tools/build_apt_repo.sh",
    ".github/workflows/build-kernel-deb.yml",
    "docs/SECURE_BOOT_ATTESTATION.md",
    "docs/INSTALL_ON_WINDOWS_PC.md",
    "build/live-build/auto/config",
    "build/live-build/config/hooks/normal/010-astra-identity.hook.chroot",
    "build/live-build/config/hooks/normal/020-astra-services.hook.chroot",
    "build/live-build/config/hooks/normal/030-astra-applications.hook.chroot",
    "build/live-build/config/hooks/normal/040-astra-hardening.hook.chroot",
    "build/live-build/config/hooks/normal/050-astra-desktop.hook.chroot",
    "build/live-build/config/hooks/normal/060-astra-installer.hook.chroot",
    "build/live-build/config/hooks/live/090-astra-branding.hook.binary",
    "build/live-build/config/includes.chroot/etc/live/config.conf.d/10-astra-user.conf",
    "build/live-build/config/includes.chroot/etc/apt/sources.list.d/astra.list.template",
    "build/live-build/config/package-lists/astra-core.list.chroot",
    "build/live-build/config/package-lists/astra-installer.list.chroot",
    "build/live-build/config/package-lists/astra-security.list.chroot",
    "build/live-build/config/archives/backports.list.chroot",
    "build/live-build/config/archives/backports.pref.chroot",
    "build/live-build/config/archives/backports.list.binary",
    "build/live-build/config/archives/backports.pref.binary",
    "build/live-build/config/package-lists/astra-wincompat.list.chroot",
)
REQUIRED_PACKAGES = {
    "sudo",
    "plymouth",
    "plymouth-themes",
    "zstd",
    "xfce4",
    "xfce4-whiskermenu-plugin",
    "xfce4-taskmanager",
    "thunar",
    "lightdm",
    "lightdm-gtk-greeter",
    "network-manager-gnome",
    "xfce4-terminal",
    "xfce4-pulseaudio-plugin",
    "xfce4-power-manager",
    "xfce4-notifyd",
    "xdg-user-dirs",
    "zram-tools",
    "power-profiles-daemon",
    "synaptic",
    "libspa-0.2-bluetooth",
    "mesa-vulkan-drivers",
    "mesa-va-drivers",
    "intel-media-va-driver",
    "ffmpeg",
    "gstreamer1.0-libav",
    "papirus-icon-theme",
    "fonts-inter",
    "winetricks",
    "zenity",
    "bluez",
    "gnome-disk-utility",
    "pipewire",
    "firefox-esr",
    "libreoffice-writer",
    "evince",
    "vlc",
    "cups",
    "timeshift",
    "xdg-utils",
    "nftables",
    "apparmor",
    "auditd",
    "firejail",
    "bubblewrap",
    "lynis",
    "cryptsetup",
    "suricata",
    "yara",
    "unattended-upgrades",
    "tpm2-tools",
    "sbsigntool",
    "efitools",
    "mokutil",
    "wine",
    "calamares",
    "calamares-settings-debian",
    "cryptsetup-initramfs",
    "keyutils",
    "lvm2",
    "squashfs-tools",
    "gparted",
    "policykit-1-gnome",
    "locales",
    "console-setup",
    "keyboard-configuration",
    "efibootmgr",
    "os-prober",
    "grub-pc-bin",
    "grub-efi-amd64-bin",
    "grub-efi-amd64-signed",
    "shim-signed",
    "exfatprogs",
    "cifs-utils",
    "firmware-linux",
    "firmware-iwlwifi",
    "firmware-realtek",
    "firmware-atheros",
    "firmware-brcm80211",
    "firmware-sof-signed",
    "firmware-misc-nonfree",
    "intel-microcode",
    "amd64-microcode",
}
REQUIRED_LAUNCHERS = (
    "astra-ctl",
    "astra-dashboard",
    "astra-shield",
    "astra-attest",
    "astra-compliance",
    "astra-eye",
    "astra-command",
    "astra-sentinel",
    "astra-connect",
    "astra-godseye",
    "astra-domain-awareness",
    "astra-extras",
    "astra-services-ctl",
)


def _read_packages(directory):
    packages = set()
    for list_file in directory.glob("*.list.chroot"):
        for line in list_file.read_text(encoding="utf-8").splitlines():
            stripped = line.split("#", 1)[0].strip()
            if stripped:
                # live-build accepts APT target-release syntax (package/suite);
                # validate the package name while preserving the profile line.
                packages.update(item.split("/", 1)[0] for item in stripped.split())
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

    installer_hook = (ROOT / "build/live-build/config/hooks/normal/060-astra-installer.hook.chroot").read_text(encoding="utf-8")
    if "astra-live-installer-autostart" not in installer_hook or "astra-live-installer.desktop" not in installer_hook:
        errors.append("installer hook is missing direct live-boot Calamares autostart launcher")

    auto_config = (ROOT / "build/live-build/auto/config").read_text(encoding="utf-8")
    if "--chroot-squashfs-compression-type zstd" not in auto_config:
        errors.append("auto/config should use zstd squashfs compression for fast live boot and install")

    desktop_hook = (ROOT / "build/live-build/config/hooks/normal/050-astra-desktop.hook.chroot").read_text(encoding="utf-8")
    if "COMPRESS=zstd" not in desktop_hook:
        errors.append("desktop hook should configure fast zstd initramfs compression")

    if errors:
        print("FAIL: ASTRA live profile validation")
        print(*[f"- {error}" for error in errors], sep="\n")
        return 1
    print(f"PASS: ASTRA live desktop profile is internally complete ({len(packages)} packages declared).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
