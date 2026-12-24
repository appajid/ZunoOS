#!/bin/bash
# Make and sign ZunoOS updates. Only the owner runs this, on their own Mac.
#
#   scripts/update-signing.sh new-key            make the update key (once)
#   scripts/update-signing.sh bundle BUILD_DIR   make the signed update from a build
#
# The keys live in ZUNO_UPDATE_KEYS (default ~/ZunoOS-update-key), outside the
# project, and never go into the project, GitHub, logs or reports. Keep a copy
# of that folder somewhere safe and offline: without it, computers running
# ZunoOS can no longer be updated.
#
# new-key makes an offline root key and an update signing key, both locked
# with passphrases you type (never on a command line), and copies only the
# public part to config/update/keyring.pem. Builds made after that carry it,
# and install only updates signed with this key.
#
# bundle writes zunoos-VERSION-ARCH.raucb and .raucb.sha256 into BUILD_DIR, and
# prints the command that publishes them as a GitHub release.
#
# On a Mac this runs itself inside the zunoos-tools Docker image.
set -euo pipefail
usage() { sed -n '2,6p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 64; }
die() { echo "STOPPED: $*" >&2; exit 1; }
repo=$(cd "$(dirname "$0")/.." && pwd -P)
keys=${ZUNO_UPDATE_KEYS:-$HOME/ZunoOS-update-key}
cmd=${1:-}
case "$cmd" in new-key) ;; bundle) [ -n "${2:-}" ] || usage ;; *) usage ;; esac

# --- On the Mac: run the same command in the Linux tools container.
if [ -z "${ZUNO_IN_CONTAINER:-}" ] && ! { [ "$(uname -s)" = Linux ] && command -v rauc >/dev/null; }; then
  command -v docker >/dev/null || die "Docker Desktop is needed."
  case "$(uname -m)" in arm64|aarch64) plat=arm64 ;; *) plat=amd64 ;; esac
  docker build -q --platform "linux/$plat" -t zunoos-signing - >/dev/null <<'D'
FROM debian:trixie
RUN apt-get update && apt-get install -y --no-install-recommends rauc openssl squashfs-tools ca-certificates \
    && rm -rf /var/lib/apt/lists/*
D
  mkdir -p "$keys"; chmod 700 "$keys"
  args=(-v "$repo:/repo" -v "$keys:/keys" -e ZUNO_IN_CONTAINER=1 -e ZUNO_UPDATE_KEYS=/keys)
  if [ "$cmd" = bundle ]; then
    build=$(cd "$2" && pwd -P)
    exec docker run --rm -it --platform "linux/$plat" "${args[@]}" -v "$build:/build" zunoos-signing \
      /repo/scripts/update-signing.sh bundle /build
  fi
  exec docker run --rm -it --platform "linux/$plat" "${args[@]}" zunoos-signing /repo/scripts/update-signing.sh new-key
fi

umask 077
mkdir -p "$keys"

ask() {  # ask VAR WHAT: read a passphrase twice, without showing it
  local one two
  while :; do
    read -r -s -p "Passphrase for $2: " one; echo
    [ ${#one} -ge 8 ] || { echo "Use at least 8 characters."; continue; }
    read -r -s -p "Type it again: " two; echo
    [ "$one" = "$two" ] && break
    echo "They did not match; try again."
  done
  export "$1=$one"
}

new_key() {
  [ -e "$keys/sign.key" ] && die "$keys already has an update key. Builds already in use trust it; making a new one would stop them updating."
  cd "$keys"
  cat > ca.cnf <<'C'
[ca]
default_ca = zuno
[zuno]
dir = .
database = ./index.txt
crlnumber = ./crlnumber
rand_serial = yes
certificate = ./ca.pem
private_key = ./ca.key
new_certs_dir = .
default_md = sha256
default_crl_days = 3650
default_days = 3650
policy = anything
unique_subject = no
[anything]
commonName = supplied
[root]
basicConstraints = critical, CA:true
keyUsage = critical, keyCertSign, cRLSign
subjectKeyIdentifier = hash
[signer]
basicConstraints = critical, CA:false
keyUsage = critical, digitalSignature
extendedKeyUsage = critical, codeSigning
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid
C
  : > index.txt; echo 1000 > crlnumber
  # Each passphrase is asked for once (twice to confirm) and handed to openssl
  # through the environment, never on a command line.
  ask ZUNO_ROOT_PASS "the root key (only needed to make a new signing key)"
  ask ZUNO_SIGN_PASS "the signing key (you type it for every update)"
  trap 'unset ZUNO_ROOT_PASS ZUNO_SIGN_PASS; rm -f "$keys"/ca.key "$keys"/sign.key "$keys"/sign.csr' ERR
  echo "== Making the keys"
  openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -aes-256-cbc -pass env:ZUNO_ROOT_PASS -out ca.key
  openssl req -new -x509 -config ca.cnf -extensions root -key ca.key -passin env:ZUNO_ROOT_PASS -days 7300 \
    -subj "/O=ZunoOS/CN=ZunoOS Update Root" -out ca.pem
  openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -aes-256-cbc -pass env:ZUNO_SIGN_PASS -out sign.key
  openssl req -new -key sign.key -passin env:ZUNO_SIGN_PASS -subj "/O=ZunoOS/CN=ZunoOS Update Signing" -out sign.csr
  openssl ca -batch -config ca.cnf -extensions signer -days 3650 -notext -passin env:ZUNO_ROOT_PASS -in sign.csr -out sign.pem 2>/dev/null
  openssl ca -config ca.cnf -gencrl -passin env:ZUNO_ROOT_PASS -out crl.pem 2>/dev/null
  trap - ERR
  unset ZUNO_ROOT_PASS ZUNO_SIGN_PASS
  rm -f sign.csr ./*.old ./*[0-9A-F].pem
  cat ca.pem crl.pem > keyring.pem
  openssl verify -CAfile ca.pem -purpose any sign.pem >/dev/null || die "the new key does not verify"
  install -d "$repo/config/update"
  (umask 022; cp keyring.pem "$repo/config/update/keyring.pem")
  echo
  echo "Done. Public part: config/update/keyring.pem (safe to publish; commit it)."
  echo "Private keys: $keys. Copy this folder to a safe place offline now."
}

bundle() {
  local b=$1 arch version
  for f in root.sqfs SHA256SUMS; do [ -s "$b/$f" ] || die "$b/$f is missing; give the folder of a finished build"; done
  [ -s "$keys/sign.key" ] || die "no update key yet. Run: scripts/update-signing.sh new-key"
  (cd "$b" && sha256sum -c --ignore-missing --quiet SHA256SUMS) || die "the build's files do not match SHA256SUMS"
  version=$(unsquashfs -cat "$b/root.sqfs" usr/lib/zunoos/system-version 2>/dev/null | tr -d '\n')
  [[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+(-(dev|beta|rc)\.[0-9]+)?$ ]] || die "the build has no system version"
  case "$(unsquashfs -cat "$b/root.sqfs" usr/lib/zunoos/update.conf 2>/dev/null | sed -n 's/^arch=//p')" in
    arm64) arch=arm64 ;; amd64) arch=amd64 ;; *) die "the build has no update settings (usr/lib/zunoos/update.conf)" ;;
  esac
  local work; work=$(mktemp -d)
  trap 'rm -rf "$work"' RETURN
  ln "$b/root.sqfs" "$work/root.sqfs" 2>/dev/null || cp "$b/root.sqfs" "$work/root.sqfs"
  printf '[update]\ncompatible=zunoos-%s\nversion=%s\n\n[bundle]\nformat=verity\n\n[image.rootfs]\nfilename=root.sqfs\n' \
    "$arch" "$version" > "$work/manifest.raucm"
  local name="zunoos-$version-$arch.raucb"
  rm -f "$b/$name" "$b/$name.sha256"
  echo "== Signing ZunoOS $version for $arch (signing key passphrase)"
  read -r -s -p "Passphrase: " RAUC_KEY_PASSPHRASE; echo
  export RAUC_KEY_PASSPHRASE
  rauc bundle --cert="$keys/sign.pem" --key="$keys/sign.key" "$work" "$b/$name" >/dev/null
  unset RAUC_KEY_PASSPHRASE
  # Check it the way a ZunoOS computer will (config/boot/rauc-system.conf).
  printf '[system]\ncompatible=zunoos-%s\nbootloader=noop\nbundle-formats=verity\ndata-directory=%s\n[keyring]\npath=%s\ncheck-purpose=codesign\ncheck-crl=true\nallow-partial-chain=false\n[slot.rootfs.0]\ndevice=/dev/null\ntype=raw\nbootname=A\n' \
    "$arch" "$work" "$keys/keyring.pem" > "$work/system.conf"
  rauc info --conf="$work/system.conf" "$b/$name" >/dev/null 2>&1 || die "the signed update does not verify"
  (cd "$b" && sha256sum "$name" > "$name.sha256")
  echo
  echo "Made $b/$name"
  echo "Publish it (the release notes are shown in Settings > Software Update):"
  local pre=""; [[ $version == *-* ]] && pre=" --prerelease"
  echo "  gh release create v$version$pre --title \"ZunoOS $version\" --notes \"…\" \\"
  echo "    \"$name\" \"$name.sha256\""
}

if [ "$cmd" = new-key ]; then new_key; else bundle "$2"; fi
