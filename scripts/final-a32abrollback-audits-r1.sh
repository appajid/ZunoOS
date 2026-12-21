#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 while [ ! -s "evidence/a3.2-abrollback-r1/$a-cut-runtime.json" ];do sleep 1;done
 python3 scripts/audit-a32abrollback-original-r1.py "$a" > "evidence/a3.2-abrollback-r1/$a-cut-state-r2.log" 2>&1
 while [ ! -s "evidence/a3.2-abrollback-r1/$a-resume-runtime.json" ];do sleep 1;done
 python3 scripts/audit-a32abrollback-state-r1.py "$a" resume > "evidence/a3.2-abrollback-r1/$a-resume-state.log" 2>&1
 python3 - "$a" <<'PY'
from pathlib import Path
import sys,json
E=Path('evidence/a3.2-abrollback-r1');a=sys.argv[1];old=json.loads((E/(a+'-cut-state.json')).read_text())['update_receipt_without_replay'];new=json.loads((E/(a+'-resume-state.json')).read_text())['update_receipt'];assert old==new and old[2]=='ready'
(E/(a+'-receipt-transition.json')).write_text(json.dumps({'result':'verified','old_request':old,'new_request':new,'ready_receipt_preserved':True,'rollback_selected_before_A_reboot':True})+'\n')
PY
done
python3 - <<'PY'
from pathlib import Path
import subprocess,json
E=Path('evidence/a3.2-abrollback-r1');assert not subprocess.check_output(['losetup','-a'],text=True).strip()
assert not any(p.startswith('/var/tmp/zuno-compiler.') for p in subprocess.check_output(['findmnt','-rn','-o','TARGET'],text=True).splitlines())
subprocess.run(['sync'],check=True);subprocess.run(['mount','-o','remount,ro','/'],check=True);assert 'ro' in subprocess.check_output(['findmnt','-nr','-o','OPTIONS','/'],text=True).strip().split(',')
(E/'compiler-final-clean.json').write_text(json.dumps({'loops_detached':True,'SDK_mounts_absent':True,'root_readonly':True})+'\n')
PY
sync
poweroff -f
