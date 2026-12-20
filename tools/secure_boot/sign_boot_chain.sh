#!/usr/bin/env bash
# Sign an EFI binary (bootloader, kernel, or UKI) for UEFI Secure Boot
# and verify the resulting signature.
set -euo pipefail

KEY=""
CERT=""
INPUT=""
OUTPUT=""
UKI_INITRD=""
UKI_CMDLINE=""
UKI_OSREL=""
UKI_STUB=""

usage() {
  cat <<EOF
Usage:
  Sign an existing EFI binary / kernel:
    $0 --key db.key --cert db.crt --in vmlinuz-astra --out vmlinuz-astra.efi

  Optionally bundle a Unified Kernel Image (UKI) before signing:
    $0 --key db.key --cert db.crt --in vmlinuz-astra --out astra.uki.efi \\
       --initrd astra_initramfs.cpio.gz --cmdline "console=ttyS0" \\
       [--osrel /etc/os-release] [--stub /usr/lib/systemd/boot/efi/linuxx64.efi.stub]
EOF
  exit 2
}

while [ $# -gt 0 ]; do
  case "$1" in
    --key) KEY="$2"; shift 2 ;;
    --cert) CERT="$2"; shift 2 ;;
    --in) INPUT="$2"; shift 2 ;;
    --out) OUTPUT="$2"; shift 2 ;;
    --initrd) UKI_INITRD="$2"; shift 2 ;;
    --cmdline) UKI_CMDLINE="$2"; shift 2 ;;
    --osrel) UKI_OSREL="$2"; shift 2 ;;
    --stub) UKI_STUB="$2"; shift 2 ;;
    -h|--help) usage ;;
    *) echo "Unknown option: $1" >&2; usage ;;
  esac
done

[ -n "${KEY}" ] && [ -n "${CERT}" ] && [ -n "${INPUT}" ] && [ -n "${OUTPUT}" ] || usage
for f in "${KEY}" "${CERT}" "${INPUT}"; do
  [ -f "${f}" ] || { echo "ERROR: Missing file: ${f}" >&2; exit 1; }
done

command -v sbsign >/dev/null 2>&1 || { echo "ERROR: sbsign (sbsigntool) is required." >&2; exit 1; }
command -v sbverify >/dev/null 2>&1 || { echo "ERROR: sbverify (sbsigntool) is required." >&2; exit 1; }

TARGET_IN="${INPUT}"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT

if [ -n "${UKI_INITRD}" ]; then
  [ -f "${UKI_INITRD}" ] || { echo "ERROR: Missing initrd: ${UKI_INITRD}" >&2; exit 1; }
  command -v objcopy >/dev/null 2>&1 || { echo "ERROR: objcopy (binutils) is required for UKI bundling." >&2; exit 1; }
  STUB="${UKI_STUB:-/usr/lib/systemd/boot/efi/linuxx64.efi.stub}"
  [ -f "${STUB}" ] || { echo "ERROR: systemd-boot EFI stub not found: ${STUB}" >&2; exit 1; }
  CMDLINE_FILE="${TMP_DIR}/cmdline.txt"
  printf '%s' "${UKI_CMDLINE:-boot=live components quiet}" > "${CMDLINE_FILE}"
  OSREL_ARGS=()
  if [ -n "${UKI_OSREL}" ] && [ -f "${UKI_OSREL}" ]; then
    OSREL_ARGS=(--add-section ".osrel=${UKI_OSREL}" --change-section-vma ".osrel=0x20000")
  fi
  UNSIGNED_UKI="${TMP_DIR}/unsigned.uki.efi"
  echo "[+] Bundling Unified Kernel Image (UKI)..."
  objcopy \
    "${OSREL_ARGS[@]}" \
    --add-section ".cmdline=${CMDLINE_FILE}" --change-section-vma ".cmdline=0x30000" \
    --add-section ".linux=${INPUT}" --change-section-vma ".linux=0x2000000" \
    --add-section ".initrd=${UKI_INITRD}" --change-section-vma ".initrd=0x3000000" \
    "${STUB}" "${UNSIGNED_UKI}"
  TARGET_IN="${UNSIGNED_UKI}"
fi

mkdir -p "$(dirname "${OUTPUT}")"
echo "[+] Signing ${TARGET_IN} -> ${OUTPUT}..."
sbsign --key "${KEY}" --cert "${CERT}" --output "${OUTPUT}" "${TARGET_IN}"

echo "[+] Verifying signature with sbverify..."
sbverify --cert "${CERT}" "${OUTPUT}"

DIGEST="$(sha256sum "${OUTPUT}" | awk '{print $1}')"
printf '%s  %s\n' "${DIGEST}" "$(basename "${OUTPUT}")" > "${OUTPUT}.sha256"
echo "[+] Signed and verified: ${OUTPUT} (sha256: ${DIGEST})"
