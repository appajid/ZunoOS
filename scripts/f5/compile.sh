#!/bin/bash
set -euo pipefail
cd /mnt/zuno
sdk=/var/tmp/zuno-compiler.m4-arm64
out="/Volumes/Macintosh HD2/ZunoOS/build/f5-r1/compiled-$1"
mkdir -p "$out"
test ! -e "$out/zuno-shell"
exec > >(tee "$out/build.log") 2>&1
stage=$(mktemp -d "$sdk/tmp/f5.XXXXXXXX")
work=${stage#"$sdk"}
mkdir "$stage/controls"
cp -R controls/src controls/Cargo.{toml,lock} "$stage/controls/"
cp -R hardware-native "$stage/shell"
chroot "$sdk" sh -ec "cd $work/controls; cargo test --offline --locked; cargo build --offline --release --locked; cd $work/shell; sh build.sh . $work/out"
install -m755 "$stage/out/zuno-settings" "$out/zuno-shell"
install -m755 "$stage/controls/target/release/zuno-controls" "$out/zuno-controls"
(cd "$out"; sha256sum zuno-shell zuno-controls > SHA256SUMS; sha256sum -c SHA256SUMS)
echo F5_BUILD_OK
