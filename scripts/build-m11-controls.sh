#!/bin/sh
set -eu
arch=$1
case "$arch" in arm64|amd64);;*)exit 64;;esac
sdk=/var/tmp/zuno-compiler.m4-$arch
[ ! -e "$sdk/src-controls-m11-r2" ]
cp -R controls "$sdk/src-controls-m11-r2"
chroot "$sdk" sh -c 'cd /src-controls-m11-r2 && cargo generate-lockfile --offline && cargo test --offline --locked && cargo build --release --offline --locked'
mkdir -p "build/m11-native-bins-$arch"
cp "$sdk/src-controls-m11-r2/target/release/zuno-controls" "build/m11-native-bins-$arch/"
