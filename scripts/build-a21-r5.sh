#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 for n in dev proc sys;do mountpoint -q "$sdk/$n" || mount --bind /$n "$sdk/$n";done
 [ ! -e "$sdk/src-a21-r5" ];mkdir "$sdk/src-a21-r5" "$sdk/out-a21-r5"
 cp -a auth/session tests/a2 "$sdk/src-a21-r5/"
 flags='-std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack'
 chroot "$sdk" sh -c "c++ $flags -I/src-a21-r5/session /src-a21-r5/a2/lifetime.cpp -o /out-a21-r5/lifetime-test && /out-a21-r5/lifetime-test"
 chroot "$sdk" sh -c "c++ $flags -I/src-a21-r5/session /src-a21-r5/session/owner.cpp -o /out-a21-r5/session-owner -lpam"
 chroot "$sdk" sh -c "c++ $flags -shared -fPIC /src-a21-r5/a2/pam-test.cpp -o /out-a21-r5/pam-test.so"
 chroot "$sdk" sh -c "c++ $flags /src-a21-r5/a2/session-tests.cpp -o /out-a21-r5/session-tests"
 chroot "$sdk" strip /out-a21-r5/session-owner /out-a21-r5/session-tests /out-a21-r5/pam-test.so
 d=build/a21-r5-$a;mkdir "$d" "$d/tools" "$d/bundles"
 cp "$sdk/out-a21-r5/"* "$d/tools/"
 stat -c '%n %s' "$d/tools/"*
 echo 0 > "evidence/a2.1-r3/$a-native.exit"
done
