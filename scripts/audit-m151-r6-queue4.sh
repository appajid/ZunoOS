#!/bin/bash
set -euo pipefail
E=evidence/m15.1-r6
for a in arm64 amd64;do
 until [ -f "$E/$a-runtime-r3.exit" ];do sleep 5;done
 [ "$(cat "$E/$a-runtime-r3.exit")" = 0 ]
done
for a in arm64 amd64;do
 for c in user recovery update badboot signature-rejected normal-plain normal-flag normal-gallery-supported;do
  if [ "$a" = amd64 ];then case "$c" in update|badboot|signature-rejected) c=$c-r2;;esac;fi
  if sh scripts/audit-m151-r6-disk-pointer2.sh "$a" "$c" > "$E/$a-$c-audit.log" 2>&1 && python3 scripts/audit-m151-r6-gpt.py "$a" "$c" >> "$E/$a-$c-audit.log" 2>&1 && python3 scripts/audit-m151-r6-slots-pointer2.py "$a" "$c" >> "$E/$a-$c-audit.log" 2>&1;then echo 0 > "$E/$a-$c-audit.exit";else echo $? > "$E/$a-$c-audit.exit";exit 1;fi
 done
 if bash scripts/audit-m151-r6-payload.sh "$a" > "$E/$a-payload-audit.log" 2>&1;then echo 0 > "$E/$a-payload-audit.exit";else echo $? > "$E/$a-payload-audit.exit";exit 1;fi
done
bash scripts/audit-m151-r6-grub-pointer2.sh
python3 scripts/audit-m151-r6-native-elf.py > "$E/native-elf-audit.log" 2>&1
python3 - <<'PY'
from pathlib import Path
import hashlib,json
E=Path('evidence/m15.1-r6');r={}
for a in ['arm64','amd64']:
 sdk=Path('/var/tmp/zuno-compiler.m4-'+a)/'src-m142-update-r4'
 for n in ['src/main.rs','Cargo.toml','Cargo.lock','.cargo/config.toml']:
  p=sdk/n;q=Path('updates-m142-r4')/n;assert p.read_bytes()==q.read_bytes();r[a+'/'+n]=hashlib.sha256(p.read_bytes()).hexdigest()
 b=sdk/'target/release/zuno-update';assert b.read_bytes()==Path(f'build/m151-r6-{a}/zuno-update').read_bytes()
 probe=Path('/var/tmp/zuno-compiler.m4-'+a)/'src-m143-r3'
 assert (probe/'runtime-probe-r2.rs').read_bytes()==Path('tests/m143/runtime-probe-r3.rs').read_bytes()
 assert (probe/'runtime-probe').read_bytes()==Path(f'build/m151-r6-{a}/tools/runtime-probe').read_bytes()
 owner=Path('/var/tmp/zuno-compiler.m4-'+a)
 assert (owner/'src-m146-r4/notify-owner-r4.cpp').read_bytes()==Path('tests/m146/notify-owner-r4.cpp').read_bytes()
 assert (owner/'out-m146-r4/notify-owner').read_bytes()==Path(f'build/m151-r6-{a}/tools/notify-owner').read_bytes()
 assert (owner/'src-m151-input-module-r6/module/keyboard.cpp').read_bytes()==Path('compositor/input/keyboard.cpp').read_bytes()
 kb=(owner/'out-m151-input-module-r6/keyboard.so').read_bytes();assert hashlib.sha256(kb).hexdigest()==json.loads(Path(f'evidence/m15.1-r6/{a}-input-module.json').read_text())['sha256']
 r[a+'/input-module-source']=hashlib.sha256(Path('compositor/input/keyboard.cpp').read_bytes()).hexdigest()
 r[a+'/owner-client.cpp']=hashlib.sha256(Path('tests/m146/notify-owner-r4.cpp').read_bytes()).hexdigest()
 module=Path('/var/tmp/zuno-compiler.m4-'+a)/'out-m144-r3/desktop-shell.so'
 assert module.read_bytes()==Path(f'build/m151-r6-{a}/desktop-shell.so').read_bytes()
 provenance=json.loads(Path(f'evidence/m14.4-r3/{a}-module-provenance.json').read_text())
 source=Path('/var/tmp/zuno-compiler.m4-'+a)/'src-weston-m144-r3'
 original=Path('/var/tmp/zuno-compiler.m4-'+a)/'src-weston-m110'
 for name,record in provenance['files'].items():
  assert hashlib.sha256((source/name).read_bytes()).hexdigest()==record['patched_sha256']
  assert hashlib.sha256((original/name).read_bytes()).hexdigest()==record['original_sha256']
  r[a+'/compositor/'+name]=record['patched_sha256']
 for name in ['shell.c','shell.h']:assert (source/'desktop-shell'/name).read_bytes()==Path('evidence/m14.4-r3',a+'-'+name).read_bytes()

 # M1410 production exceptions and external boundary probe, compiled in this ABI SDK.
 rev='r9'
 native=Path('/var/tmp/zuno-compiler.m4-'+a)/('src-m151-preflight-'+rev)
 for directory in ['hardware-native','controls']:
  current=Path(directory);compiled=native if directory=='hardware-native' else Path('/var/tmp/zuno-compiler.m4-'+a)/'src-m151-preflight-r8'
  for p in current.rglob('*'):
   if p.is_file() and 'target' not in p.parts:
    rel=p.relative_to(current);assert (compiled/directory/rel).read_bytes()==p.read_bytes(),str(p)
    r[a+'/m148/'+str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
 assert (Path('/var/tmp/zuno-compiler.m4-'+a)/'src-m151-preflight-r8/controls/target/release/zuno-controls').read_bytes()==Path(f'build/m151-r6-{a}/zuno-controls').read_bytes()
 assert (native.parent/('out-m151-preflight-'+rev+'/zuno-settings')).read_bytes()==Path(f'build/m151-r6-{a}/zuno-settings').read_bytes()
 probe=native.parent/('out-m151-preflight-'+rev)
 assert (native/'tests/controls-probe.cpp').read_bytes()==Path('tests/m1410/controls-probe.cpp').read_bytes()
 assert (native/'tests/system.cpp').read_bytes()==Path('tests/m151/system.cpp').read_bytes()
 assert (native/'tests/skin.cpp').read_bytes()==Path('tests/m151-final-r6/skin.cpp').read_bytes()
 assert (native/'tests/report.cpp').read_bytes()==Path('tests/m1410/report.cpp').read_bytes()
 assert (native.parent/'out-m151-final-unit-r6/pending.cpp').read_bytes()==Path('tests/m1410/pending.cpp').read_bytes()
 assert (native.parent/'out-m151-final-unit-r6/write-failure.cpp').read_bytes()==Path('tests/m1410/write-failure.cpp').read_bytes()
 assert (probe/'controls-probe').read_bytes()==Path(f'build/m151-r6-{a}/tools/controls-probe').read_bytes()

(E/'compiled-source-provenance.json').write_text(json.dumps({'result':'verified','files':r},indent=2)+'\n')
PY
echo 0 > "$E/all-audits.exit"
echo M142_ALL_AUDITS_PASS
