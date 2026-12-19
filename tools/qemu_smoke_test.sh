#!/usr/bin/env bash
# Boot the built recovery image and assert that PID 1 reached its ready banner.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="${ROOT_DIR}/build_out"
KERNEL="${OUT_DIR}/vmlinuz-astra"
INITRAMFS="${OUT_DIR}/astra_initramfs.cpio.gz"

for file in "${KERNEL}" "${INITRAMFS}"; do
    [[ -f "${file}" ]] || { echo "Missing artifact: ${file}" >&2; exit 1; }
done
command -v qemu-system-x86_64 >/dev/null || {
    echo "qemu-system-x86_64 is required" >&2; exit 1;
}

LOG_FILE="$(mktemp)"
trap 'rm -f "${LOG_FILE}"' EXIT
set +e
timeout 30s qemu-system-x86_64 \
    -kernel "${KERNEL}" \
    -initrd "${INITRAMFS}" \
    -append "console=ttyS0" \
    -nographic -no-reboot -m 512 >"${LOG_FILE}" 2>&1
QEMU_STATUS=$?
set -e

if grep -Fq "[ ASTRA OS ] Recovery image ready." "${LOG_FILE}"; then
    echo "ASTRA QEMU smoke test: PASS"
    exit 0
fi

cat "${LOG_FILE}" >&2
echo "ASTRA QEMU smoke test: FAIL (QEMU exit ${QEMU_STATUS})" >&2
exit 1
