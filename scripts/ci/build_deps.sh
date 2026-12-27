#!/usr/bin/env bash
set -euo pipefail

# Populate .cache/dependencies/ inside AniketosHEN_2.0:
#   - kstuff.elf from eymenhuda/kstuff-ng-fastrace/releases/latest (SHA-256 verified)
#   - ftpsrv, klogsrv, gdbsrv, shsrv, websrv built from ps5-payload-dev against 14.42 SDK
#   - rpcsrv.elf extracted from Andrew-dll/AniketosHEN_2.0/releases/latest (SHA-256 verified)

REPO_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
DEPS_DIR="${1:-${REPO_ROOT}/.cache/dependencies}"
mkdir -p "${DEPS_DIR}"

PS5_SDK="${PS5_PAYLOAD_SDK:-/opt/ps5-payload-sdk}"
export PS5_PAYLOAD_SDK="${PS5_SDK}"
# shellcheck source=/dev/null
source "${PS5_SDK}/toolchain/prospero.sh"

TMP_DIR="$(mktemp -d)"
trap 'rm -rf -- "${TMP_DIR}"' EXIT

AUTH_HDR=()
if [[ -n "${GH_TOKEN:-}" ]]; then
  AUTH_HDR=(-H "Authorization: Bearer ${GH_TOKEN}")
fi

echo "[1/3] Fetching eymenhuda/kstuff-ng-fastrace latest release..."
KSTUFF_JSON="$(curl -fsSL "${AUTH_HDR[@]}" https://api.github.com/repos/eymenhuda/kstuff-ng-fastrace/releases/latest)"
KSTUFF_TAG="$(printf '%s' "${KSTUFF_JSON}" | python3 -c 'import json,sys; print(json.load(sys.stdin)["tag_name"])')"
KSTUFF_URL="$(printf '%s' "${KSTUFF_JSON}" | python3 -c 'import json,sys; print(next(a["browser_download_url"] for a in json.load(sys.stdin)["assets"] if a["name"] == "kstuff-ng-fastrace.elf"))')"
KSTUFF_SHA_URL="$(printf '%s' "${KSTUFF_JSON}" | python3 -c 'import json,sys; print(next(a["browser_download_url"] for a in json.load(sys.stdin)["assets"] if a["name"] == "kstuff-ng-fastrace.elf.sha256"))')"
curl -fsSL -o "${TMP_DIR}/kstuff.elf" "${KSTUFF_URL}"
EXPECTED_KSTUFF_SHA="$(curl -fsSL "${KSTUFF_SHA_URL}" | awk '{print tolower($1)}')"
ACTUAL_KSTUFF_SHA="$(python3 -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "${TMP_DIR}/kstuff.elf")"
if [[ "${EXPECTED_KSTUFF_SHA}" != "${ACTUAL_KSTUFF_SHA}" ]]; then
  echo "ERROR: kstuff-ng-fastrace.elf SHA-256 mismatch: ${ACTUAL_KSTUFF_SHA} != ${EXPECTED_KSTUFF_SHA}" >&2
  exit 1
fi
cp "${TMP_DIR}/kstuff.elf" "${DEPS_DIR}/kstuff.elf"
echo "  -> kstuff.elf (${KSTUFF_TAG}, sha256=${ACTUAL_KSTUFF_SHA})"

echo "[2/3] Building 5 ps5-payload-dev service ELFs against ${PS5_SDK}..."
SVC_DIR="${TMP_DIR}/svc"
mkdir -p "${SVC_DIR}"

git clone --depth 1 https://github.com/ps5-payload-dev/ftpsrv.git "${SVC_DIR}/ftpsrv"
cmake -S "${SVC_DIR}/ftpsrv" -B "${SVC_DIR}/ftpsrv/build" \
  -DCMAKE_TOOLCHAIN_FILE="${PS5_SDK}/toolchain/prospero.cmake" \
  -DCMAKE_BUILD_TYPE=Release >/dev/null
cmake --build "${SVC_DIR}/ftpsrv/build" -j"$(nproc)"
cp "${SVC_DIR}/ftpsrv/build/ftpsrv-ps5.elf" "${DEPS_DIR}/ftpsrv.elf"

git clone --depth 1 https://github.com/ps5-payload-dev/klogsrv.git "${SVC_DIR}/klogsrv"
make -C "${SVC_DIR}/klogsrv" -f Makefile.ps5 -j"$(nproc)"
cp "${SVC_DIR}/klogsrv/klogsrv-ps5.elf" "${DEPS_DIR}/klogsrv.elf"

git clone --depth 1 https://github.com/ps5-payload-dev/gdbsrv.git "${SVC_DIR}/gdbsrv"
make -C "${SVC_DIR}/gdbsrv" -f Makefile.ps5 -j"$(nproc)"
cp "${SVC_DIR}/gdbsrv/gdbsrv-ps5.elf" "${DEPS_DIR}/gdbsrv.elf"

git clone --depth 1 https://github.com/ps5-payload-dev/shsrv.git "${SVC_DIR}/shsrv"
make -C "${SVC_DIR}/shsrv" -j"$(nproc)"
cp "${SVC_DIR}/shsrv/shsrv-ps5.elf" "${DEPS_DIR}/shsrv.elf"

git clone --depth 1 https://github.com/ps5-payload-dev/websrv.git "${SVC_DIR}/websrv"
make -C "${SVC_DIR}/websrv" -f Makefile.ps5 -j"$(nproc)"
cp "${SVC_DIR}/websrv/websrv-ps5.elf" "${DEPS_DIR}/websrv.elf"

echo "[3/3] Extracting rpcsrv.elf from Andrew-dll/AniketosHEN_2.0 latest release..."
UP_JSON="$(curl -fsSL "${AUTH_HDR[@]}" https://api.github.com/repos/Andrew-dll/AniketosHEN_2.0/releases/latest)"
UP_URL="$(printf '%s' "${UP_JSON}" | python3 -c 'import json,sys; print(next(a["browser_download_url"] for a in json.load(sys.stdin)["assets"] if a["name"] == "AniketosHEN.elf"))')"
UP_SHA_URL="$(printf '%s' "${UP_JSON}" | python3 -c 'import json,sys; print(next(a["browser_download_url"] for a in json.load(sys.stdin)["assets"] if a["name"] == "AniketosHEN.elf.sha256"))')"
curl -fsSL -o "${TMP_DIR}/AniketosHEN.elf" "${UP_URL}"
EXPECTED_UP_SHA="$(curl -fsSL "${UP_SHA_URL}" | awk '{print tolower($1)}')"
ACTUAL_UP_SHA="$(python3 -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "${TMP_DIR}/AniketosHEN.elf")"
if [[ "${EXPECTED_UP_SHA}" != "${ACTUAL_UP_SHA}" ]]; then
  echo "ERROR: Upstream AniketosHEN.elf SHA-256 mismatch: ${ACTUAL_UP_SHA} != ${EXPECTED_UP_SHA}" >&2
  exit 1
fi
python3 "${REPO_ROOT}/scripts/ci/extract_rpcsrv.py" \
  --input "${TMP_DIR}/AniketosHEN.elf" \
  --output "${DEPS_DIR}/rpcsrv.elf"

ls -lh "${DEPS_DIR}"/*.elf
