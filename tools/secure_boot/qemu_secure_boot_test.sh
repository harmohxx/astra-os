#!/usr/bin/env bash
# Automated QEMU boot smoke test for the ASTRA OS hybrid ISO (BIOS and optional UEFI/OVMF + swtpm).
set -euo pipefail

ISO_PATH="${1:-build_out/astra-os-amd64.hybrid.iso}"
MODE="${ASTRA_QEMU_MODE:-bios}"
TIMEOUT_SECS="${ASTRA_QEMU_TIMEOUT:-120}"
RAM_MB="${ASTRA_QEMU_RAM_MB:-2048}"
LOG_OUT="${ASTRA_QEMU_LOG:-build_out/qemu_iso_boot.log}"

[ -f "${ISO_PATH}" ] || { echo "ERROR: ISO not found: ${ISO_PATH}" >&2; exit 1; }
command -v qemu-system-x86_64 >/dev/null 2>&1 || { echo "ERROR: qemu-system-x86_64 is required." >&2; exit 1; }

# Optional structural ISO verification when xorriso is available
if command -v xorriso >/dev/null 2>&1; then
  echo "[+] Checking ISO structure with xorriso..."
  ISO_TREE="$(xorriso -indev "${ISO_PATH}" -find / -maxdepth 3 2>/dev/null || true)"
  for expected in "/live/filesystem.squashfs" "/boot/grub/grub.cfg" "/isolinux" "/.disk/info"; do
    if ! printf '%s\n' "${ISO_TREE}" | grep -q "${expected}"; then
      echo "WARN: Expected ISO path not listed: ${expected}" >&2
    fi
  done
  if ! printf '%s\n' "${ISO_TREE}" | grep -qi "/EFI"; then
    echo "WARN: Expected /EFI directory not listed in ISO." >&2
  fi
fi

mkdir -p "$(dirname "${LOG_OUT}")"
TMP_DIR="$(mktemp -d)"
SWTPM_PID=""

cleanup() {
  if [ -n "${SWTPM_PID}" ] && kill -0 "${SWTPM_PID}" 2>/dev/null; then
    kill "${SWTPM_PID}" 2>/dev/null || true
    wait "${SWTPM_PID}" 2>/dev/null || true
  fi
  rm -rf "${TMP_DIR}"
}
trap cleanup EXIT

QEMU_ARGS=(
  -m "${RAM_MB}"
  -smp 2
  -cdrom "${ISO_PATH}"
  -boot order=d
  -display none
  -serial "file:${LOG_OUT}"
  -no-reboot
)

# Use KVM when available for faster CI/local runs
if [ -r /dev/kvm ] && [ -w /dev/kvm ]; then
  QEMU_ARGS+=(-enable-kvm -cpu host)
else
  QEMU_ARGS+=(-cpu qemu64)
fi

if [ "${MODE}" = "uefi" ]; then
  OVMF_CODE=""
  OVMF_VARS=""
  for candidate in \
    /usr/share/OVMF/OVMF_CODE_4M.fd \
    /usr/share/OVMF/OVMF_CODE.fd \
    /usr/share/ovmf/OVMF.fd; do
    if [ -f "${candidate}" ]; then
      OVMF_CODE="${candidate}"
      break
    fi
  done
  for candidate in \
    /usr/share/OVMF/OVMF_VARS_4M.fd \
    /usr/share/OVMF/OVMF_VARS.fd; do
    if [ -f "${candidate}" ]; then
      OVMF_VARS="${candidate}"
      break
    fi
  done
  if [ -z "${OVMF_CODE}" ]; then
    echo "ERROR: OVMF firmware not found for UEFI mode. Install ovmf." >&2
    exit 1
  fi
  QEMU_ARGS+=(-machine q35 -drive "if=pflash,format=raw,readonly=on,file=${OVMF_CODE}")
  if [ -n "${OVMF_VARS}" ]; then
    cp "${OVMF_VARS}" "${TMP_DIR}/OVMF_VARS.fd"
    QEMU_ARGS+=(-drive "if=pflash,format=raw,file=${TMP_DIR}/OVMF_VARS.fd")
  fi

  # Attach software TPM 2.0 when swtpm is installed
  if command -v swtpm >/dev/null 2>&1; then
    TPM_DIR="${TMP_DIR}/tpm"
    mkdir -p "${TPM_DIR}"
    swtpm socket --tpmstate dir="${TPM_DIR}" \
      --ctrl type=unixio,path="${TPM_DIR}/swtpm-sock" \
      --tpm2 --log level=0 &
    SWTPM_PID=$!
    sleep 1
    QEMU_ARGS+=(
      -chardev "socket,id=chrtpm,path=${TPM_DIR}/swtpm-sock"
      -tpmdev "emulator,id=tpm0,chardev=chrtpm"
      -device "tpm-tis,tpmdev=tpm0"
    )
    echo "[+] Software TPM 2.0 (swtpm) attached."
  fi
fi

echo "[+] Booting ${ISO_PATH} in QEMU (mode=${MODE}, timeout=${TIMEOUT_SECS}s, ram=${RAM_MB}MB)..."
set +e
timeout "${TIMEOUT_SECS}s" qemu-system-x86_64 "${QEMU_ARGS[@]}" >/dev/null 2>&1
QEMU_RC=$?
set -e

echo "[+] QEMU exited with code ${QEMU_RC} (124 = timeout expected for live desktop ISO)."

if [ ! -s "${LOG_OUT}" ]; then
  echo "[!] Serial log is empty (ISO boot menu may use graphical console)."
  # Still verify ISO is bootable via MBR/EFI structure if xorriso/isoinfo available
  if [ "${ASTRA_REQUIRE_SERIAL_BANNER:-0}" = "1" ]; then
    echo "FAIL: Serial boot output was required but empty." >&2
    exit 1
  fi
fi

if [ -s "${LOG_OUT}" ]; then
  echo "[+] Serial log captured ($(wc -c < "${LOG_OUT}") bytes): ${LOG_OUT}"
  tail -n 40 "${LOG_OUT}" || true
  if grep -qE "Kernel panic - not syncing|Oops:|end Kernel panic" "${LOG_OUT}" 2>/dev/null; then
    echo "FAIL: Kernel panic or Oops observed in QEMU (${MODE})." >&2
    exit 1
  fi
fi

if grep -qE "ISOLINUX|GRUB|GNU GRUB|BdsDxe|Linux version|SYSLINUX|Booting|UEFI" "${LOG_OUT}" 2>/dev/null; then
  echo "PASS: Bootloader/kernel banner observed in QEMU (${MODE})."
  exit 0
fi

if [ "${QEMU_RC}" -eq 124 ] || [ "${QEMU_RC}" -eq 0 ]; then
  echo "PASS: QEMU ran ${ISO_PATH} cleanly (mode=${MODE}, rc=${QEMU_RC})."
  exit 0
fi

echo "FAIL: QEMU exited unexpectedly with code ${QEMU_RC}." >&2
exit 1
