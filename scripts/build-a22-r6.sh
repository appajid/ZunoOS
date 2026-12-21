#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 [ ! -e "$sdk/src-a22-r6" ];mkdir "$sdk/src-a22-r6" "$sdk/out-a22-r6"
 cp -a hardware-native auth/session controls app-runtime "$sdk/src-a22-r6/"
 python3 - "$sdk" <<'PY'
import sys
from pathlib import Path
s=Path(sys.argv[1]);before=s/'src-a22-r5';after=s/'src-a22-r6'
for p in before.rglob('*'):
 if p.is_file() and 'target' not in p.relative_to(before).parts and str(p.relative_to(before))!='session/owner.cpp':assert p.read_bytes()==(after/p.relative_to(before)).read_bytes(),str(p)
PY
 chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack /src-a22-r6/session/owner.cpp -o /out-a22-r6/session-owner -lpam && strip /out-a22-r6/session-owner'
 d=build/a22-native-r6-$a;mkdir "$d"
 cp "$sdk/out-a22-r6/session-owner" "$d/session-owner"
 for n in zuno-settings session-resources zuno-controls zuno-app-runtime;do cp build/a22-native-r5-$a/$n "$d/$n";cmp build/a22-native-r5-$a/$n "$d/$n";done
 echo 0 > "evidence/a2.2-r2/$a-native-r6.exit"
done
echo A22_R6_NATIVE_PASS
