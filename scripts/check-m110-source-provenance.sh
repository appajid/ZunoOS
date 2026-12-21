#!/bin/sh
set -eu
for arch in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$arch
 for f in hardware-native/*;do [ -f "$f" ] || continue;case "$f" in */.DS_Store)continue;;esac;cmp "$f" "$sdk/src-hardware-m110-closure/${f##*/}";done
 for f in desktop-runtime/src/*.rs;do cmp "$f" "$sdk/src-runtime-m110/src/${f##*/}";done
 cmp updates/src/main.rs "$sdk/src-updates-m110-confirm/src/main.rs"
 cmp "$sdk/out-m110-closure/zuno-settings" "build/m10.10-final-$arch/zuno-settings"
 cmp "$sdk/out-m110-closure/libzuno-accessibility.so" "build/m10.10-final-$arch/libzuno-accessibility.so"
 cmp "$sdk/src-updates-m110-confirm/target/release/zuno-update" "build/m10-ab2-$arch/zuno-update"
 echo M110_SOURCE_AND_BUILT_PAYLOAD_MATCH "$arch"
done
