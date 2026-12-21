#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 for c in installed normal;do
  python3 scripts/audit-a24-state-r3.py "$a" "$c" > "evidence/a2.4-r3/$a-$c-state.log" 2>&1
 done
done
python3 - <<'PY'
from pathlib import Path
import subprocess,json
assert not subprocess.check_output(['losetup','-a'],text=True).strip()
assert not any(p.startswith('/var/tmp/zuno-compiler.') for p in subprocess.check_output(['findmnt','-rn','-o','TARGET'],text=True).splitlines())
subprocess.run(['sync'],check=True);subprocess.run(['mount','-o','remount,ro','/'],check=True)
v=subprocess.check_output(['findmnt','-nr','-o','OPTIONS','/'],text=True);assert 'ro' in v.strip().split(',')
Path('evidence/a2.4-r3/compiler-final-clean.json').write_text(json.dumps({'loops_detached':True,'SDK_mounts_absent':True,'root_readonly':True})+'\n')
PY
sync
poweroff -f
