#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 for c in wrong-keys recovered;do
  python3 scripts/audit-a31-state-r1.py "$a" "$c" > "evidence/a3.1-r1/$a-$c-state.log" 2>&1
 done
 python3 scripts/audit-a31-damaged-r1.py "$a" > "evidence/a3.1-r1/$a-damaged-state.log" 2>&1
done
python3 - <<'PY'
from pathlib import Path
import subprocess,json
assert not subprocess.check_output(['losetup','-a'],text=True).strip()
env={}
for name,args in [('kernel',['uname','-r']),('cryptsetup',['cryptsetup','--version']),('e2fsck',['e2fsck','-V']),('losetup',['losetup','--version']),('python',['python3','--version'])]:
 p=subprocess.run(args,text=True,capture_output=True);assert p.returncode==0;env[name]=(p.stdout+p.stderr).strip()
Path('evidence/a3.1-r1/recovery-tool-environment.json').write_text(json.dumps(env,indent=2)+'\n')
assert not any(p.startswith('/var/tmp/zuno-compiler.') for p in subprocess.check_output(['findmnt','-rn','-o','TARGET'],text=True).splitlines())
subprocess.run(['sync'],check=True);subprocess.run(['mount','-o','remount,ro','/'],check=True)
v=subprocess.check_output(['findmnt','-nr','-o','OPTIONS','/'],text=True);assert 'ro' in v.strip().split(',')
Path('evidence/a3.1-r1/compiler-final-clean.json').write_text(json.dumps({'loops_detached':True,'SDK_mounts_absent':True,'root_readonly':True})+'\n')
PY
sync
poweroff -f
