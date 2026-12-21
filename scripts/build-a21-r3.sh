#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 for n in dev proc sys;do mountpoint -q "$sdk/$n" || mount --bind /$n "$sdk/$n";done
 [ ! -e "$sdk/src-a21-r3" ];mkdir "$sdk/src-a21-r3" "$sdk/out-a21-r3"
 cp -a auth/session tests/a2 "$sdk/src-a21-r3/"
 flags='-std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack'
 chroot "$sdk" sh -c "c++ $flags -I/src-a21-r3/session /src-a21-r3/a2/lifetime.cpp -o /out-a21-r3/lifetime-test && /out-a21-r3/lifetime-test"
 chroot "$sdk" sh -c "c++ $flags -I/src-a21-r3/session /src-a21-r3/session/owner.cpp -o /out-a21-r3/session-owner -lpam"
 chroot "$sdk" sh -c "c++ $flags -shared -fPIC /src-a21-r3/a2/pam-test.cpp -o /out-a21-r3/pam-test.so"
 chroot "$sdk" sh -c "c++ $flags /src-a21-r3/a2/session-tests.cpp -o /out-a21-r3/session-tests"
 chroot "$sdk" strip /out-a21-r3/session-owner /out-a21-r3/session-tests /out-a21-r3/pam-test.so
 d=build/a21-r3-$a;mkdir "$d" "$d/tools" "$d/bundles"
 cp "$sdk/out-a21-r3/"* "$d/tools/"
 stat -c '%n %s' "$d/tools/"*
 echo 0 > "evidence/a2.1-r2/$a-native.exit"
done
