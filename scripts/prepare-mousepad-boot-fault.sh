#!/bin/bash
# Called only by the offline QEMU fixture builder. vdb is a throwaway child disk.
set -euo pipefail
mountpoint -q /proc || mount -t proc proc /proc
mountpoint -q /sys || mount -t sysfs sysfs /sys
test "$(blkid -s LABEL -o value /dev/vdb3)" = ZUNOBOOT
mkdir -p /mnt/trialboot
mount -t ext2 /dev/vdb3 /mnt/trialboot
trap 'umount /mnt/trialboot' EXIT
cd /mnt/trialboot/grub
env_before=$(sha256sum grubenv)
flags=$(grub-editenv grubenv list)
for value in 'ORDER=B A' B_OK=1 B_TRY=0 A_OK=1 A_TRY=0; do grep -Fx "$value" <<<"$flags"; done
python3 - <<'PY2'
from pathlib import Path
p=Path('grub.cfg')
s=p.read_bytes()
branch=b'  set rootpart=5\n'
params=b' ro rootfstype='
assert s.count(branch)==s.count(params)==1 and b'zuno_test_fault' not in s
p.write_bytes(s.replace(branch,branch+b'  set zuno_test_fault=systemd.mask=zuno-session.service\n')
               .replace(params,b' $zuno_test_fault'+params))
PY2
echo "$env_before" | sha256sum -c -
sha256sum grub.cfg grubenv
cd /
sync
