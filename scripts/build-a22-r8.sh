#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 [ ! -e "$sdk/src-a22-r8" ];mkdir "$sdk/src-a22-r8"
 cp -a hardware-native auth/session controls app-runtime "$sdk/src-a22-r8/"
 python3 - "$sdk" <<'PY'
import sys
from pathlib import Path
s=Path(sys.argv[1]);before=s/'src-a22-r7';after=s/'src-a22-r8'
for p in before.rglob('*'):
 if p.is_file() and 'target' not in p.relative_to(before).parts and str(p.relative_to(before))!='app-runtime/src/main.rs':assert p.read_bytes()==(after/p.relative_to(before)).read_bytes(),str(p)
PY
 chroot "$sdk" sh -c 'cd /src-a22-r8/app-runtime && cargo test --offline --locked && cargo build --offline --release --locked'
 d=build/a22-native-r8-$a;mkdir "$d"
 cp "$sdk/src-a22-r8/app-runtime/target/release/zuno-app-runtime" "$d/zuno-app-runtime"
 for n in zuno-settings session-owner session-resources zuno-controls;do cp build/a22-native-r7-$a/$n "$d/$n";cmp build/a22-native-r7-$a/$n "$d/$n";done
 echo 0 > "evidence/a2.2-r3/$a-native.exit"
done
echo A22_R8_NATIVE_PASS
