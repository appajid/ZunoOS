#!/bin/bash
set -euo pipefail
cd /mnt/zuno
export A22_STOP_PHASE=${1:?phase required}
python3 - <<'PY'
from pathlib import Path
import subprocess,json,hashlib,os
E=Path('evidence/a2.2-r2')
assert not subprocess.check_output(['losetup','-a'],text=True).strip()
for a in ['arm64','amd64']:
 s=Path('/var/tmp/zuno-compiler.m4-'+a);dest=E/('frozen-sdk-'+a);dest.mkdir(exist_ok=True)
 manifest={}
 for rev in ['r1','r2','r3','r4','r5','r6','r7','fixture-r1']:
  root=s/('src-a22-'+rev)
  if not root.exists():continue
  for p in root.rglob('*'):
   if p.is_file() and 'target' not in p.relative_to(root).parts:
    q=dest/rev/p.relative_to(root);q.parent.mkdir(parents=True,exist_ok=True);(q.write_bytes(p.read_bytes()) if not q.exists() else None);assert q.read_bytes()==p.read_bytes();manifest[str(q.relative_to(E))]=hashlib.sha256(q.read_bytes()).hexdigest()
 (E/(a+'-sdk-sources.json')).write_text(json.dumps(manifest,indent=2)+'\n')
 mounts=[p for p in subprocess.check_output(['findmnt','-rn','-o','TARGET'],text=True).splitlines() if p.startswith(str(s)+'/')]
 for p in sorted(mounts,key=len,reverse=True):subprocess.run(['umount',p],check=True)
queues=[]
for p in sorted(Path('/sys/block').glob('loop*/queue/wbt_lat_usec')):
 assert p.read_text().strip()=='2000';queues.append(str(p))
(E/('compiler-cleanup-'+os.environ['A22_STOP_PHASE']+'.json')).write_text(json.dumps({'loops_detached':True,'SDK_mounts_removed':True,'loop_defaults_unchanged':queues},indent=2)+'\n')
PY
sync
mount -o remount,ro /
python3 - <<'PY'
from pathlib import Path
import subprocess,json,os
s=subprocess.check_output(['findmnt','-nr','-o','OPTIONS','/'],text=True).strip();assert 'ro' in s.split(',')
Path('evidence/a2.2-r2/compiler-shutdown-'+os.environ['A22_STOP_PHASE']+'.json').write_text(json.dumps({'root_readonly':True,'options':s},indent=2)+'\n')
PY
sync
poweroff -f
