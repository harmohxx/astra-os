#!/usr/bin/env bash
#
# ASTRA OS Kernel Build & Package Script
# Hardened Experimental Linux Platform
#

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KERNEL_SRC="${SCRIPT_DIR}/linux-master/linux-master"
OUTPUT_DIR="${SCRIPT_DIR}/build_out"

echo "=========================================================="
echo "          ASTRA OS - KERNEL BUILD PIPELINE                "
echo "       Hardened Experimental Linux Platform               "
echo "=========================================================="

if [ ! -d "${KERNEL_SRC}" ]; then
    echo "[-] Error: Kernel source directory not found at ${KERNEL_SRC}"
    exit 1
fi

mkdir -p "${OUTPUT_DIR}"
cd "${KERNEL_SRC}"

echo "[+] Step 1: Loading ASTRA OS Kernel Configuration (astra_defconfig)..."
make astra_defconfig

echo "[+] Step 2: Compiling ASTRA OS Kernel (bzImage)..."
make -j"$(nproc)" bzImage

echo "[+] Step 3: Exporting ASTRA OS Kernel Artifacts..."
cp arch/x86/boot/bzImage "${OUTPUT_DIR}/vmlinuz-astra"
cp .config "${OUTPUT_DIR}/astra-kernel.config"

echo "[+] Step 4: Building bootable ASTRA recovery initramfs..."
BUSYBOX_BIN="${ASTRA_BUSYBOX:-}"
if [ -z "${BUSYBOX_BIN}" ]; then
    BUSYBOX_BIN="$(command -v busybox || true)"
fi
if [ -z "${BUSYBOX_BIN}" ]; then
    echo "[-] BusyBox is required for the recovery initramfs. Install busybox-static or set ASTRA_BUSYBOX."
    exit 1
fi
python3 "${SCRIPT_DIR}/tools/astra_initramfs_builder.py" --busybox "${BUSYBOX_BIN}"

echo "[+] Step 5: Writing artifact checksums..."
(cd "${OUTPUT_DIR}" && sha256sum vmlinuz-astra astra_initramfs.cpio.gz astra-kernel.config > SHA256SUMS)

echo "=========================================================="
echo "[+] SUCCESS: ASTRA OS Kernel built successfully!"
echo "[+] Kernel Image: ${OUTPUT_DIR}/vmlinuz-astra"
echo "[+] Config File:  ${OUTPUT_DIR}/astra-kernel.config"
echo "=========================================================="
