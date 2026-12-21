#!/bin/bash
set -euo pipefail
E=evidence/m14.2-r4
for a in arm64 amd64;do
 until [ -f "$E/$a-runtime.exit" ];do sleep 5;done
 [ "$(cat "$E/$a-runtime.exit")" = 0 ]
done
for a in arm64 amd64;do
 for c in user recovery update badboot module-reload signature-rejected stalled-update interrupted-update;do
  if sh scripts/audit-m142-r4-disk.sh "$a" "$c" > "$E/$a-$c-audit.log" 2>&1 && python3 scripts/audit-m142-r4-gpt.py "$a" "$c" >> "$E/$a-$c-audit.log" 2>&1 && python3 scripts/audit-m142-r4-slots.py "$a" "$c" >> "$E/$a-$c-audit.log" 2>&1;then echo 0 > "$E/$a-$c-audit.exit";else echo $? > "$E/$a-$c-audit.exit";exit 1;fi
 done
 if bash scripts/audit-m142-r4-payload.sh "$a" > "$E/$a-payload-audit.log" 2>&1;then echo 0 > "$E/$a-payload-audit.exit";else echo $? > "$E/$a-payload-audit.exit";exit 1;fi
done
bash scripts/audit-m142-r4-grub.sh
python3 scripts/audit-m142-r4-native-elf.py > "$E/native-elf-audit.log" 2>&1
python3 - <<'PY'
from pathlib import Path
import hashlib,json
E=Path('evidence/m14.2-r4');r={}
for a in ['arm64','amd64']:
 sdk=Path('/var/tmp/zuno-compiler.m4-'+a)/'src-m142-update-r4'
 for n in ['src/main.rs','Cargo.toml','Cargo.lock','.cargo/config.toml']:
  p=sdk/n;q=Path('updates-m142-r4')/n;assert p.read_bytes()==q.read_bytes();r[a+'/'+n]=hashlib.sha256(p.read_bytes()).hexdigest()
 b=sdk/'target/release/zuno-update';assert b.read_bytes()==Path(f'build/m142-r4-{a}/zuno-update').read_bytes()
(E/'compiled-source-provenance.json').write_text(json.dumps({'result':'verified','files':r},indent=2)+'\n')
PY
echo 0 > "$E/all-audits.exit"
echo M142_ALL_AUDITS_PASS
