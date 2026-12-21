#!/bin/bash
set -euo pipefail
E=evidence/m15.1-wallpaper-library-v1
python3 - <<'CHECK'
from pathlib import Path
import json
E=Path('evidence/m15.1-wallpaper-library-v1')
assert json.loads((E/'verified-results.json').read_text())['status']=='wallpaper library feature verified'
for a in ['arm64','amd64']:
 assert (E/f'{a}-audit.exit').read_text().strip()=='0'
CHECK
# All Linux audits are complete. Host readbacks continue independently; free the
# idle compiler VM without changing any target image or validation requirement.
python3 scripts/check-wallpaper-compiler-queues-v1.py
python3 - <<'PY'
from pathlib import Path
import subprocess,json
E=Path('evidence/m15.1-wallpaper-library-v1')
assert not list(Path('/sys/block').glob('dm-*')),'audit mapper still present'
assert len(Path('/proc/sysvipc/sem').read_text().splitlines())==1,'udev semaphore still present'
prefixes=('/var/tmp/zuno-compiler.m4-arm64/','/var/tmp/zuno-compiler.m4-amd64/')
mounts=[p for p in subprocess.check_output(['findmnt','-rn','-o','TARGET'],text=True).splitlines() if p.startswith(prefixes)]
for p in sorted(mounts,key=len,reverse=True):subprocess.run(['umount',p],check=True)
(E/'compiler-sdk-mount-cleanup.json').write_text(json.dumps({'unmounted':mounts,'no_test_mappers':True,'no_udev_semaphores':True},indent=2)+'\n')
PY
sync
mount -o remount,ro /
python3 - <<'PY'
from pathlib import Path
import subprocess,json
options=subprocess.check_output(['findmnt','-nr','-o','OPTIONS','/'],text=True).strip();assert 'ro' in options.split(',')
Path('evidence/m15.1-wallpaper-library-v1/compiler-shutdown.json').write_text(json.dumps({'root_remounted_read_only':True,'root_mount_options':options,'scope':'retained custom-init compiler VM only; target/USB unchanged'},indent=2)+'\n')
PY
sync
echo M14_COMPILER_ROOT_READ_ONLY_POWERING_OFF
poweroff -f
