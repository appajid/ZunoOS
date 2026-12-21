#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 [ ! -e "$sdk/src-a22-r3" ];mkdir "$sdk/src-a22-r3" "$sdk/out-a22-r3"
 cp -a hardware-native auth/session controls app-runtime "$sdk/src-a22-r3/"
 python3 - "$sdk" <<'PY'
import sys
from pathlib import Path
s=Path(sys.argv[1]);before=s/'src-a22-r2';after=s/'src-a22-r3'
for p in before.rglob('*'):
 if p.is_file() and 'target' not in p.relative_to(before).parts and str(p.relative_to(before)) not in {'session/resources.cpp','session/owner.cpp'}:assert p.read_bytes()==(after/p.relative_to(before)).read_bytes(),str(p)
PY
 chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack /src-a22-r3/session/resources.cpp -o /out-a22-r3/session-resources && strip /out-a22-r3/session-resources'
 d=build/a22-native-r3-$a;mkdir "$d"
 for n in zuno-settings zuno-controls zuno-app-runtime;do cp build/a22-native-r2-$a/$n "$d/$n";cmp build/a22-native-r2-$a/$n "$d/$n";done
 cp "$sdk/out-a22-r3/session-resources" "$d/session-resources"
 chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack /src-a22-r3/session/owner.cpp -o /out-a22-r3/session-owner -lpam && strip /out-a22-r3/session-owner'
 cp "$sdk/out-a22-r3/session-owner" "$d/session-owner"
 chroot "$sdk" /out-a21-r6/lifetime-test
 echo 0 > "evidence/a2.2-r1/$a-native-r3.exit"
done
echo A22_R3_HELPERS_VERIFIED
