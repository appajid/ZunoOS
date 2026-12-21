#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 chroot "$sdk" readelf -W -h -l -d /out-a332-r6/zuno-trust-qa > "evidence/a3.3.2-r1/$a-elf-final.txt"
 sha256sum "$sdk/out-a332-r6/verify.cpp" "$sdk/out-a332-r6/zuno-trust-qa" "build/a332-r1-$a/zuno-trust-qa-r6" > "evidence/a3.3.2-r1/$a-native-build-identity.txt"
 chroot "$sdk" c++ --version > "evidence/a3.3.2-r1/$a-compiler.txt"
 ! grep -E 'GNU_STACK.*RWE|LOAD.*RWE' "evidence/a3.3.2-r1/$a-elf-final.txt"
 grep 'GNU_RELRO' "evidence/a3.3.2-r1/$a-elf-final.txt" >/dev/null
 grep 'BIND_NOW' "evidence/a3.3.2-r1/$a-elf-final.txt" >/dev/null
 echo A332_NATIVE_INSPECTION_PASS "$a"
done
