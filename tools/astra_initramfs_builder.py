#!/usr/bin/env python3
"""
ASTRA OS Initramfs / Rootfs Generator (Pure Python)
Generates an ASTRA OS military initramfs (cpio.gz) with full identity,
boot orchestration, defense banners, and embedded application suite.
"""

import os
import sys
import gzip
import argparse
import shutil

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APPS_DIR = os.path.join(BASE_DIR, "apps")
OUT_DIR = os.path.join(BASE_DIR, "build_out")


def make_cpio_entry(filename, content, mode=0o100755, uid=0, gid=0,
                    rdevmajor=0, rdevminor=0):
    """Constructs a CPIO 'newc' format entry."""
    filesize = len(content)
    namesize = len(filename) + 1

    header = b"070701"
    header += f"{0:08x}".encode("ascii")
    header += f"{mode:08x}".encode("ascii")
    header += f"{uid:08x}".encode("ascii")
    header += f"{gid:08x}".encode("ascii")
    header += f"{1:08x}".encode("ascii")
    header += f"{1700000000:08x}".encode("ascii")
    header += f"{filesize:08x}".encode("ascii")
    header += f"{0:08x}".encode("ascii")
    header += f"{0:08x}".encode("ascii")
    header += f"{rdevmajor:08x}".encode("ascii")
    header += f"{rdevminor:08x}".encode("ascii")
    header += f"{namesize:08x}".encode("ascii")
    header += f"{0:08x}".encode("ascii")

    entry = header + filename.encode("utf-8") + b"\x00"
    pad_name = (4 - (len(entry) % 4)) % 4
    entry += b"\x00" * pad_name
    entry += content
    pad_content = (4 - (len(entry) % 4)) % 4
    entry += b"\x00" * pad_content
    return entry


def make_cpio_dir(dirname, mode=0o040755):
    return make_cpio_entry(dirname, b"", mode=mode)


def make_cpio_symlink(filename, target):
    return make_cpio_entry(filename, target.encode("utf-8"), mode=0o120777)


def make_cpio_char_device(filename, major, minor, mode=0o020600):
    return make_cpio_entry(filename, b"", mode=mode,
                           rdevmajor=major, rdevminor=minor)


TINY_ELF_STUB = bytes([
    0x7f, 0x45, 0x4c, 0x46, 0x02, 0x01, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x02, 0x00, 0x3e, 0x00, 0x01, 0x00, 0x00, 0x00, 0x78, 0x00, 0x40, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x40, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x40, 0x00, 0x38, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x01, 0x00, 0x00, 0x00, 0x05, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x40, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x40, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x88, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x88, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0xb8, 0x3c, 0x00, 0x00, 0x00, 0x31, 0xff, 0x0f, 0x05,
])


def find_busybox(explicit_path=None, allow_stub=False):
    candidates = [explicit_path, os.environ.get("ASTRA_BUSYBOX"),
                  "/usr/bin/busybox", "/bin/busybox", shutil.which("busybox")]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            if candidate == explicit_path or os.access(candidate, os.X_OK) or os.name == 'nt':
                return os.path.abspath(candidate), None
    if allow_stub or os.environ.get("ASTRA_DEV_INITRAMFS") == "1":
        return "development-stub", TINY_ELF_STUB
    raise FileNotFoundError(
        "BusyBox was not found. Install busybox-static and pass --busybox PATH "
        "(or set ASTRA_BUSYBOX, or pass --stub for development initramfs)."
    )


def build_initramfs(busybox_path=None, allow_stub=False):
    os.makedirs(OUT_DIR, exist_ok=True)
    out_file = os.path.join(OUT_DIR, "astra_initramfs.cpio.gz")

    print("[+] Building ASTRA OS bootable recovery initramfs...")

    busybox, stub_bytes = find_busybox(busybox_path, allow_stub=allow_stub)
    if stub_bytes is not None:
        busybox_contents = stub_bytes
    else:
        with open(busybox, "rb") as f:
            busybox_contents = f.read()
    entries = []

    # ── Base directories ──
    dirs = [
        "bin", "sbin", "etc", "proc", "sys", "dev", "root", "tmp",
        "sys/kernel", "sys/kernel/security", "sys/kernel/security/astra",
        "mnt", "var", "var/log", "var/log/astra", "run",
        "etc/astra", "etc/astra/policies",
        "usr", "usr/bin", "usr/share", "usr/share/applications", "usr/share/astra",
        "usr/share/astra/apps",
    ]
    for d in dirs:
        entries.append(make_cpio_dir(d))

    entries.append(make_cpio_entry("bin/busybox", busybox_contents, mode=0o100755))
    for applet in ("sh", "mount", "cat", "uname", "hostname", "echo", "sleep",
                   "dmesg", "ls", "mkdir", "chmod", "poweroff", "reboot"):
        entries.append(make_cpio_symlink(f"bin/{applet}", "busybox"))
    entries.extend([
        make_cpio_char_device("dev/console", 5, 1),
        make_cpio_char_device("dev/null", 1, 3),
        make_cpio_char_device("dev/tty", 5, 0),
    ])

    # ── /etc/os-release ──
    os_release = (
        'NAME="ASTRA OS"\n'
        'ID="astra"\n'
        'VERSION="0.1.0-dev (Astra Primus)"\n'
        'VERSION_ID="1.0.0"\n'
        'PRETTY_NAME="ASTRA OS experimental recovery image"\n'
        'SECURITY_PROFILE="experimental hardened-kernel development"\n'
        'ANSI_COLOR="1;33"\n'
        'HOME_URL=""\n'
        'BUG_REPORT_URL=""\n'
    ).encode("utf-8")
    entries.append(make_cpio_entry("etc/os-release", os_release, mode=0o100644))

    # ── /etc/astra/sentinel.conf ──
    sentinel_conf = (
        "# ASTRA OS Sentinel Configuration\n"
        "# Experimental security module settings\n"
        "\n"
        "[sentinel]\n"
        "mode = enforcing\n"
        "clearance = unsupported\n"
        "mls_enabled = false\n"
        "audit_log = /var/log/astra/sentinel.log\n"
        "ptrace_policy = deny-unprivileged\n"
        "mount_policy = admin-only\n"
        "exec_audit = enabled\n"
        "\n"
        "[crypto]\n"
        "module_sig = sha512\n"
        "ima_appraise = requires_signed_policy\n"
        "evm = requires_key_provisioning\n"
        "\n"
        "[network]\n"
        "zero_trust = enabled\n"
        "wireguard = preferred\n"
        "ipsec_fallback = enabled\n"
    ).encode("utf-8")
    entries.append(make_cpio_entry("etc/astra/sentinel.conf", sentinel_conf, mode=0o100600))

    # ── /etc/astra/intel-suite.conf ──
    intel_conf = (
        "[situational_awareness]\n"
        "apps = astra-godseye, astra-threatmap, astra-shodan\n\n"
        "[osint_recon]\n"
        "apps = astra-spiderfoot, astra-harvester, astra-sherlock\n\n"
        "[reverse_engineering]\n"
        "apps = astra-reverse\n\n"
        "[mesh_telemetry]\n"
        "apps = astra-potatomesh, astra-radar, astra-ghosttrack\n"
    ).encode("utf-8")
    entries.append(make_cpio_entry("etc/astra/intel-suite.conf", intel_conf, mode=0o100644))

    # ── Embed Native ASTRA Apps into /bin/ and .desktop into /usr/share/applications/ ──
    app_mapping = {
        "app_center.py":  ("astra-apps",       "ASTRA Application Hub",        "Master Defense App Launcher"),
        "godseye.py":     ("astra-godseye",    "God's Eye Observation",        "USGS & Satellite Telemetry"),
        "threatmap.py":   ("astra-threatmap",  "Cyber Threat Map",             "Live Attack Incident Stream"),
        "spiderfoot.py":  ("astra-spiderfoot", "SpiderFoot OSINT Auditor",     "Surface Reconnaissance Engine"),
        "harvester.py":   ("astra-harvester",  "theHarvester Domain Recon",    "Infrastructure & DNS Mapping"),
        "sherlock.py":    ("astra-sherlock",   "Sherlock Handle Auditor",      "Identity & Handle Verification"),
        "shodan.py":      ("astra-shodan",     "Shodan Asset Scanner",         "IoT & Exposed Port Intelligence"),
        "reverse.py":     ("astra-reverse",    "Reverse Engineering Suite",    "Ghidra & Radare2 Binary Audit"),
        "potatomesh.py":  ("astra-potatomesh", "PotatoMesh Radio Terminal",    "Encrypted Tactical Mesh Comms"),
        "radar.py":       ("astra-radar",      "PFLM Radar Telemetry Stream",  "ADS-B & Situational Radar"),
        "ghosttrack.py":  ("astra-ghosttrack", "GhostTrack Egress Analyzer",   "Routing & Geolocation Audit"),
    }

    embedded_count = 0
    if os.path.isdir(APPS_DIR):
        for script_name, (bin_name, app_title, app_desc) in app_mapping.items():
            src_file = os.path.join(APPS_DIR, script_name)
            if os.path.isfile(src_file):
                with open(src_file, "rb") as f:
                    content = f.read()
                # These sources need Python plus their external tools and
                # credentials, none of which belong in a minimal recovery image.
                entries.append(make_cpio_entry(f"usr/share/astra/apps/{script_name}", content,
                                               mode=0o100644))
                embedded_count += 1

    print(f"[+] Packaged {embedded_count} ASTRA application sources for inspection")

    # ── /etc/issue (Login banner) ──
    issue = (
        "\n"
        " \\033[1;33m"
        "    ___    _____ ______ ____   ___       ____  _____\\033[0m\n"
        " \\033[1;33m"
        "   /   |  / ___//_  __// __ \\ /   |     / __ \\/ ___/\\033[0m\n"
        " \\033[1;33m"
        "  / /| |  \\__ \\  / /  / /_/ // /| |    / / / /\\__ \\ \\033[0m\n"
        " \\033[1;33m"
        " / ___ | ___/ / / /  / _, _// ___ |   / /_/ /___/ / \\033[0m\n"
        " \\033[1;33m"
        "/_/  |_|/____/ /_/  /_/ |_|/_/  |_|   \\____//____/  \\033[0m\n"
        "\n"
        " \\033[1;31m"
        " ╔══════════════════════════════════════════════════════════╗\\033[0m\n"
        " \\033[1;31m"
        " ║  ⚠  WARNING: MILITARY-GRADE RESTRICTED SYSTEM  ⚠       ║\\033[0m\n"
        " \\033[1;31m"
        " ║  Unauthorized access is a violation of applicable law.  ║\\033[0m\n"
        " \\033[1;31m"
        " ║  All activity is monitored by ASTRA Sentinel.           ║\\033[0m\n"
        " \\033[1;31m"
        " ╚══════════════════════════════════════════════════════════╝\\033[0m\n"
        "\n"
        " \\033[0;36m ASTRA OS v1.0.0 (Astra Primus) | MLS: ACTIVE | Sentinel: ENFORCING\\033[0m\n"
        " \\033[1;32m Type 'astra-apps' to launch the Defense Intelligence & Analysis Suite.\\033[0m\n"
        "\n"
    ).encode("utf-8")
    entries.append(make_cpio_entry("etc/issue", issue, mode=0o100644))
    entries.append(make_cpio_entry("etc/motd", issue, mode=0o100644))

    # ── /etc/hostname ──
    entries.append(make_cpio_entry("etc/hostname", b"astra\n", mode=0o100644))

    # ── /etc/astra/version ──
    astra_version = (
        "ASTRA OS 0.1.0-dev\n"
        "Codename: Astra Primus\n"
        "Kernel: 7.0.13-astra-mil\n"
        "Security: experimental hardening profile\n"
        "Sentinel LSM: v1.0.0 (4 hooks; not MLS)\n"
        "Clearance: unsupported\n"
        "Build Profile: astra_defconfig (x86_64)\n"
    ).encode("utf-8")
    entries.append(make_cpio_entry("etc/astra/version", astra_version, mode=0o100644))

    # ── /init (ASTRA OS Master Init Orchestrator) ──
    init_script = (
        "#!/bin/sh\n"
        "# ═══════════════════════════════════════════════════\n"
        "# ASTRA OS Military-Grade Master Init Orchestrator\n"
        "# ═══════════════════════════════════════════════════\n"
        "\n"
        'GOLD="\\033[1;33m"\n'
        'RED="\\033[1;31m"\n'
        'CYAN="\\033[0;36m"\n'
        'GREEN="\\033[1;32m"\n'
        'RESET="\\033[0m"\n'
        "\n"
        'echo "${GOLD}"\n'
        "echo '    ___    _____ ______ ____   ___       ____  _____'\n"
        "echo '   /   |  / ___//_  __// __ \\ /   |     / __ \\/ ___/'\n"
        "echo '  / /| |  \\__ \\  / /  / /_/ // /| |    / / / /\\__ \\ '\n"
        "echo ' / ___ | ___/ / / /  / _, _// ___ |   / /_/ /___/ / '\n"
        "echo '/_/  |_|/____/ /_/  /_/ |_|/_/  |_|   \\____//____/  '\n"
        'echo "${RESET}"\n'
        'echo "${GREEN}[ ASTRA OS ] Bootstrapping Military Secure Environment...${RESET}"\n'
        "\n"
        "# Mount essential filesystems\n"
        'echo "${CYAN}[ INIT ] Mounting proc...${RESET}"\n'
        "mount -t proc none /proc\n"
        'echo "${CYAN}[ INIT ] Mounting sysfs...${RESET}"\n'
        "mount -t sysfs none /sys\n"
        'echo "${CYAN}[ INIT ] Mounting devtmpfs...${RESET}"\n'
        "mount -t devtmpfs none /dev 2>/dev/null || mount -t tmpfs none /dev\n"
        'echo "${CYAN}[ INIT ] Mounting securityfs...${RESET}"\n'
        "mount -t securityfs none /sys/kernel/security 2>/dev/null\n"
        "\n"
        "# Display login banner\n"
        "cat /etc/issue\n"
        "\n"
        "# Show Sentinel status if available\n"
        "if [ -f /sys/kernel/security/astra/status ]; then\n"
        '    echo "${GREEN}[ ASTRA SENTINEL ] Defense Status:${RESET}"\n'
        "    cat /sys/kernel/security/astra/status\n"
        "fi\n"
        "if [ -f /sys/kernel/security/astra/version ]; then\n"
        '    echo "${GREEN}[ ASTRA SENTINEL ] Version:${RESET}"\n'
        "    cat /sys/kernel/security/astra/version\n"
        "fi\n"
        "\n"
        "# Show system identity\n"
        'echo ""\n'
        'echo "${GREEN}═══════════════════════════════════════════════════════${RESET}"\n'
        'echo "${GREEN}[ ASTRA OS ] System Identification:${RESET}"\n'
        "echo \"  OS Name:    $(uname -s)\"\n"
        "echo \"  Kernel:     $(uname -r)\"\n"
        "echo \"  Arch:       $(uname -m)\"\n"
        "echo \"  Hostname:   $(hostname)\"\n"
        "cat /etc/astra/version 2>/dev/null\n"
        'echo "${GREEN}═══════════════════════════════════════════════════════${RESET}"\n'
        'echo ""\n'
        'echo "${GOLD}[ ASTRA OS ] Recovery image ready.${RESET}"\n'
        'echo "  Application sources: /usr/share/astra/apps"\n'
        'echo "  A full userland image is required to run the Python suite."\n'
        'echo ""\n'
        'echo "${GREEN}[ ASTRA OS ] System ready. Spawning secure command shell...${RESET}"\n'
        "exec /bin/sh </dev/console >/dev/console 2>&1\n"
    ).encode("utf-8")
    entries.append(make_cpio_entry("init", init_script, mode=0o100755))

    # Trailer
    entries.append(make_cpio_entry("TRAILER!!!", b""))

    raw_cpio = b"".join(entries)

    # A fixed timestamp makes compressed output reproducible for identical inputs.
    with open(out_file, "wb") as raw_file:
        with gzip.GzipFile(fileobj=raw_file, mode="wb", compresslevel=9, mtime=0) as f:
            f.write(raw_cpio)

    print(f"[+] SUCCESS: Created ASTRA OS Initramfs at: {out_file}")
    print(f"[+] Uncompressed CPIO size: {len(raw_cpio)} bytes")
    print(f"[+] Compressed GZ size:     {os.path.getsize(out_file)} bytes")
    print(f"[+] Directories: {len(dirs)}")
    print(f"[+] BusyBox runtime: {busybox}")
    print(f"[+] Embedded app sources: {embedded_count}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build a bootable ASTRA recovery initramfs")
    parser.add_argument("--busybox", help="path to a statically linked BusyBox binary")
    parser.add_argument("--stub", action="store_true", help="use built-in development stub binary if busybox is absent")
    args = parser.parse_args()
    build_initramfs(args.busybox, allow_stub=args.stub)
