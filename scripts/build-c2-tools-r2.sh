#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a; src=$sdk/src-c2-r2;out=$sdk/out-c2-r2;mkdir "$src" "$out";mkdir -p "build/c2-r1-$a"
 cp -a installer provisioning rescue "$src/"
 chroot "$sdk" sh -c 'cd /src-c2-r2/installer && cargo test --locked --offline && cargo build --release --locked --offline' > "evidence/c2-r1/$a-installer-build-r2.log" 2>&1
 chroot "$sdk" sh -c 'cd /src-c2-r2/rescue && cargo generate-lockfile --offline && cargo build --release --locked --offline' > "evidence/c2-r1/$a-rescue-build-r2.log" 2>&1
 chroot "$sdk" c++ -std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack /src-c2-r2/provisioning/main.cpp -o /out-c2-r2/zuno-provision
 chroot "$sdk" strip /out-c2-r2/zuno-provision
 install -m555 "$src/installer/target/release/zuno-install" "build/c2-r1-$a/zuno-install"
 install -m555 "$src/rescue/target/release/zuno-rescue" "build/c2-r1-$a/zuno-rescue"
 install -m555 "$out/zuno-provision" "build/c2-r1-$a/zuno-provision"
 echo C2_NATIVE_BUILT "$a"
done
cp /var/tmp/zuno-compiler.m4-arm64/src-c2-r2/rescue/Cargo.lock rescue/
