#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a;src=$sdk/src-c1-tools-r1;out=$sdk/out-c1-tools-r1;mkdir "$src" "$out";cp -a installer provisioning "$src/"
 chroot "$sdk" sh -c 'cd /src-c1-tools-r1/installer && cargo test --locked --offline && cargo build --release --locked --offline' > "evidence/c1-r1/$a-install-tools-build.log" 2>&1
 chroot "$sdk" c++ -std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack /src-c1-tools-r1/provisioning/main.cpp -o /out-c1-tools-r1/zuno-provision
 chroot "$sdk" strip /out-c1-tools-r1/zuno-provision
 install -m555 "$out/zuno-provision" "build/c1-r2-$a/zuno-provision";install -m555 "$src/installer/target/release/zuno-install" "build/c1-r2-$a/zuno-install"
 mkdir -p "evidence/c1-r1/frozen-tools-$a/installer/src" "evidence/c1-r1/frozen-tools-$a/provisioning"
 cp "$src/installer/src/main.rs" "evidence/c1-r1/frozen-tools-$a/installer/src/";cp "$src/installer/Cargo.toml" "evidence/c1-r1/frozen-tools-$a/installer/";cp "$src/provisioning/main.cpp" "evidence/c1-r1/frozen-tools-$a/provisioning/"
 echo C1_INSTALL_TOOLS_BUILT "$a"
done
