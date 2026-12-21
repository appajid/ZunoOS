#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a;out=$sdk/out-c1-r3;mkdir "$out";cp trust/main.cpp "$out/trust.cpp"
 chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -DTARGET_ARCH=\\\"$a\\\" -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack /out-c1-r3/trust.cpp -o /out-c1-r3/zuno-trust \$(pkg-config --cflags --libs openssl)" > "evidence/c1-r1/$a-trust-build-r3.log" 2>&1
 install -m755 "$out/zuno-trust" "build/c1-r2-$a/zuno-trust"
 chroot "$sdk" readelf -W -h -l -d /out-c1-r3/zuno-trust > "evidence/c1-r1/$a-zuno-trust-elf.txt"
 echo C1_TRUST_BUILT "$a"
done
