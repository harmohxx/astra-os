#!/usr/bin/env bash
# Sign a completed build with an operator-managed OpenPGP key.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="${ROOT_DIR}/build_out"
KEY="${ASTRA_GPG_KEY:-}"

[[ -n "${KEY}" ]] || { echo "Set ASTRA_GPG_KEY to an existing signing key fingerprint." >&2; exit 2; }
[[ -f "${OUT_DIR}/SHA256SUMS" ]] || { echo "Build artifacts are missing; run build_astra.sh first." >&2; exit 2; }
command -v gpg >/dev/null || { echo "gpg is required." >&2; exit 2; }

python3 "${ROOT_DIR}/tools/generate_sbom.py"
(cd "${OUT_DIR}" && sha256sum astra-source.sbom.json >> SHA256SUMS)
gpg --batch --local-user "${KEY}" --armor --detach-sign --output "${OUT_DIR}/SHA256SUMS.asc" "${OUT_DIR}/SHA256SUMS"
echo "Signed ${OUT_DIR}/SHA256SUMS using ${KEY}."
