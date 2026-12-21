#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64; do
 while [ ! -s "evidence/a3.2-crypt-r1/$a-cold-runtime.json" ]; do sleep 1; done

 for failed in keyfail headerfail; do
  python3 scripts/audit-a32crypt-failures-r1.py "$a" "$failed" > "evidence/a3.2-crypt-r1/$a-$failed-audit.log" 2>&1
 done
 for c in installed normal; do
  python3 scripts/audit-a32crypt-state-r1.py "$a" "$c" > "evidence/a3.2-crypt-r1/$a-$c-state.log" 2>&1
 done
done
python3 - <<'PY'
from pathlib import Path
import subprocess,json
E=Path('evidence/a3.2-crypt-r1');assert not subprocess.check_output(['losetup','-a'],text=True).strip()
assert not any(p.startswith('/var/tmp/zuno-compiler.') for p in subprocess.check_output(['findmnt','-rn','-o','TARGET'],text=True).splitlines())
subprocess.run(['sync'],check=True);subprocess.run(['mount','-o','remount,ro','/'],check=True)
v=subprocess.check_output(['findmnt','-nr','-o','OPTIONS','/'],text=True);assert 'ro' in v.strip().split(',')
(E/'compiler-final-clean.json').write_text(json.dumps({'loops_detached':True,'SDK_mounts_absent':True,'root_readonly':True})+'\n')
PY
sync
poweroff -f
