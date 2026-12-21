#!/bin/bash
set -euo pipefail
umask 077
arch=$1
case "$arch" in amd64|arm64) ;; *) exit 2;; esac
image=/alpha/$arch/baseline.raw
work=$(mktemp -d)
loop=
mapping="notepad-state-$arch"
cleanup() {
    if test -e "/dev/mapper/$mapping"; then cryptsetup close "$mapping"; fi
    if test -n "$loop"; then losetup -d "$loop"; fi
    rmdir "$work"
}
trap cleanup EXIT
python3 - "$image" <<'PY'
import json,sys,subprocess
from pathlib import Path
p=Path(sys.argv[1])
def table():
    return json.loads(subprocess.check_output(['sfdisk','--json',p]))['partitiontable']
old=table()
assert old['label']=='gpt' and len(old['partitions'])==6
assert old['partitions'][-1]['start']==max(i['start'] for i in old['partitions'])
assert old['sectorsize']==512 and p.stat().st_size<4*1024**3
with p.open('r+b') as f: f.truncate(p.stat().st_size+6*1024**3)
subprocess.run(['sfdisk','--relocate','gpt-bak-std',p],check=True)
subprocess.run(['sfdisk','--no-reread','-N','6',p],input=b',+\n',check=True)
new=table()
assert old['id']==new['id'] and old['partitions'][:5]==new['partitions'][:5]
a,b=old['partitions'][-1],new['partitions'][-1]
assert {k:v for k,v in a.items() if k!='size'}=={k:v for k,v in b.items() if k!='size'}
assert b['size']-a['size']>=6*1024**3//512
PY
loop=$(losetup --find --show --partscan "$image")
export DM_DISABLE_UDEV=1
modprobe dm-crypt
python3 - "$arch" <<'PY' | cryptsetup open --key-file - "${loop}p6" "$mapping"
import json,sys
with open('/mnt/zuno/config/c2-credentials.local.json') as f:
    sys.stdout.buffer.write(json.load(f)[sys.argv[1]]['disk'].encode())
PY
dev=/dev/mapper/$mapping
rc=0
e2fsck -fp "$dev" || rc=$?
test "$rc" -le 1
resize2fs "$dev"
e2fsck -fn "$dev"
mount -o ro,noload "$dev" "$work"
df -kP "$work"
test -f "$work/installation-complete"
umount "$work"
sync
echo "NOTEPAD_ENCRYPTED_TEST_STATE_READY $arch"
