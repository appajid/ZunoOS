#!/bin/bash
set -euo pipefail
E=evidence/m14.7-r1
for a in arm64 amd64;do
 until [ -f "$E/$a-runtime.exit" ];do sleep 5;done
 [ "$(cat "$E/$a-runtime.exit")" = 0 ]
done
for a in arm64 amd64;do
 for c in user recovery update badboot signature-rejected normal-plain normal-flag;do
  if sh scripts/audit-m147-r2-disk.sh "$a" "$c" > "$E/$a-$c-audit.log" 2>&1 && python3 scripts/audit-m147-r2-gpt.py "$a" "$c" >> "$E/$a-$c-audit.log" 2>&1 && python3 scripts/audit-m147-r2-slots.py "$a" "$c" >> "$E/$a-$c-audit.log" 2>&1;then echo 0 > "$E/$a-$c-audit.exit";else echo $? > "$E/$a-$c-audit.exit";exit 1;fi
 done
 if bash scripts/audit-m147-r2-payload.sh "$a" > "$E/$a-payload-audit.log" 2>&1;then echo 0 > "$E/$a-payload-audit.exit";else echo $? > "$E/$a-payload-audit.exit";exit 1;fi
done
bash scripts/audit-m147-r2-grub.sh
python3 scripts/audit-m147-r2-native-elf.py > "$E/native-elf-audit.log" 2>&1
python3 - <<'PY'
from pathlib import Path
import hashlib,json
E=Path('evidence/m14.7-r1');r={}
for a in ['arm64','amd64']:
 sdk=Path('/var/tmp/zuno-compiler.m4-'+a)/'src-m142-update-r4'
 for n in ['src/main.rs','Cargo.toml','Cargo.lock','.cargo/config.toml']:
  p=sdk/n;q=Path('updates-m142-r4')/n;assert p.read_bytes()==q.read_bytes();r[a+'/'+n]=hashlib.sha256(p.read_bytes()).hexdigest()
 b=sdk/'target/release/zuno-update';assert b.read_bytes()==Path(f'build/m147-r2-{a}/zuno-update').read_bytes()
 probe=Path('/var/tmp/zuno-compiler.m4-'+a)/'src-m143-r3'
 assert (probe/'runtime-probe-r2.rs').read_bytes()==Path('tests/m143/runtime-probe-r3.rs').read_bytes()
 assert (probe/'runtime-probe').read_bytes()==Path(f'build/m147-r2-{a}/tools/runtime-probe').read_bytes()
 owner=Path('/var/tmp/zuno-compiler.m4-'+a)
 assert (owner/'src-m146-r4/notify-owner-r4.cpp').read_bytes()==Path('tests/m146/notify-owner-r4.cpp').read_bytes()
 assert (owner/'out-m146-r4/notify-owner').read_bytes()==Path(f'build/m147-r2-{a}/tools/notify-owner').read_bytes()
 r[a+'/owner-client.cpp']=hashlib.sha256(Path('tests/m146/notify-owner-r4.cpp').read_bytes()).hexdigest()
 module=Path('/var/tmp/zuno-compiler.m4-'+a)/'out-m144-r3/desktop-shell.so'
 assert module.read_bytes()==Path(f'build/m147-r2-{a}/desktop-shell.so').read_bytes()
 provenance=json.loads(Path(f'evidence/m14.4-r3/{a}-module-provenance.json').read_text())
 source=Path('/var/tmp/zuno-compiler.m4-'+a)/'src-weston-m144-r3'
 original=Path('/var/tmp/zuno-compiler.m4-'+a)/'src-weston-m110'
 for name,record in provenance['files'].items():
  assert hashlib.sha256((source/name).read_bytes()).hexdigest()==record['patched_sha256']
  assert hashlib.sha256((original/name).read_bytes()).hexdigest()==record['original_sha256']
  r[a+'/compositor/'+name]=record['patched_sha256']
 for name in ['shell.c','shell.h']:assert (source/'desktop-shell'/name).read_bytes()==Path('evidence/m14.4-r3',a+'-'+name).read_bytes()

(E/'compiled-source-provenance.json').write_text(json.dumps({'result':'verified','files':r},indent=2)+'\n')
PY
echo 0 > "$E/all-audits.exit"
echo M142_ALL_AUDITS_PASS
