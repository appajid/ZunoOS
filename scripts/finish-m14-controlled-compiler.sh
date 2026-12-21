#!/bin/bash
set -euo pipefail
E=evidence/m14.1-final
for a in arm64 amd64;do
 EP=evidence/m14.1-r5;[ "$a" != amd64 ]||EP=evidence/m14.1-r6
 for c in user recovery update badboot module-reload signature-rejected;do
  [ "$(cat $EP/$a-$c-audit.exit)" = 0 ]
  [ "$(cat $EP/$a-$c-grub-audit.exit)" = 0 ]
 done
 [ "$(cat evidence/m14.1-r5/$a-payload-audit.exit)" = 0 ]
done
python3 scripts/m14-r5-compiler-queues.py
python3 - <<'PY'
from pathlib import Path
import subprocess,json
E=Path('evidence/m14.1-final')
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
Path('evidence/m14.1-final/compiler-shutdown.json').write_text(json.dumps({'root_remounted_read_only':True,'root_mount_options':options,'scope':'retained custom-init compiler VM only; target/USB unchanged'},indent=2)+'\n')
PY
sync
echo M14_COMPILER_ROOT_READ_ONLY_POWERING_OFF
poweroff -f
