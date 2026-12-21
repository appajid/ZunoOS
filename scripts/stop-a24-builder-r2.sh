#!/bin/bash
set -euo pipefail
cd /mnt/zuno
python3 - <<'PY'
from pathlib import Path
import subprocess,json,hashlib
E=Path('evidence/a2.4-r2');assert not subprocess.check_output(['losetup','-a'],text=True).strip()
for a in ['arm64','amd64']:
 sdk=Path('/var/tmp/zuno-compiler.m4-'+a)
 dest=E/('frozen-sdk-'+a);dest.mkdir(exist_ok=False)
 for n in ['installer/src/main.rs','installer/Cargo.toml','installer/Cargo.lock','provisioning/main.cpp']:
  q=dest/n;q.parent.mkdir(exist_ok=True,parents=True);q.write_bytes((sdk/'src-a24-r2'/n).read_bytes())
 mounts=[p for p in subprocess.check_output(['findmnt','-rn','-o','TARGET'],text=True).splitlines() if p.startswith(str(sdk)+'/')]
 for p in sorted(mounts,key=len,reverse=True):subprocess.run(['umount',p],check=True)
(E/'compiler-cleanup.json').write_text(json.dumps({'loops_detached':True,'SDK_mounts_removed':True})+'\n')
PY
sync
mount -o remount,ro /
python3 - <<'PY'
from pathlib import Path
import subprocess,json
v=subprocess.check_output(['findmnt','-nr','-o','OPTIONS','/'],text=True).strip();assert 'ro' in v.split(',')
Path('evidence/a2.4-r2/compiler-shutdown-pre-runtime.json').write_text(json.dumps({'root_readonly':True})+'\n')
PY
sync
poweroff -f
