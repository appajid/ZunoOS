#!/bin/bash
set -euo pipefail
cd /mnt/zuno
python3 scripts/audit-c1-components-r1.py > evidence/c1-r1/component-audit.log 2>&1
for a in arm64 amd64;do
 end=$((SECONDS+14400))
 while [ ! -f "evidence/c1-r1/$a-updates-runtime.json" ];do [ "$SECONDS" -lt "$end" ];sleep 1;done
 python3 scripts/audit-c1-state-r1.py "$a" trust
 echo C1_FINAL_STATE_PASS "$a"
done
python3 - <<'PY'
from pathlib import Path
import subprocess,json
E=Path('evidence/c1-r1');assert not subprocess.check_output(['losetup','-a'],text=True).strip()
assert not any(p.startswith('/var/tmp/zuno-compiler.') for p in subprocess.check_output(['findmnt','-rn','-o','TARGET'],text=True).splitlines())
subprocess.run(['sync'],check=True);subprocess.run(['mount','-o','remount,ro','/'],check=True);assert 'ro' in subprocess.check_output(['findmnt','-nr','-o','OPTIONS','/'],text=True).strip().split(',')
(E/'compiler-final-clean.json').write_text(json.dumps({'result':'verified before shutdown','loops_detached':True,'SDK_mounts_absent':True,'root_readonly':True},indent=2)+'\n')
PY
sync
poweroff -f
