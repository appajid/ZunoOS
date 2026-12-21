#!/bin/bash
set -euo pipefail
a=$1;sdk=/var/tmp/zuno-compiler.m4-$a;d=$sdk/src-m14-update-r1
test ! -e "$d";mkdir -p "$d/src"
cp updates-m14/Cargo.toml updates-m14/Cargo.lock "$d/"
cp updates-m14/src/main.rs "$d/src/"
chroot "$sdk" cargo test --locked --offline --manifest-path /src-m14-update-r1/Cargo.toml
chroot "$sdk" cargo build --release --locked --offline --manifest-path /src-m14-update-r1/Cargo.toml
install -m755 "$d/target/release/zuno-update" build/m14-r4-$a/zuno-update
