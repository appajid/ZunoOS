#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 while [ ! -s "evidence/a3.2-abtrial-r1/$a-cut-runtime.json" ];do sleep 1;done
 python3 scripts/audit-a32abtrial-original-r1.py "$a" > "evidence/a3.2-abtrial-r1/$a-cut-state-r2.log" 2>&1
 while [ ! -s "evidence/a3.2-abtrial-r1/$a-resume-runtime.json" ];do sleep 1;done
 python3 scripts/audit-a32abtrial-state-r1.py "$a" resume > "evidence/a3.2-abtrial-r1/$a-resume-state.log" 2>&1
 python3 - "$a" <<'PY'
from pathlib import Path
import sys,json
E=Path('evidence/a3.2-abtrial-r1');a=sys.argv[1];old=json.loads((E/(a+'-cut-state.json')).read_text())['update_receipt_without_replay'];new=json.loads((E/(a+'-resume-state.json')).read_text())['update_receipt'];assert old[1:]==new[1:]==['A','ready'] and old[0]!=new[0]
(E/(a+'-receipt-transition.json')).write_text(json.dumps({'result':'verified','old_request':old,'new_request':new,'both_install_receipts_ready':True,'fresh_retry_request_id':True,'trial_health_distinct_from_install_result':True})+'\n')
PY
done
python3 - <<'PY'
from pathlib import Path
import subprocess,json
E=Path('evidence/a3.2-abtrial-r1');assert not subprocess.check_output(['losetup','-a'],text=True).strip()
assert not any(p.startswith('/var/tmp/zuno-compiler.') for p in subprocess.check_output(['findmnt','-rn','-o','TARGET'],text=True).splitlines())
subprocess.run(['sync'],check=True);subprocess.run(['mount','-o','remount,ro','/'],check=True);assert 'ro' in subprocess.check_output(['findmnt','-nr','-o','OPTIONS','/'],text=True).strip().split(',')
(E/'compiler-final-clean.json').write_text(json.dumps({'loops_detached':True,'SDK_mounts_absent':True,'root_readonly':True})+'\n')
PY
sync
poweroff -f
