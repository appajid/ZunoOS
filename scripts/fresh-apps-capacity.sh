#!/bin/bash
# Used in the disposable Linux helper VM on the private second virtual disk.
set -euo pipefail
dev=/dev/vdb
part=/dev/vdb6
[[ $(cat /sys/block/vdb/serial) = zuno-app-copy ]]
[[ $(blockdev --getro "$dev") = 0 ]]
[[ $(blockdev --getsize64 "$part") = 536870912 ]]
[[ $(blockdev --getsize64 "$dev") = $(((2756+6144)*1024*1024)) ]]
[[ $(blkid -s PARTLABEL -o value "$part") = ZUNOSTATE ]]
sfdisk --json "$dev" >/tmp/table-before
sfdisk --relocate gpt-bak-std "$dev"
printf ',+\n' | sfdisk --no-reread -N 6 "$dev"
partx -u "$dev"
sfdisk --json "$dev" >/tmp/table-after
python3 - <<'PY'
import json
from pathlib import Path
def table(name):return json.loads(Path('/tmp/table-'+name).read_bytes())['partitiontable']
a,b=table('before'),table('after')
assert a['id']==b['id'] and a['label']==b['label']=='gpt' and a['sectorsize']==b['sectorsize']==512
x,y=a['partitions'],b['partitions']
assert len(x)==len(y)==6 and x[:5]==y[:5]
assert {k:v for k,v in x[5].items() if k!='size'}=={k:v for k,v in y[5].items() if k!='size'}
assert y[5]['size']-x[5]['size']>=6*1024**3//512
PY
modprobe dm-crypt
export DM_DISABLE_UDEV=1
uuid=$(cryptsetup luksUUID "$part")
printf 'CAPACITY_UNLOCK\n'
IFS= read -r password
printf '%s' "$password" | cryptsetup open --key-file - "$part" zuno-lab-state
unset password
dmsetup mknodes
state=/dev/mapper/zuno-lab-state
fsuuid=$(blkid -s UUID -o value "$state")
rc=0; e2fsck -fp "$state" || rc=$?; ((rc<=1))
resize2fs "$state"
e2fsck -fn "$state"
[[ $(blkid -s UUID -o value "$state") = "$fsuuid" && $(cryptsetup luksUUID "$part") = "$uuid" ]]
mkdir -p /app-state
mount "$state" /app-state
test -f /app-state/installation-complete
test ! -e /app-state/zuno-windows/.installed
test ! -e /app-state/zuno-apk-registry/notepad
for installer in /fixtures/*.apk /fixtures/*.exe; do
    [[ -f "$installer" ]] || continue
    dest=/app-state/zuno-user/${installer##*/}
    test ! -e "$dest"
    install -m600 "$installer" "$dest"
    chown --reference=/app-state/zuno-user "$dest"
    cmp "$installer" "$dest"
    sha256sum "$dest"
done
df -kP /app-state
echo "CAPACITY_READY luks=$uuid ext4=$fsuuid available_kib=$(df -kP /app-state | awk 'NR==2{print $4}') partition_bytes=$(blockdev --getsize64 "$part")"
umount /app-state
cryptsetup close zuno-lab-state
sync
