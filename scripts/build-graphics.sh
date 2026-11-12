#!/bin/sh
# Disposable Linux VM only. Compiler roots are separate from runtime images.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 1
case "${1:-}" in amd64|arm64) arch=$1 ;; *) exit 2 ;; esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
. "$repo/config/build.env"
root=$(mktemp -d /var/tmp/zuno-compiler.XXXXXX)
trap 'sh "$repo/scripts/cleanup-root.sh" "$root"' EXIT
mmdebstrap --mode=root --variant=minbase --architectures="$arch" --components=main \
 --aptopt='Acquire::Check-Valid-Until "false"' \
 --include=g++,pkg-config,libwayland-dev,libcairo2-dev,wayland-protocols,file \
 "$ZUNO_SUITE" "$root" "https://snapshot.debian.org/archive/debian/$ZUNO_SNAPSHOT/"
mkdir -p "$root/src" "$repo/build/graphics-$arch"
cp "$repo"/graphics/* "$root/src/"
chroot "$root" sh /src/build.sh /src /out
(cd "$root/src" && sha256sum session.cpp build.sh) > "$repo/build/graphics-$arch/client-source.sha256"
chroot "$root" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\n' > "$repo/build/graphics-$arch/compiler-packages.tsv"
cp "$root/out/zuno-session" "$repo/build/graphics-$arch/"
cp "$root/out/xdg-shell-protocol.c" "$root/out/xdg-shell-client-protocol.h" "$repo/build/graphics-$arch/"
printf 'GRAPHICS_BUILD_OK arch=%s\n' "$arch"
