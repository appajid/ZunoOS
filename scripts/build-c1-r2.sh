#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a;out=$sdk/out-c1-r2;mkdir "$out";mkdir -p "build/c1-r1-$a/bundles";cp trust/main.cpp "$out/trust.cpp"
 chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -DTARGET_ARCH=\\\"$a\\\" -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack /out-c1-r2/trust.cpp -o /out-c1-r2/zuno-trust \$(pkg-config --cflags --libs openssl)" > "evidence/c1-r1/$a-trust-build-r2.log" 2>&1
 install -m755 "$out/zuno-trust" "build/c1-r1-$a/zuno-trust"
 d=$sdk/src-c1-r2-updater;mkdir -p "$d/src" "$d/.cargo";cp updates-c1-r1/.cargo/config.toml "$d/.cargo/";cp updates-c1-r1/Cargo.toml updates-c1-r1/Cargo.lock "$d/";cp updates-c1-r1/src/main.rs "$d/src/"
 chroot "$sdk" sh -c 'cd /src-c1-r2-updater && cargo test --locked --offline && cargo build --release --locked --offline' > "evidence/c1-r1/$a-updater-build.log" 2>&1
 install -m755 "$d/target/release/zuno-update" "build/c1-r1-$a/zuno-update"
 for b in zuno-trust zuno-update;do chroot "$sdk" readelf -W -l "$([ "$b" = zuno-trust ] && echo /out-c1-r2/zuno-trust || echo /src-c1-r2-updater/target/release/zuno-update)" > "evidence/c1-r1/$a-$b-elf.txt";done
 echo C1_NATIVE_BUILT "$a"
done
