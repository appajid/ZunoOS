#!/bin/sh
set -eu
a=$1;sdk=/var/tmp/zuno-compiler.m4-$a
[ ! -e "$sdk/src-m13-probe-r1" ];cp -R tests/m13/probe "$sdk/src-m13-probe-r1"
chroot "$sdk" sh -c 'cd /src-m13-probe-r1 && cargo generate-lockfile --offline && cargo test --locked --offline && cargo build --release --locked --offline'
cp "$sdk/src-m13-probe-r1/target/release/zuno-m13-probe" "build/m13-r1-$a/tools/m13-probe"
