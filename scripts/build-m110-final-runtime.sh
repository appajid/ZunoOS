#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
mkdir -p "$sdk/src-runtime-m110/src" "build/m10.10-final-$arch"
cp desktop-runtime/Cargo.toml desktop-runtime/Cargo.lock "$sdk/src-runtime-m110/"
cp desktop-runtime/src/*.rs "$sdk/src-runtime-m110/src/"
chroot "$sdk" cargo test --offline --locked --manifest-path /src-runtime-m110/Cargo.toml
chroot "$sdk" cargo build --release --offline --locked --manifest-path /src-runtime-m110/Cargo.toml
cp "$sdk/src-runtime-m110/target/release/zuno-desktop-runtime" "build/m10.10-final-$arch/zuno-app-runtime"
sha256sum "build/m10.10-final-$arch/zuno-app-runtime"
