#!/bin/sh
# Existing pinned M4 compiler roots; first-party updater has no crate dependencies.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 64
arch=${1:-};case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
sdk=/var/tmp/zuno-compiler.m4-$arch
[ ! -L "$sdk" ] && [ "$(cat "$sdk/zuno-m4-compiler.arch")" = "$arch" ]
mkdir -p "$sdk/src-updates/src" "$repo/build/m9-$arch"
cp "$repo/updates/Cargo.toml" "$repo/updates/Cargo.lock" "$sdk/src-updates/"
cp "$repo/updates/src/main.rs" "$sdk/src-updates/src/"
chroot "$sdk" cargo test --offline --locked --manifest-path /src-updates/Cargo.toml
chroot "$sdk" cargo build --release --offline --locked --manifest-path /src-updates/Cargo.toml
cp "$sdk/src-updates/target/release/zuno-update" "$repo/build/m9-$arch/zuno-update"
sha256sum "$repo/updates/src/main.rs" "$repo/updates/Cargo.toml" "$repo/updates/Cargo.lock" "$repo/build/m9-$arch/zuno-update"
