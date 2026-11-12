#!/bin/sh
# Freeze source inputs before any lengthy build; never execute a changing 9P script.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 1
[ "$#" -ge 2 ] || exit 2
mode=$1; arch=$2; shift 2
case "$arch" in amd64|arm64) ;; *) exit 2 ;; esac
case "$mode" in image) [ "$#" = 1 ] || exit 2 ;; compile) [ "$#" = 0 ] || exit 2 ;; *) exit 2 ;; esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
stage=$(mktemp -d /var/tmp/zuno-inputs.XXXXXX)
cleanup() { [ -d "$stage" ] && [ ! -L "$stage" ] && rm -rf -- "$stage"; }
trap cleanup EXIT
cp -a "$repo/scripts" "$repo/config" "$repo/assets" "$repo/graphics" "$stage/"
mkdir -p "$stage/build"
if [ "$mode" = image ]; then
    cp -a "$repo/build/graphics-$arch" "$stage/build/"
fi
(cd "$stage" && find scripts config assets graphics -type f ! -path '*/__pycache__/*' -print0 | sort -z | xargs -0 sha256sum) > "$stage/source-inputs.sha256"
if [ "$mode" = image ]; then
    sh "$stage/scripts/build-rootfs.sh" "$arch" "$1" graphics
    cp "$stage/source-inputs.sha256" "$1/source-inputs.sha256"
    sha256sum "$stage/build/graphics-$arch/zuno-session" > "$1/session.sha256"
else
    sh "$stage/scripts/build-graphics.sh" "$arch"
    mkdir -p "$repo/build/graphics-$arch"
    cp "$stage/build/graphics-$arch/"* "$repo/build/graphics-$arch/"
    cp "$stage/source-inputs.sha256" "$repo/build/graphics-$arch/source-inputs.sha256"
fi
printf 'FROZEN_BUILD_OK mode=%s arch=%s\n' "$mode" "$arch"
