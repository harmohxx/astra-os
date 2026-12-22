#!/usr/bin/env bash
# Generate an ASTRA OS Debian APT repository index from built .deb packages.
# Optionally signs Release -> InRelease / Release.gpg when ASTRA_GPG_KEY is set.
#
# Usage:
#   bash tools/build_apt_repo.sh [deb_dir] [repo_out_dir]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
DEB_DIR="${1:-${PROJECT_ROOT}/build_out/kernel}"
REPO_DIR="${2:-${PROJECT_ROOT}/build_out/apt-repo}"
DIST="${ASTRA_APT_DIST:-bookworm}"
COMP="${ASTRA_APT_COMP:-main}"
ARCH="${ASTRA_APT_ARCH:-amd64}"

if ! command -v dpkg-scanpackages >/dev/null 2>&1; then
  echo "ERROR: dpkg-scanpackages is required (install dpkg-dev)." >&2
  exit 1
fi
if ! command -v apt-ftparchive >/dev/null 2>&1; then
  echo "ERROR: apt-ftparchive is required (install apt-utils)." >&2
  exit 1
fi

mkdir -p "${REPO_DIR}/pool/${COMP}" "${REPO_DIR}/dists/${DIST}/${COMP}/binary-${ARCH}"
find "${DEB_DIR}" -maxdepth 2 -type f -name '*.deb' -exec cp -f {} "${REPO_DIR}/pool/${COMP}/" \;

(
  cd "${REPO_DIR}"
  dpkg-scanpackages --multiversion "pool/${COMP}" /dev/null > "dists/${DIST}/${COMP}/binary-${ARCH}/Packages"
  gzip -9c "dists/${DIST}/${COMP}/binary-${ARCH}/Packages" > "dists/${DIST}/${COMP}/binary-${ARCH}/Packages.gz"
  apt-ftparchive \
    -o "APT::FTPArchive::Release::Origin=ASTRA OS" \
    -o "APT::FTPArchive::Release::Label=ASTRA OS" \
    -o "APT::FTPArchive::Release::Suite=${DIST}" \
    -o "APT::FTPArchive::Release::Codename=${DIST}" \
    -o "APT::FTPArchive::Release::Architectures=${ARCH}" \
    -o "APT::FTPArchive::Release::Components=${COMP}" \
    release "dists/${DIST}" > "dists/${DIST}/Release"
)

if [ -n "${ASTRA_GPG_KEY:-}" ] && command -v gpg >/dev/null 2>&1; then
  gpg --batch --yes --default-key "${ASTRA_GPG_KEY}" -abs \
    -o "${REPO_DIR}/dists/${DIST}/Release.gpg" "${REPO_DIR}/dists/${DIST}/Release"
  gpg --batch --yes --default-key "${ASTRA_GPG_KEY}" --clearsign \
    -o "${REPO_DIR}/dists/${DIST}/InRelease" "${REPO_DIR}/dists/${DIST}/Release"
  echo "Signed APT Release metadata with key ${ASTRA_GPG_KEY}."
else
  echo "NOTE: Unsigned APT repository generated. Set ASTRA_GPG_KEY to produce Release.gpg / InRelease."
fi

echo "APT repository ready at: ${REPO_DIR}"
