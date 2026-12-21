#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 [ ! -e "$sdk/src-a22-r9" ];mkdir "$sdk/src-a22-r9" "$sdk/out-a22-r9"
 cp -a hardware-native auth/session controls desktop-runtime "$sdk/src-a22-r9/"
 python3 - "$a" "$sdk" <<'PY'
import sys,json,hashlib
from pathlib import Path
arch=sys.argv[1];sdk=Path(sys.argv[2]);E=Path('evidence/a2.2-r4');baseline=sdk/'src-runtime-m110'
assert (baseline/'src/main.rs').read_bytes()==Path('evidence/a2.2-r3/desktop-runtime-before-a22.rs').read_bytes()
for n in ['Cargo.toml','Cargo.lock','src/manifest.rs']:assert (baseline/n).read_bytes()==Path('desktop-runtime',n).read_bytes()
old=sdk/'src-a22-r7';current=sdk/'src-a22-r9'
for name in ['hardware-native','controls']:
 for p in (old/name).rglob('*'):
  if p.is_file() and 'target' not in p.relative_to(old/name).parts:assert p.read_bytes()==(current/name/p.relative_to(old/name)).read_bytes()
for n in ['owner.cpp','lifetime.hpp']:assert (old/'session'/n).read_bytes()==(current/'session'/n).read_bytes()
original=json.loads(Path('evidence/a2.2-r2',arch+'-root-audit.json').read_text())['before']['usr/bin/zuno-app-runtime']['sha256']
p=baseline/'target/release/zuno-desktop-runtime';h=hashlib.sha256(p.read_bytes()).hexdigest();assert h==original
(E/(arch+'-canonical-baseline.json')).write_text(json.dumps({'result':'verified','retained_SDK':str(baseline),'original_slot_binary_sha256':h,'source_before_matches_canonical':True,'legacy_app_runtime_restored':Path('app-runtime/src/main.rs').read_bytes()==Path('evidence/a2.2-r1/source-before/app-main.rs').read_bytes()},indent=2)+'\n')
PY
 chroot "$sdk" sh -c 'cd /src-a22-r9/desktop-runtime && cargo test --offline --locked && cargo build --offline --release --locked'
 chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack /src-a22-r9/session/resources.cpp -o /out-a22-r9/session-resources && strip /out-a22-r9/session-resources'
 d=build/a22-native-r9-$a;mkdir "$d"
 cp "$sdk/src-a22-r9/desktop-runtime/target/release/zuno-desktop-runtime" "$d/zuno-app-runtime"
 cp "$sdk/out-a22-r9/session-resources" "$d/session-resources"
 for n in zuno-settings session-owner zuno-controls;do cp build/a22-native-r7-$a/$n "$d/$n";cmp build/a22-native-r7-$a/$n "$d/$n";done
 echo 0 > "evidence/a2.2-r4/$a-native.exit"
done
echo A22_R9_NATIVE_PASS
