#!/bin/bash
set -euo pipefail
cd /mnt/zuno
python3 - <<'SNAPSHOT'
from pathlib import Path
import subprocess
E=Path('evidence/a2.1-r4')
for a in ['arm64','amd64']:
 sdk=Path('/var/tmp/zuno-compiler.m4-'+a)
 control=Path('build/a21-r6-'+a)/'negative-control';control.mkdir(exist_ok=True)
 existing=control/'lifetime-before';payload=(sdk/'out-a21-r6/lifetime-before').read_bytes()
 if existing.exists():assert existing.read_bytes()==payload
 else:existing.write_bytes(payload)
 (control/'lifetime-before').chmod(0o555)
 (E/f'{a}-SDK-binaries.sha256').write_bytes(subprocess.check_output(['sha256sum',*[str(p) for p in sorted((sdk/'out-a21-r6').iterdir())]]))
 for n in [1,2,3,4,5,6]:
  source=sdk/f'src-a21-r{n}'
  if not source.exists():continue
  dest=E/f'frozen-sdk-{a}-r{n}';dest.mkdir(exist_ok=True)
  for q in source.rglob('*'):
   assert not q.is_symlink()
   p=dest/q.relative_to(source)
   if q.is_dir():p.mkdir(exist_ok=True)
   elif p.exists():assert p.read_bytes()==q.read_bytes(),p
   else:p.write_bytes(q.read_bytes())
SNAPSHOT
python3 - <<'PY'
from pathlib import Path
import subprocess,json
assert not subprocess.check_output(['losetup','-a'],text=True).strip()
assert not list(Path('/sys/block').glob('dm-*'))
prefixes=('/var/tmp/zuno-compiler.m4-arm64/','/var/tmp/zuno-compiler.m4-amd64/')
mounts=[p for p in subprocess.check_output(['findmnt','-rn','-o','TARGET'],text=True).splitlines() if p.startswith(prefixes)]
for p in sorted(mounts,key=len,reverse=True):subprocess.run(['umount',p],check=True)
queues={str(p):p.read_text().strip() for p in Path('/sys/block').glob('loop*/queue/wbt_lat_usec')};assert all(v=='2000' for v in queues.values())
Path('evidence/a2.1-r4/compiler-cleanup-final.json').write_text(json.dumps({'result':'verified','SDK_unmounted':mounts,'no_loops_or_mappers':True,'queue_defaults':queues},indent=2)+'\n')
PY
sync
mount -o remount,ro /
python3 - <<'PY'
from pathlib import Path
import subprocess,json
options=subprocess.check_output(['findmnt','-nr','-o','OPTIONS','/'],text=True).strip();assert 'ro' in options.split(',')
Path('evidence/a2.1-r4/compiler-shutdown-final.json').write_text(json.dumps({'root_readonly':True,'options':options,'scope':'compiler only; startup console pilot recovered by ext4 journal replay, no target root change'},indent=2)+'\n')
PY
sync
echo A21_COMPILER_ROOT_RO
poweroff -f
