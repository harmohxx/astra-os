#!/usr/bin/env python3
"""Apply the tracked ASTRA OS Sentinel LSM + defconfig overlay to a Linux source tree.

Idempotent: safe to run repeatedly on an unpacked upstream Linux 7.0.x tree.
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "kernel" / "overlay"


def _patch_lsm_header(kernel_dir: Path):
    lsm_h = kernel_dir / "include" / "uapi" / "linux" / "lsm.h"
    text = lsm_h.read_text(encoding="utf-8")
    if "LSM_ID_ASTRA" in text:
        return
    ids = [int(m.group(1)) for m in re.finditer(r"^#define\s+LSM_ID_\w+\s+(\d+)", text, re.M)]
    next_id = max(ids) + 1 if ids else 114
    matches = list(re.finditer(r"^#define\s+LSM_ID_\w+\s+\d+\s*$", text, re.M))
    if not matches:
        raise RuntimeError(f"Could not find LSM_ID_* defines in {lsm_h}")
    last = matches[-1]
    updated = text[: last.end()] + f"\n#define LSM_ID_ASTRA\t\t{next_id}" + text[last.end() :]
    lsm_h.write_text(updated, encoding="utf-8")
    print(f"[+] Added LSM_ID_ASTRA={next_id} to {lsm_h}")


def _patch_security_makefile(kernel_dir: Path):
    mk = kernel_dir / "security" / "Makefile"
    text = mk.read_text(encoding="utf-8")
    if "CONFIG_SECURITY_ASTRA" in text:
        return
    line = "obj-$(CONFIG_SECURITY_ASTRA)\t\t+= astra/\n"
    if "obj-$(CONFIG_INTEGRITY)" in text:
        text = text.replace("obj-$(CONFIG_INTEGRITY)", line + "\nobj-$(CONFIG_INTEGRITY)", 1)
    else:
        text = text.rstrip() + "\n" + line
    mk.write_text(text, encoding="utf-8")
    print(f"[+] Registered security/astra/ in {mk}")


def _patch_security_kconfig(kernel_dir: Path):
    kc = kernel_dir / "security" / "Kconfig"
    text = kc.read_text(encoding="utf-8")
    if 'security/astra/Kconfig' in text:
        return
    line = 'source "security/astra/Kconfig"\n'
    if 'source "security/integrity/Kconfig"' in text:
        text = text.replace('source "security/integrity/Kconfig"', line + '\nsource "security/integrity/Kconfig"', 1)
    else:
        text = text.replace("\nendmenu", "\n" + line + "\nendmenu", 1)
    kc.write_text(text, encoding="utf-8")
    print(f"[+] Added security/astra/Kconfig to {kc}")


def apply_overlay(kernel_dir: Path):
    if not (kernel_dir / "Makefile").is_file() or not (kernel_dir / "security" / "Kconfig").is_file():
        raise FileNotFoundError(f"Not a valid Linux kernel source tree: {kernel_dir}")
    for src in OVERLAY.rglob("*"):
        if src.is_file():
            rel = src.relative_to(OVERLAY)
            dst = kernel_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            print(f"[+] Copied {rel}")
    _patch_lsm_header(kernel_dir)
    _patch_security_makefile(kernel_dir)
    _patch_security_kconfig(kernel_dir)


def main():
    parser = argparse.ArgumentParser(description="Apply ASTRA kernel overlay to a Linux source tree")
    parser.add_argument("kernel_dir", help="Path to unpacked Linux source directory")
    args = parser.parse_args()
    apply_overlay(Path(args.kernel_dir).resolve())
    print("PASS: ASTRA kernel overlay applied.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
