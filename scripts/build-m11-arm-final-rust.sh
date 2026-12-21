#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
[ ! -e "$sdk/src-compat-m11-final" ];[ ! -e "$sdk/src-controls-m11-final" ]
cp -R compatibility "$sdk/src-compat-m11-final";cp -R controls "$sdk/src-controls-m11-final"
for name in compat controls;do
 chroot "$sdk" sh -c "cd /src-$name-m11-final && cargo generate-lockfile --offline && cargo test --offline --locked && cargo build --release --offline --locked"
done
mkdir -p build/m11-final-bin-arm64
cp "$sdk/src-compat-m11-final/target/release/zuno-compat" "$sdk/src-controls-m11-final/target/release/zuno-controls" build/m11-final-bin-arm64/
