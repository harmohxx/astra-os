#!/usr/bin/env bash
# Package the ASTRA OS Linux kernel (with Sentinel LSM) as real Debian .deb
# packages (linux-image + linux-headers) via upstream bindeb-pkg.
#
# Uses local linux-master/linux-master when present; otherwise downloads
# upstream Linux source from kernel.org (default 7.0.13) and applies the
# tracked kernel/overlay/ + kernel/apply_astra_overlay.py cleanly.
#
# Optional environment variables:
#   ASTRA_KERNEL_VERSION       Upstream Linux version to fetch (default: 7.0.13)
#   ASTRA_KERNEL_LOCALVERSION  Local version suffix (default: -astra)
#   ASTRA_SB_KEY / ASTRA_SB_CERT  If both are set, sign the exported vmlinuz copy
#                                 with sbsign for UEFI Secure Boot enrollment.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
KERNEL_VER="${ASTRA_KERNEL_VERSION:-7.0.13}"
KERNEL_MAJOR="${KERNEL_VER%%.*}"
KERNEL_SRC="${PROJECT_ROOT}/linux-master/linux-master"
OUT_DIR="${PROJECT_ROOT}/build_out/kernel"
LOCALVERSION="${ASTRA_KERNEL_LOCALVERSION:--astra}"
WORK_TMP=""

cleanup() {
  if [ -n "${WORK_TMP}" ] && [ -d "${WORK_TMP}" ]; then
    rm -rf "${WORK_TMP}"
  fi
}
trap cleanup EXIT

if [ "$(uname -s)" != "Linux" ]; then
  echo "ERROR: Kernel .deb packaging requires Linux (or Debian Docker container)." >&2
  exit 1
fi

if [ ! -d "${KERNEL_SRC}" ] || [ ! -f "${KERNEL_SRC}/Makefile" ]; then
  echo "[0/4] Local linux-master/linux-master not found; fetching upstream Linux ${KERNEL_VER}..."
  for req in curl tar xz python3; do
    command -v "${req}" >/dev/null 2>&1 || { echo "ERROR: Missing required tool: ${req}" >&2; exit 1; }
  done
  WORK_TMP="$(mktemp -d)"
  TARBALL="${WORK_TMP}/linux-${KERNEL_VER}.tar.xz"
  BASE_URL="https://cdn.kernel.org/pub/linux/kernel/v${KERNEL_MAJOR}.x"
  URL="${BASE_URL}/linux-${KERNEL_VER}.tar.xz"
  curl -fSL "${URL}" -o "${TARBALL}"
  echo "[0a/4] Verifying SHA-256 against official kernel.org sha256sums.asc..."
  SUMS_FILE="${WORK_TMP}/sha256sums.asc"
  curl -fSL "${BASE_URL}/sha256sums.asc" -o "${SUMS_FILE}"
  EXPECTED_HASH="$(awk -v f="linux-${KERNEL_VER}.tar.xz" '{name=$2; sub(/^\*/, "", name); if (name == f) { print $1; exit }}' "${SUMS_FILE}")"
  if [ -z "${EXPECTED_HASH}" ]; then
    echo "ERROR: Could not find checksum entry for linux-${KERNEL_VER}.tar.xz in ${BASE_URL}/sha256sums.asc" >&2
    exit 1
  fi
  echo "${EXPECTED_HASH}  ${TARBALL}" | sha256sum -c -
  tar -xf "${TARBALL}" -C "${WORK_TMP}"
  KERNEL_SRC="${WORK_TMP}/linux-${KERNEL_VER}"
  echo "[0b/4] Applying tracked ASTRA kernel overlay..."
  python3 "${PROJECT_ROOT}/kernel/apply_astra_overlay.py" "${KERNEL_SRC}"
fi

if [ ! -f "${KERNEL_SRC}/arch/x86/configs/astra_defconfig" ]; then
  echo "ERROR: astra_defconfig missing under ${KERNEL_SRC}/arch/x86/configs/" >&2
  exit 1
fi

mkdir -p "${OUT_DIR}"
cd "${KERNEL_SRC}"

echo "[1/4] Loading astra_defconfig and resolving defaults non-interactively..."
make astra_defconfig
make olddefconfig

echo "[2/4] Building Debian kernel packages (bindeb-pkg, LOCALVERSION=${LOCALVERSION})..."
make -j"$(nproc)" bindeb-pkg LOCALVERSION="${LOCALVERSION}" KDEB_PKGVERSION="${KERNEL_VER}-astra1" KDEB_CHANGELOG_DIST="bookworm"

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
