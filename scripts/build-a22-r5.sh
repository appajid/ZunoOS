#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 [ ! -e "$sdk/src-a22-r5" ];mkdir "$sdk/src-a22-r5" "$sdk/out-a22-r5"
 cp -a hardware-native auth/session controls app-runtime "$sdk/src-a22-r5/"
 python3 - "$sdk" <<'PY'
import sys
from pathlib import Path
s=Path(sys.argv[1]);before=s/'src-a22-r4';after=s/'src-a22-r5'
for p in before.rglob('*'):
 if p.is_file() and 'target' not in p.relative_to(before).parts and str(p.relative_to(before))!='hardware-native/session.cpp':assert p.read_bytes()==(after/p.relative_to(before)).read_bytes(),str(p)
PY
 chroot "$sdk" sh /src-a22-r5/hardware-native/build.sh /src-a22-r5/hardware-native /out-a22-r5
 d=build/a22-native-r5-$a;mkdir "$d"
 cp "$sdk/out-a22-r5/zuno-settings" "$d/zuno-settings"
 for n in session-owner session-resources zuno-controls zuno-app-runtime;do cp build/a22-native-r4-$a/$n "$d/$n";cmp build/a22-native-r4-$a/$n "$d/$n";done
 chroot "$sdk" /out-a21-r6/lifetime-test
 echo 0 > "evidence/a2.2-r2/$a-native-r5.exit"
done
echo A22_R5_NATIVE_PASS
