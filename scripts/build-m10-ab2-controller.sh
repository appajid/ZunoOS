#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
mkdir -p "$sdk/src-updates-m110-confirm/src"
cp updates/Cargo.toml updates/Cargo.lock "$sdk/src-updates-m110-confirm/"
cp updates/src/main.rs "$sdk/src-updates-m110-confirm/src/"
chroot "$sdk" cargo test --offline --locked --manifest-path /src-updates-m110-confirm/Cargo.toml
chroot "$sdk" cargo build --release --offline --locked --manifest-path /src-updates-m110-confirm/Cargo.toml
cp "$sdk/src-updates-m110-confirm/target/release/zuno-update" "build/m10-ab2-$arch/zuno-update"
sha256sum "build/m10-ab2-$arch/zuno-update"
