#!/bin/bash
set -euo pipefail
cd /mnt/zuno
E=evidence/a2.3-r1
for a in arm64 amd64;do
 for case in installed normal diagnostic;do
  set +e
  bash scripts/audit-a23-disk-r1.sh "$a" "$case" > "$E/$a-$case-disk-audit.log" 2>&1
  r=$?
  set -e
  echo "$r" > "$E/$a-$case-disk-audit.exit"
  [ "$r" = 0 ]
 done
done
python3 - <<'PY'
from pathlib import Path
import subprocess,json
E=Path('evidence/a2.3-r1')
assert not subprocess.check_output(['losetup','-a'],text=True).strip()
mounts=subprocess.check_output(['findmnt','-rn','-o','TARGET'],text=True).splitlines()
assert not any(p.startswith('/var/tmp/zuno-compiler.') for p in mounts)
(E/'compiler-cleanup.json').write_text(json.dumps({'loops_detached':True,'no_SDK_mounts':True})+'\n')
PY
sync
mount -o remount,ro /
python3 - <<'PY'
from pathlib import Path
import subprocess,json
v=subprocess.check_output(['findmnt','-nr','-o','OPTIONS','/'],text=True).strip();assert 'ro' in v.split(',')
Path('evidence/a2.3-r1/compiler-shutdown.json').write_text(json.dumps({'root_readonly':True,'options':v})+'\n')
PY
sync
poweroff -f
