#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
[ ! -e "$sdk/src-compat-m11-r4" ];cp -R compatibility "$sdk/src-compat-m11-r4"
chroot "$sdk" sh -c 'cd /src-compat-m11-r4 && cargo generate-lockfile --offline && cargo test --offline --locked && cargo build --release --offline --locked'
mkdir -p "build/m11-r4-bin-$arch";cp "$sdk/src-compat-m11-r4/target/release/zuno-compat" "build/m11-r4-bin-$arch/"
[ "$(stat -c %s build/m11-r4-bin-$arch/zuno-compat)" -le 524288 ]
