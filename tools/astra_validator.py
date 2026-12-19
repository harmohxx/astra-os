#!/usr/bin/env python3
"""
ASTRA OS source and artifact consistency checker.
It does not establish security certification or prove runtime enforcement.
"""

import os
import sys
import io
import gzip

# Force UTF-8 output on Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BASE_DIR, "linux-master", "linux-master")

CHECKS = [
    # ═══════════════════════ IDENTITY & BRANDING ═══════════════════════
    {
        "name": "UTS Sysname → ASTRA",
        "file": os.path.join(SRC_DIR, "include", "linux", "uts.h"),
        "pattern": '#define UTS_SYSNAME "ASTRA"',
        "desc": 'uname -s returns "ASTRA" instead of "Linux"'
    },
    {
        "name": "Kernel Boot Banner",
        "file": os.path.join(SRC_DIR, "init", "version-timestamp.c"),
        "pattern": '"ASTRA OS Kernel "',
        "desc": "Early boot message displays ASTRA OS Kernel"
    },
    {
        "name": "Makefile EXTRAVERSION",
        "file": os.path.join(SRC_DIR, "Makefile"),
        "pattern": "EXTRAVERSION = -astra-mil",
        "desc": "Kernel release tagged with -astra-mil suffix"
    },
    {
        "name": "Makefile Codename",
        "file": os.path.join(SRC_DIR, "Makefile"),
        "pattern": "NAME = Astra Primus",
        "desc": "Kernel codename set to Astra Primus"
    },
    {
        "name": "Default Hostname → astra",
        "file": os.path.join(SRC_DIR, "init", "Kconfig"),
        "pattern": 'default "astra"',
        "desc": "Default system hostname is astra (not (none))"
    },
    {
        "name": "TERM Environment → astra",
        "file": os.path.join(SRC_DIR, "init", "main.c"),
        "pattern": '"TERM=astra"',
        "desc": "Default TERM environment set to astra"
    },
    {
        "name": "Boot Logo Header",
        "file": os.path.join(SRC_DIR, "include", "linux", "astra_logo.h"),
        "pattern": "astra_print_boot_logo",
        "desc": "ASTRA ASCII art boot logo header exists"
    },
    {
        "name": "Boot Logo Integrated",
        "file": os.path.join(SRC_DIR, "init", "main.c"),
        "pattern": "astra_print_boot_logo()",
        "desc": "Boot logo called during start_kernel()"
    },
    {
        "name": "version.c Header Rebranded",
        "file": os.path.join(SRC_DIR, "init", "version.c"),
        "pattern": "ASTRA OS init/version.c",
        "desc": "version.c file header updated to ASTRA OS"
    },
    {
        "name": "Panic Message Rebranded",
        "file": os.path.join(SRC_DIR, "init", "main.c"),
        "pattern": "ASTRA OS Documentation",
        "desc": 'Panic message references "ASTRA OS Documentation"'
    },

    # ═══════════════════════ SECURITY MODULE (LSM) ═══════════════════════
    {
        "name": "LSM UAPI Token ID",
        "file": os.path.join(SRC_DIR, "include", "uapi", "linux", "lsm.h"),
        "pattern": "#define LSM_ID_ASTRA\t\t114",
        "desc": "LSM_ID_ASTRA registered in kernel UAPI"
    },
    {
        "name": "Sentinel LSM Source",
        "file": os.path.join(SRC_DIR, "security", "astra", "astra_lsm.c"),
        "pattern": "DEFINE_LSM(astra)",
        "desc": "ASTRA Sentinel LSM implemented and registered"
    },
    {
        "name": "Sentinel ptrace Hook",
        "file": os.path.join(SRC_DIR, "security", "astra", "astra_lsm.c"),
        "pattern": "astra_ptrace_access_check",
        "desc": "Zero-trust ptrace guard implemented"
    },
    {
        "name": "Sentinel exec Auditor",
        "file": os.path.join(SRC_DIR, "security", "astra", "astra_lsm.c"),
        "pattern": "astra_bprm_creds_for_exec",
        "desc": "Privileged execution boundary auditor active"
    },
    {
        "name": "Sentinel fork Monitor",
        "file": os.path.join(SRC_DIR, "security", "astra", "astra_lsm.c"),
        "pattern": "astra_task_alloc",
        "desc": "Process fork/clone security monitor active"
    },
    {
        "name": "Sentinel mount Guard",
        "file": os.path.join(SRC_DIR, "security", "astra", "astra_lsm.c"),
        "pattern": "astra_sb_mount",
        "desc": "Filesystem mount access control guard active"
    },
    {
        "name": "Sentinel securityfs /version",
        "file": os.path.join(SRC_DIR, "security", "astra", "astra_lsm.c"),
        "pattern": "astra_version_read",
        "desc": "/sys/kernel/security/astra/version exposed"
    },
    {
        "name": "Security Makefile Linkage",
        "file": os.path.join(SRC_DIR, "security", "Makefile"),
        "pattern": "obj-$(CONFIG_SECURITY_ASTRA)",
        "desc": "ASTRA LSM built into security subsystem"
    },
    {
        "name": "Security Kconfig Integration",
        "file": os.path.join(SRC_DIR, "security", "Kconfig"),
        "pattern": 'source "security/astra/Kconfig"',
        "desc": "ASTRA LSM available in kernel config menu"
    },
    {
        "name": "Astra Kconfig Definition",
        "file": os.path.join(SRC_DIR, "security", "astra", "Kconfig"),
        "pattern": "config SECURITY_ASTRA",
        "desc": "ASTRA Sentinel Kconfig option defined"
    },

    # ═══════════════════════ HARDENING PROFILE ═══════════════════════
    {
        "name": "astra_defconfig Exists",
        "file": os.path.join(SRC_DIR, "arch", "x86", "configs", "astra_defconfig"),
        "pattern": "CONFIG_SECURITY_ASTRA=y",
        "desc": "astra_defconfig enables ASTRA Sentinel LSM"
    },
    {
        "name": "Stack Zero Init",
        "file": os.path.join(SRC_DIR, "arch", "x86", "configs", "astra_defconfig"),
        "pattern": "CONFIG_INIT_STACK_ALL_ZERO=y",
        "desc": "All stack variables zero-initialized"
    },
    {
        "name": "Heap Zero on Alloc",
        "file": os.path.join(SRC_DIR, "arch", "x86", "configs", "astra_defconfig"),
        "pattern": "CONFIG_INIT_ON_ALLOC_DEFAULT_ON=y",
        "desc": "Heap allocations zeroed before use"
    },
    {
        "name": "Memory Scrub on Free",
        "file": os.path.join(SRC_DIR, "arch", "x86", "configs", "astra_defconfig"),
        "pattern": "CONFIG_INIT_ON_FREE_DEFAULT_ON=y",
        "desc": "Freed memory immediately scrubbed"
    },
    {
        "name": "Kernel Lockdown Enforced",
        "file": os.path.join(SRC_DIR, "arch", "x86", "configs", "astra_defconfig"),
        "pattern": "CONFIG_LOCK_DOWN_KERNEL_FORCE_INTEGRITY=y",
        "desc": "Kernel lockdown forced at boot (integrity)"
    },
    {
        "name": "Module Signatures Forced",
        "file": os.path.join(SRC_DIR, "arch", "x86", "configs", "astra_defconfig"),
        "pattern": "CONFIG_MODULE_SIG_FORCE=y",
        "desc": "Unsigned kernel modules rejected (SHA-512)"
    },
    {
        "name": "eBPF Restricted",
        "file": os.path.join(SRC_DIR, "arch", "x86", "configs", "astra_defconfig"),
        "pattern": "CONFIG_BPF_UNPRIV_DEFAULT_OFF=y",
        "desc": "Unprivileged eBPF disabled"
    },
    {
        "name": "SLAB Freelist Hardened",
        "file": os.path.join(SRC_DIR, "arch", "x86", "configs", "astra_defconfig"),
        "pattern": "CONFIG_SLAB_FREELIST_HARDENED=y",
        "desc": "Heap freelist pointers obfuscated"
    },

    # ═══════════════════════ BUILD INFRASTRUCTURE ═══════════════════════
    {
        "name": "Initramfs Archive",
        "file": os.path.join(BASE_DIR, "build_out", "astra_initramfs.cpio.gz"),
        "pattern": None,
        "desc": "ASTRA OS initramfs archive generated"
    },
    {
        "name": "Dockerfile Build Spec",
        "file": os.path.join(BASE_DIR, "Dockerfile.astra"),
        "pattern": "astra_defconfig",
        "desc": "Docker build uses astra_defconfig"
    },
    {
        "name": "Build Script",
        "file": os.path.join(BASE_DIR, "build_astra.sh"),
        "pattern": "astra_defconfig",
        "desc": "Shell build script uses astra_defconfig"
    },
]


def initramfs_entries(archive_path):
    """Return a name-to-mode map from a gzip-compressed newc archive."""
    payload = gzip.open(archive_path, "rb").read()
    position = 0
    entries = {}
    while position + 110 <= len(payload):
        header = payload[position:position + 110]
        position += 110
        if header[:6] not in (b"070701", b"070702"):
            raise ValueError("initramfs is not a newc archive")
        fields = [int(header[offset:offset + 8], 16) for offset in range(6, 110, 8)]
        mode, size, namesize = fields[1], fields[6], fields[11]
        name = payload[position:position + namesize - 1].decode("utf-8")
        position = (position + namesize + 3) & ~3
        position = (position + size + 3) & ~3
        entries[name] = mode
        if name == "TRAILER!!!":
            return entries
    raise ValueError("initramfs trailer is missing")


def validate_initramfs(archive_path):
    required = {
        "init": 0o100000,
        "bin/busybox": 0o100000,
        "bin/sh": 0o120000,
        "bin/mount": 0o120000,
        "dev/console": 0o020000,
        "dev/null": 0o020000,
    }
    entries = initramfs_entries(archive_path)
    missing = [name for name, kind in required.items()
               if name not in entries or entries[name] & 0o170000 != kind]
    if missing:
        raise ValueError("missing or invalid runtime entries: " + ", ".join(missing))


def run_checks():
    print("╔══════════════════════════════════════════════════════════════════╗")
    print("║        ASTRA OS SOURCE & ARTIFACT CONSISTENCY REPORT           ║")
    print("║        Static checks plus initramfs runtime inventory            ║")
    print("╚══════════════════════════════════════════════════════════════════╝")
    print()

    passed = 0
    failed = 0
    total = len(CHECKS)
    categories = {}

    for check in CHECKS:
        filepath = check["file"]
        name = check["name"]
        pattern = check["pattern"]
        rel_path = os.path.relpath(filepath, BASE_DIR)

        if not os.path.isfile(filepath):
            print(f"  ✗ FAIL │ {name}")
            print(f"         │ Missing file: {rel_path}")
            failed += 1
            continue

        # For binary/archive files, just check existence
        if pattern is None:
            print(f"  ✓ PASS │ {name}")
            print(f"         │ {check['desc']}")
            passed += 1
            continue

        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            if pattern in content:
                print(f"  ✓ PASS │ {name}")
                print(f"         │ {check['desc']}")
                passed += 1
            else:
                print(f"  ✗ FAIL │ {name}")
                print(f"         │ Pattern not matched in: {rel_path}")
                print(f"         │ Expected: {pattern}")
                failed += 1
        except Exception as e:
            print(f"  ✗ ERR  │ {name}: {e}")
            failed += 1

    archive = os.path.join(BASE_DIR, "build_out", "astra_initramfs.cpio.gz")
    total += 1
    try:
        validate_initramfs(archive)
        print("  ✓ PASS │ Bootable initramfs runtime")
        print("         │ BusyBox shell, mount applet, and console devices are present")
        passed += 1
    except Exception as e:
        print("  ✗ FAIL │ Bootable initramfs runtime")
        print(f"         │ {e}")
        failed += 1

    print()
    print("═" * 68)
    print(f"  Results: {passed}/{total} checks passed, {failed} failed.")
    print()
    if passed == total:
        print("  ┌──────────────────────────────────────────────────────────────┐")
        print("  │  ✓ STATUS: Selected source and artifact checks passed.      │")
        print("  │    Run the QEMU smoke test and independent security review.  │")
        print("  └──────────────────────────────────────────────────────────────┘")
        return 0
    else:
        print("  ┌──────────────────────────────────────────────────────────────┐")
        print("  │  ✗ STATUS: Some checks failed. Inspect the listed files.    │")
        print("  └──────────────────────────────────────────────────────────────┘")
        return 1


if __name__ == "__main__":
    sys.exit(run_checks())
