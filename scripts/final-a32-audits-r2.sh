#!/bin/bash
set -euo pipefail
cd /mnt/zuno
test "$#" -ge 1
for a in "$@"; do
 case "$a" in arm64|amd64) ;; *) exit 2 ;; esac
 for c in installed normal; do
  python3 scripts/audit-a32-state-r2.py "$a" "$c" > "evidence/a3.2-r2/$a-$c-state-final.log" 2>&1
 done
done
python3 - <<'PY'
from pathlib import Path
import subprocess,json
E=Path('evidence/a3.2-r2');assert not subprocess.check_output(['losetup','-a'],text=True).strip()
assert not any(p.startswith('/var/tmp/zuno-compiler.') for p in subprocess.check_output(['findmnt','-rn','-o','TARGET'],text=True).splitlines())
subprocess.run(['sync'],check=True);subprocess.run(['mount','-o','remount,ro','/'],check=True)
v=subprocess.check_output(['findmnt','-nr','-o','OPTIONS','/'],text=True);assert 'ro' in v.strip().split(',')
p=subprocess.run(['e2fsck','-fn','/dev/vda1'],text=True,capture_output=True);(E/'compiler-root-fsck.txt').write_text(p.stdout+p.stderr);assert p.returncode==0
(E/'compiler-final-clean.json').write_text(json.dumps({'loops_detached':True,'SDK_mounts_absent':True,'root_readonly':True,'root_readonly_e2fsck_exit':p.returncode,'root_check_limit':'filesystem mounted read-only; not a stopped offline filesystem check'},indent=2)+'\n')
PY
sync
poweroff -f
