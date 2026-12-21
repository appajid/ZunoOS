#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
mkdir -p "$sdk/src-updates-m110/src"
cp updates/Cargo.toml updates/Cargo.lock "$sdk/src-updates-m110/"
cp updates/src/main.rs "$sdk/src-updates-m110/src/"
chroot "$sdk" cargo test --offline --locked --manifest-path /src-updates-m110/Cargo.toml
chroot "$sdk" cargo build --release --offline --locked --manifest-path /src-updates-m110/Cargo.toml
cp "$sdk/src-updates-m110/target/release/zuno-update" "build/m10-ab-$arch/zuno-update"
sha256sum "build/m10-ab-$arch/zuno-update"
