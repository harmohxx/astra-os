#!/usr/bin/env bash
# Generate an operator-managed UEFI Secure Boot key hierarchy (PK, KEK, db)
# plus an artifact release signing key. NEVER commit generated private keys.
set -euo pipefail

OUT_DIR="${1:-}"
CN_PREFIX="${ASTRA_SB_CN_PREFIX:-ASTRA OS Operator}"
VALID_DAYS="${ASTRA_SB_DAYS:-3650}"

if [ -z "${OUT_DIR}" ]; then
  echo "Usage: $0 <output-directory-outside-git>" >&2
  exit 2
fi

command -v openssl >/dev/null 2>&1 || { echo "ERROR: openssl is required." >&2; exit 1; }

# Refuse to write keys directly into the repository tree unless explicitly overridden.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
mkdir -p "${OUT_DIR}"
REAL_OUT="$(cd "${OUT_DIR}" && pwd)"
if [[ "${REAL_OUT}" == "${REPO_ROOT}"* ]] && [ "${ASTRA_ALLOW_KEYS_IN_REPO:-0}" != "1" ]; then
  echo "ERROR: Refusing to generate private keys inside repository (${REPO_ROOT})." >&2
  echo "Choose an external secure path (e.g. /root/astra-sb-keys or /tmp/astra-sb-keys)." >&2
  exit 2
fi

chmod 700 "${REAL_OUT}"
GUID_FILE="${REAL_OUT}/GUID.txt"
if [ ! -f "${GUID_FILE}" ]; then
  if command -v uuidgen >/dev/null 2>&1; then
    uuidgen --random > "${GUID_FILE}"
  else
    python3 -c 'import uuid; print(uuid.uuid4())' > "${GUID_FILE}"
  fi
fi
OWNER_GUID="$(tr -d '\r\n' < "${GUID_FILE}")"

gen_key() {
  local name="$1"
  local cn="$2"
  echo "[+] Generating ${name} RSA-4096 keypair (${cn})..."
  openssl req -newkey rsa:4096 -nodes \
    -keyout "${REAL_OUT}/${name}.key" \
    -new -x509 -sha256 -days "${VALID_DAYS}" \
    -subj "/CN=${cn}/" \
    -out "${REAL_OUT}/${name}.crt"
  openssl x509 -outform DER -in "${REAL_OUT}/${name}.crt" -out "${REAL_OUT}/${name}.cer"
  chmod 600 "${REAL_OUT}/${name}.key"
  chmod 644 "${REAL_OUT}/${name}.crt" "${REAL_OUT}/${name}.cer"
}

gen_key "PK" "${CN_PREFIX} Platform Key"
gen_key "KEK" "${CN_PREFIX} Key Exchange Key"
gen_key "db" "${CN_PREFIX} Signature Database Key"
gen_key "release" "${CN_PREFIX} Release Signing Key"

if command -v cert-to-efi-sig-list >/dev/null 2>&1 && command -v sign-efi-sig-list >/dev/null 2>&1; then
  echo "[+] Building UEFI ESL and signed AUTH payloads..."
  for name in PK KEK db; do
    cert-to-efi-sig-list -g "${OWNER_GUID}" "${REAL_OUT}/${name}.crt" "${REAL_OUT}/${name}.esl"
  done
  sign-efi-sig-list -g "${OWNER_GUID}" -k "${REAL_OUT}/PK.key" -c "${REAL_OUT}/PK.crt" PK "${REAL_OUT}/PK.esl" "${REAL_OUT}/PK.auth"
  sign-efi-sig-list -g "${OWNER_GUID}" -k "${REAL_OUT}/PK.key" -c "${REAL_OUT}/PK.crt" KEK "${REAL_OUT}/KEK.esl" "${REAL_OUT}/KEK.auth"
  sign-efi-sig-list -g "${OWNER_GUID}" -k "${REAL_OUT}/KEK.key" -c "${REAL_OUT}/KEK.crt" db "${REAL_OUT}/db.esl" "${REAL_OUT}/db.auth"
  echo "[+] Signed UEFI payloads created: PK.auth, KEK.auth, db.auth"
else
  echo "[!] efitools not installed; generated X.509 .crt/.cer/.key files only."
  echo "    Install efitools to produce PK.auth, KEK.auth, and db.auth payloads."
fi

# Export SHA-256 fingerprints of public certificates only
(
  cd "${REAL_OUT}"
  sha256sum PK.crt KEK.crt db.crt release.crt > PUBLIC_CERTS.sha256
)

echo "[+] Secure Boot key hierarchy generated in: ${REAL_OUT}"
echo "[+] Owner GUID: ${OWNER_GUID}"
echo "[!] Store private keys (.key) offline and never commit them to Git."
