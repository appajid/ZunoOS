#!/bin/bash
set -euo pipefail
cd /mnt/zuno
export A22_STOP_PHASE=${1:?phase required}
python3 - <<'PY'
from pathlib import Path
import subprocess,json,hashlib,os
E=Path('evidence/a2.2-r10')
assert not subprocess.check_output(['losetup','-a'],text=True).strip()
for a in ['arm64','amd64']:
 s=Path('/var/tmp/zuno-compiler.m4-'+a);dest=E/('frozen-sdk-'+a);dest.mkdir(exist_ok=True)
 manifest={}
 for rev in ['r1','r2','r3','r4','r5','r6','r7','r8','r9','r10','fixture-r1','fixture-r2','fixture-r5']:
  root=s/('src-a22-'+rev)
  if not root.exists():continue
  for p in root.rglob('*'):
   if p.is_file() and 'target' not in p.relative_to(root).parts:
    q=dest/rev/p.relative_to(root);q.parent.mkdir(parents=True,exist_ok=True);(q.write_bytes(p.read_bytes()) if not q.exists() else None);assert q.read_bytes()==p.read_bytes();manifest[str(q.relative_to(E))]=hashlib.sha256(q.read_bytes()).hexdigest()
 baseline=s/'src-runtime-m110'
 for name in ['Cargo.toml','Cargo.lock','src/main.rs','src/manifest.rs']:
  q=dest/'canonical-baseline'/name;q.parent.mkdir(parents=True,exist_ok=True)
  if not q.exists():q.write_bytes((baseline/name).read_bytes())
  assert q.read_bytes()==(baseline/name).read_bytes()
 native=Path('build/a22-native-r12-'+a)
 binaries={'zuno-settings':s/'out-a22-r7/zuno-settings','session-owner':s/'out-a22-r10/session-owner','session-resources':s/'out-a22-r10/session-resources','zuno-controls':s/'src-a22-r4/controls/target/release/zuno-controls','zuno-app-runtime':s/'src-a22-r9/desktop-runtime/target/release/zuno-desktop-runtime','desktop-shell.so':s/'out-weston-a22-r2/desktop-shell.so'}
 hashes={}
 for name,p in binaries.items():
  assert p.read_bytes()==(native/name).read_bytes();hashes[name]=hashlib.sha256(p.read_bytes()).hexdigest()
 baseline=s/'src-weston-m144-r3';patched=s/'src-weston-a22-r2';files={};changed=[]
 for p in baseline.rglob('*'):
  if p.is_file():
   n=str(p.relative_to(baseline));q=patched/n;assert q.is_file();files[n]=hashlib.sha256(q.read_bytes()).hexdigest()
   if p.read_bytes()!=q.read_bytes():changed.append(n)
 assert changed==['desktop-shell/shell.c'],changed
 (E/(a+'-compositor-sources.json')).write_text(json.dumps({'only_changed':changed,'all_source_files':files,'baseline_binary_reproduced_byte_identically':True},indent=2)+'\n')
 (E/(a+'-sdk-binaries.json')).write_text(json.dumps(hashes,indent=2)+'\n')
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
Path('evidence/a2.2-r10/compiler-shutdown-'+os.environ['A22_STOP_PHASE']+'.json').write_text(json.dumps({'root_readonly':True,'options':s},indent=2)+'\n')
PY
sync
poweroff -f
