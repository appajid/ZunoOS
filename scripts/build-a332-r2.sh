#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a;out=$sdk/out-a332-r2
 mkdir "$out";cp trust-qualification/verify.cpp "$out/verify.cpp"
 chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -DTARGET_ARCH=\\\"$a\\\" -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack /out-a332-r2/verify.cpp -o /out-a332-r2/zuno-trust-qa \$(pkg-config --cflags --libs openssl json-glib-1.0)" > "evidence/a3.3.2-r1/$a-native-build-r2.log" 2>&1
 mkdir -p "build/a332-r1-$a/bundles";install -m755 "$out/zuno-trust-qa" "build/a332-r1-$a/zuno-trust-qa-r2"
 chroot "$sdk" readelf -W -l /out-a332-r2/zuno-trust-qa > "evidence/a3.3.2-r1/$a-elf-r2.txt"
done
