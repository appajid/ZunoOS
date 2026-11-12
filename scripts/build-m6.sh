#!/bin/sh
# Stage immutable inputs; compiler roots are disposable, retained for fast fixes.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 1
mode=${1:-}; arch=${2:-}
case "$arch" in amd64|arm64) ;; *) exit 2 ;; esac
case "$mode" in compile) [ "$#" = 2 ] || exit 2 ;; image) [ "$#" = 3 ] || exit 2 ;; *) exit 2 ;; esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
stage=$(mktemp -d /var/tmp/zuno-inputs.m6.XXXXXX)
trap 'rm -rf -- "$stage"' EXIT
cp -a "$repo/scripts" "$repo/config" "$repo/assets" "$repo/graphics" "$repo/native" "$repo/platform" "$repo/app-native" "$repo/app-runtime" "$repo/desktop-native" "$repo/desktop-runtime" "$stage/"
rm -rf "$stage/platform/target" "$stage/app-runtime/target" "$stage/desktop-runtime/target"
(cd "$stage" && find scripts config assets graphics native platform app-native app-runtime desktop-native desktop-runtime -type f ! -path '*/__pycache__/*' ! -path '*/target/*' -print0 | sort -z | xargs -0 sha256sum) > "$stage/source-inputs.sha256"
mkdir -p "$repo/build/m6-$arch"
if [ "$mode" = compile ]; then
    . "$stage/config/build.env"
    compiler=/var/tmp/zuno-compiler.m4-$arch
    if [ ! -e "$compiler" ]; then
        mmdebstrap --mode=root --variant=minbase --architectures="$arch" --components=main \
          --aptopt='Acquire::Check-Valid-Until "false"' \
          --include=g++,pkg-config,libwayland-dev,libcairo2-dev,wayland-protocols,file,cargo,rustc,libdbus-1-dev \
          "$ZUNO_SUITE" "$compiler" "https://snapshot.debian.org/archive/debian/$ZUNO_SNAPSHOT/"
        printf '%s\n' "$arch" > "$compiler/zuno-m4-compiler.arch"
    fi
    [ ! -L "$compiler" ] && [ "$(cat "$compiler/zuno-m4-compiler.arch")" = "$arch" ] || exit 1
    rm -rf "$compiler/src-platform"
    cp -a "$stage/platform" "$compiler/src-platform"
    chroot "$compiler" cargo test --offline --locked --manifest-path /src-platform/Cargo.toml -- --test-threads=1
    rm -rf "$compiler/src-app-native" "$compiler/src-app-runtime"
    cp -a "$stage/desktop-native" "$compiler/src-app-native"
    cp -a "$stage/desktop-runtime" "$compiler/src-app-runtime"
    chroot "$compiler" sh /src-app-native/build.sh /src-app-native /out-m6
    chroot "$compiler" cargo test --offline --locked --manifest-path /src-app-runtime/Cargo.toml -- --test-threads=1
    chroot "$compiler" cargo build --release --offline --locked --manifest-path /src-app-runtime/Cargo.toml
    cp "$compiler/src-app-runtime/target/release/zuno-desktop-runtime" "$repo/build/m6-$arch/zuno-app-runtime"
    cp "$compiler/out-m6/zuno-settings" "$compiler/out-m6/shell-probe" "$repo/build/m6-$arch/"
    chroot "$compiler" file /out-m6/zuno-settings /src-app-runtime/target/release/zuno-desktop-runtime
    chroot "$compiler" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\n' > "$repo/build/m6-$arch/compiler-packages.tsv"
    cp "$stage/source-inputs.sha256" "$repo/build/m6-$arch/compiler-source-inputs.sha256"
    (cd "$repo/build/m6-$arch" && sha256sum zuno-settings zuno-app-runtime shell-probe > BINARIES.sha256)
else
    mkdir -p "$stage/build"
    cp -a "$repo/build/graphics-$arch" "$stage/build/"
    cp -a "$repo/build/m4-$arch" "$repo/build/m5-$arch" "$repo/build/m6-$arch" "$stage/build/"
    sh "$stage/scripts/build-rootfs.sh" "$arch" "$3" desktop
    cp "$stage/source-inputs.sha256" "$3/source-inputs.sha256"
    cp "$repo/build/m6-$arch/BINARIES.sha256" "$3/BINARIES.sha256"
fi
printf 'M6_FROZEN_BUILD_OK mode=%s arch=%s\n' "$mode" "$arch"
