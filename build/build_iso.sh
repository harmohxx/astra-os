#!/usr/bin/env bash
# Build a real bootable ASTRA OS Debian Bookworm live ISO (amd64).
# Must be run on Debian/Ubuntu (or in a privileged debian:bookworm container)
# with live-build installed.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
LIVE_BUILD_DIR="${SCRIPT_DIR}/live-build"
OUT_DIR="${PROJECT_ROOT}/build_out"

if [ "$(uname -s)" != "Linux" ]; then
  echo "ERROR: Debian live-build requires a Linux host (Debian/Ubuntu, WSL2, or Docker debian:bookworm)." >&2
  exit 1
fi

if ! command -v lb >/dev/null 2>&1; then
  echo "ERROR: 'live-build' (lb) is not installed. Run: sudo apt-get update && sudo apt-get install -y live-build debootstrap xorriso squashfs-tools" >&2
  exit 1
fi

if [ "$(id -u)" -ne 0 ]; then
  echo "ERROR: live-build must run as root (use sudo)." >&2
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive
mkdir -p "${OUT_DIR}"
cd "${LIVE_BUILD_DIR}"

echo "[0/3] Environment diagnostics:"
lb --version || true
grep -E '^(PRETTY_NAME|VERSION_ID)=' /etc/os-release || true
df -h "${LIVE_BUILD_DIR}" || true

echo "[1/3] Configuring Debian Bookworm live-build profile..."
rm -rf .build chroot binary live-image-*.iso *.iso config/packages.chroot/linux-image-*-astra*.deb
if [ "${ASTRA_INCLUDE_CUSTOM_KERNEL:-0}" = "1" ]; then
  KERNEL_DEB="$(find "${OUT_DIR}/kernel" -maxdepth 1 -type f -name 'linux-image-*_amd64.deb' | head -n 1 || true)"
  if [ -z "${KERNEL_DEB}" ]; then
    echo "ERROR: ASTRA_INCLUDE_CUSTOM_KERNEL=1 set, but no linux-image-*_amd64.deb found in ${OUT_DIR}/kernel." >&2
    exit 1
  fi
  mkdir -p config/packages.chroot
  cp -f "${KERNEL_DEB}" config/packages.chroot/
  echo "[+] Staged custom ASTRA kernel package: $(basename "${KERNEL_DEB}")"
fi
./auto/config

echo "[2/3] Building ASTRA OS hybrid ISO (this takes several minutes and needs internet)..."
lb build

ISO_FILE="$(find . -maxdepth 1 -type f -name '*.iso' | head -n 1 || true)"
if [ -z "${ISO_FILE}" ]; then
  echo "ERROR: lb build finished but no .iso file was found." >&2
  exit 1
fi

TARGET="${OUT_DIR}/astra-os-amd64.hybrid.iso"
mv -f "${ISO_FILE}" "${TARGET}"
(cd "${OUT_DIR}" && sha256sum "$(basename "${TARGET}")" > astra-os-amd64.hybrid.iso.sha256)

echo "[3/3] DONE: ${TARGET}"
ls -lh "${TARGET}"
echo "Checksum: ${OUT_DIR}/astra-os-amd64.hybrid.iso.sha256"
