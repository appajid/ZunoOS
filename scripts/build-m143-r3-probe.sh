#!/bin/bash
set -euo pipefail
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a;src=$sdk/src-m143-r3;test ! -e "$src";mkdir "$src"
 cp tests/m143/runtime-probe-r3.rs "$src/runtime-probe-r2.rs"
 chroot "$sdk" rustc --edition=2024 -D warnings /src-m143-r3/runtime-probe-r2.rs -o /src-m143-r3/runtime-probe -l c -C opt-level=z -C lto=fat -C codegen-units=1 -C panic=abort -C strip=symbols -C link-arg=-Wl,-z,max-page-size=4096 -C link-arg=-Wl,-z,separate-code
 cmp "$src/runtime-probe" build/m143-r2-$a/runtime-probe
 echo M143_CLEAN_PROBE_IDENTICAL "$a"
done
