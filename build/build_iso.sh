#!/usr/bin/env bash
# Build a real bootable ASTRA OS Debian Bookworm live ISO (amd64).
# Must be run on Debian/Ubuntu (or WSL2/Linux container) with live-build installed.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
LIVE_BUILD_DIR="${SCRIPT_DIR}/live-build"
OUT_DIR="${PROJECT_ROOT}/build_out"

if [ "$(uname -s)" != "Linux" ]; then
  echo "ERROR: Debian live-build requires a Linux host (WSL2 Ubuntu/Debian or Linux VM)." >&2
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

mkdir -p "${OUT_DIR}"
cd "${LIVE_BUILD_DIR}"

echo "[1/3] Configuring Debian Bookworm live-build profile..."
./auto/config

echo "[2/3] Building ASTRA OS hybrid ISO (this takes several minutes and needs internet)..."
lb build

ISO_FILE="$(ls -1 live-image-amd64.hybrid.iso *.iso 2>/dev/null | head -n 1 || true)"
if [ -z "${ISO_FILE}" ]; then
  echo "ERROR: lb build finished but no .iso file was found." >&2
  exit 1
fi

TARGET="${OUT_DIR}/astra-os-amd64.hybrid.iso"
mv -f "${ISO_FILE}" "${TARGET}"
(cd "${OUT_DIR}" && sha256sum "$(basename "${TARGET}")" > astra-os-amd64.hybrid.iso.sha256)

echo "[3/3] DONE: ${TARGET}"
echo "Checksum: ${OUT_DIR}/astra-os-amd64.hybrid.iso.sha256"
