#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 mkdir "$sdk/src-a32space-r1" "$sdk/out-a32space-r1" "build/a32space-r1-$a"
 cp -a installer provisioning "$sdk/src-a32space-r1/"
 chroot "$sdk" sh -c 'cd /src-a32space-r1/installer && cargo generate-lockfile --offline && cargo test --locked --offline && cargo build --release --locked --offline' > "evidence/a3.2-space-r1/$a-native-build.log" 2>&1
 chroot "$sdk" c++ -std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack /src-a32space-r1/provisioning/main.cpp -o /out-a32space-r1/zuno-provision
 chroot "$sdk" strip /out-a32space-r1/zuno-provision
 install -m555 "$sdk/out-a32space-r1/zuno-provision" "build/a32space-r1-$a/zuno-provision"
 install -m555 "$sdk/src-a32space-r1/installer/target/release/zuno-install" "build/a32space-r1-$a/zuno-install"
 echo A32_NATIVE_PASS "$a"
done
