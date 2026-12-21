#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
[ ! -e "$sdk/src-installer-m12-r12" ];cp -R installer "$sdk/src-installer-m12-r12"
chroot "$sdk" sh -c 'cd /src-installer-m12-r12 && cargo generate-lockfile --offline && cargo test --locked --offline && cargo build --release --locked --offline'
mkdir -p "build/m12-bin-$arch";cp "$sdk/src-installer-m12-r12/target/release/zuno-install" "build/m12-bin-$arch/"
