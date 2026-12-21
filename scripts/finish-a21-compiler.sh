#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 for n in 1 2 3 4;do
  src=/var/tmp/zuno-compiler.m4-$a/src-a21-r$n
  if [ -d "$src" ];then
   dst=evidence/a2.1-r2/frozen-sdk-$a-r$n
   [ ! -e "$dst" ];cp -a "$src" "$dst"
  fi
 done
done
python3 - <<'PY'
from pathlib import Path
import subprocess,json
assert not subprocess.check_output(['losetup','-a'],text=True).strip()
assert not list(Path('/sys/block').glob('dm-*'))
prefixes=('/var/tmp/zuno-compiler.m4-arm64/','/var/tmp/zuno-compiler.m4-amd64/')
mounts=[p for p in subprocess.check_output(['findmnt','-rn','-o','TARGET'],text=True).splitlines() if p.startswith(prefixes)]
for p in sorted(mounts,key=len,reverse=True):subprocess.run(['umount',p],check=True)
queues={str(p):p.read_text().strip() for p in Path('/sys/block').glob('loop*/queue/wbt_lat_usec')};assert all(v=='2000' for v in queues.values())
Path('evidence/a2.1-r2/compiler-cleanup-r4.json').write_text(json.dumps({'result':'verified','SDK_unmounted':mounts,'no_loops_or_mappers':True,'queue_defaults':queues},indent=2)+'\n')
PY
sync
mount -o remount,ro /
python3 - <<'PY'
from pathlib import Path
import subprocess,json
options=subprocess.check_output(['findmnt','-nr','-o','OPTIONS','/'],text=True).strip();assert 'ro' in options.split(',')
Path('evidence/a2.1-r2/compiler-shutdown-r4.json').write_text(json.dumps({'root_readonly':True,'options':options,'scope':'compiler only; startup console pilot recovered by ext4 journal replay, no target root change'},indent=2)+'\n')
PY
sync
echo A21_COMPILER_ROOT_RO
poweroff -f
