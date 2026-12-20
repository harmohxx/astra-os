#!/usr/bin/env bash
# Preflight and launch helper for ASTRA OS's government monitoring Compose stack.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
COMPOSE_FILE="${PROJECT_ROOT}/runtime/docker-compose.gov-monitoring.yml"
ENV_FILE=""
PROFILES=()
DRY_RUN=0

usage() {
  cat <<EOF
Usage: $0 --env /path/to/astra.env --profile <name> [--profile <name>...] [--dry-run]

Profiles: observability | siem | edr | threat-intel | ir | tactical
EOF
  exit 2
}

while [ $# -gt 0 ]; do
  case "$1" in
    --env) ENV_FILE="$2"; shift 2 ;;
    --profile) PROFILES+=("$2"); shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) usage ;;
    *) echo "Unknown argument: $1" >&2; usage ;;
  esac
done

[ -n "${ENV_FILE}" ] && [ "${#PROFILES[@]}" -gt 0 ] || usage
[ -f "${ENV_FILE}" ] || { echo "ERROR: env file not found: ${ENV_FILE}" >&2; exit 1; }
[ -f "${COMPOSE_FILE}" ] || { echo "ERROR: compose file not found: ${COMPOSE_FILE}" >&2; exit 1; }
command -v docker >/dev/null 2>&1 || { echo "ERROR: docker is required." >&2; exit 1; }

# Warn if env file is group/world readable
if command -v stat >/dev/null 2>&1; then
  PERMS="$(stat -c '%a' "${ENV_FILE}" 2>/dev/null || echo "")"
  if [ -n "${PERMS}" ] && [ "${PERMS}" != "600" ] && [ "${PERMS}" != "400" ]; then
    echo "WARNING: ${ENV_FILE} has permissions ${PERMS}; recommend chmod 600." >&2
  fi
fi

# Check available host RAM (informative warning only)
if [ -r /proc/meminfo ]; then
  MEM_KB="$(awk '/MemTotal:/ {print $2}' /proc/meminfo)"
  MEM_GB="$((MEM_KB / 1024 / 1024))"
  echo "[+] Host RAM detected: ~${MEM_GB} GB"
  if [ "${MEM_GB}" -lt 8 ]; then
    echo "WARNING: Heavy stacks (Wazuh, OpenCTI, MISP) typically require >= 8-16 GB RAM." >&2
  fi
fi

CMD=(docker compose -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}")
for prof in "${PROFILES[@]}"; do
  CMD+=(--profile "${prof}")
done

if [ "${DRY_RUN}" -eq 1 ]; then
  echo "[+] Dry run: validating Compose configuration..."
  "${CMD[@]}" config >/dev/null
  echo "PASS: Compose configuration valid for profiles: ${PROFILES[*]}"
  exit 0
fi

echo "[+] Starting profiles: ${PROFILES[*]} (loopback 127.0.0.1 only)..."
"${CMD[@]}" up -d
echo "[+] Stack started. Verify readiness with: python3 astra_ctl.py monitor doctor"
