#!/usr/bin/env bash
# Verify a Linux/WSL2 host before any ASTRA build. Read-only by design.
set -euo pipefail

required=(git docker qemu-system-x86_64 lb debootstrap xorriso mksquashfs python3 make gcc busybox)
missing=()
for tool in "${required[@]}"; do
    command -v "${tool}" >/dev/null 2>&1 || missing+=("${tool}")
done

echo "ASTRA development preflight"
echo "Kernel: $(uname -srmo)"
echo "Memory: $(awk '/MemTotal/ {printf "%.1f GiB", $2/1024/1024}' /proc/meminfo)"
echo "Workspace free space: $(df -h . | awk 'NR == 2 {print $4}')"

if ((${#missing[@]})); then
    printf 'Missing required tools: %s\n' "${missing[*]}" >&2
    exit 1
fi

docker version --format '{{.Server.Version}}' >/dev/null 2>&1 || {
    echo "Docker daemon is not available to this user." >&2
    exit 1
}

echo "PASS: build host prerequisites are available."
