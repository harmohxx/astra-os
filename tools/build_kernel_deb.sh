#!/usr/bin/env bash
# Package the ASTRA OS Linux 7.0.13 kernel fork (with Sentinel LSM) as real
# Debian .deb packages (linux-image + linux-headers) via upstream bindeb-pkg.
#
# Usage:
#   bash tools/build_kernel_deb.sh
#
# Optional environment variables:
#   ASTRA_KERNEL_LOCALVERSION  Local version suffix (default: -astra)
#   ASTRA_SB_KEY / ASTRA_SB_CERT  If both are set, sign the exported vmlinuz copy
#                                 with sbsign for UEFI Secure Boot enrollment.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
KERNEL_SRC="${PROJECT_ROOT}/linux-master/linux-master"
OUT_DIR="${PROJECT_ROOT}/build_out/kernel"
LOCALVERSION="${ASTRA_KERNEL_LOCALVERSION:--astra}"

if [ "$(uname -s)" != "Linux" ]; then
  echo "ERROR: Kernel .deb packaging requires Linux (or Debian Docker container)." >&2
  exit 1
fi

if [ ! -d "${KERNEL_SRC}" ] || [ ! -f "${KERNEL_SRC}/arch/x86/configs/astra_defconfig" ]; then
  echo "ERROR: ASTRA kernel source or astra_defconfig missing under ${KERNEL_SRC}" >&2
  exit 1
fi

mkdir -p "${OUT_DIR}"
cd "${KERNEL_SRC}"

echo "[1/4] Loading astra_defconfig..."
make astra_defconfig

echo "[2/4] Building Debian kernel packages (bindeb-pkg, LOCALVERSION=${LOCALVERSION})..."
make -j"$(nproc)" bindeb-pkg LOCALVERSION="${LOCALVERSION}" KDEB_PKGVERSION="7.0.13-astra1"

echo "[3/4] Collecting .deb artifacts..."
PARENT_DIR="$(dirname "${KERNEL_SRC}")"
mv -f "${PARENT_DIR}"/linux-image-*_amd64.deb "${OUT_DIR}/"
mv -f "${PARENT_DIR}"/linux-headers-*_amd64.deb "${OUT_DIR}/" 2>/dev/null || true
if [ -f arch/x86/boot/bzImage ]; then
  cp -f arch/x86/boot/bzImage "${OUT_DIR}/vmlinuz-astra"
fi

if [ -n "${ASTRA_SB_KEY:-}" ] && [ -n "${ASTRA_SB_CERT:-}" ] && command -v sbsign >/dev/null 2>&1; then
  echo "[3b] Signing vmlinuz-astra with provided Secure Boot key..."
  sbsign --key "${ASTRA_SB_KEY}" --cert "${ASTRA_SB_CERT}" \
    --output "${OUT_DIR}/vmlinuz-astra.signed" "${OUT_DIR}/vmlinuz-astra"
fi

echo "[4/4] Writing SHA256SUMS..."
(cd "${OUT_DIR}" && sha256sum ./*.deb ./vmlinuz-astra* > SHA256SUMS)
ls -lh "${OUT_DIR}"
