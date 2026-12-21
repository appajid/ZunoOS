#!/bin/sh
set -eu
r=$(mktemp -d);connected=0
cleanup(){ mountpoint -q "$r" && umount "$r" || :;[ "$connected" = 0 ] || qemu-nbd --disconnect /dev/nbd0;rmdir "$r"; }
trap cleanup EXIT
modprobe nbd nbds_max=4 max_part=16
[ ! -e /sys/block/nbd0/pid ]
qemu-nbd --read-only --format=qcow2 --connect=/dev/nbd0 ${PROFILE:-build/m11-translation-r2-arm64}/runtime.qcow2;connected=1
for i in $(seq 1 100);do [ "$(blockdev --getsize64 /dev/nbd0)" != 3221225472 ] || break;sleep .1;done
[ "$(blockdev --getsize64 /dev/nbd0)" = 3221225472 ];[ "$(blockdev --getro /dev/nbd0)" = 1 ]
e2fsck -fn /dev/nbd0;mount -o ro,noload /dev/nbd0 "$r"
python3 - "$r" <<'PY'
from pathlib import Path
import sys,json,hashlib,stat
r=Path(sys.argv[1]);w=r/'var/lib/zuno-translation/prefix/drive_c/work';expected='ZunoOS M11 translated CLI test\r\nUTF-8: café\r\n'.encode()
for p in [w/'source.txt',w/'extracted/source.txt']:
 assert p.read_bytes()==expected and p.stat().st_uid==984
assert (w/'test.7z').stat().st_size>0
assert not (r/'var/lib/zuno-translation/prefix/dosdevices/z:').exists()
s=r/'var/lib/zuno-translation';assert stat.S_IMODE(s.stat().st_mode)==0o700 and s.stat().st_uid==984
Path('evidence/m11/translation-full-state-audit.json').write_text(json.dumps({'result':'verified','source_and_extracted_sha256':hashlib.sha256(expected).hexdigest(),'archive_bytes':(w/'test.7z').stat().st_size,'private_uid':984,'z_drive_absent':True,'read_only_disk_audit':True},indent=2)+'\n')
print('M11_TRANSLATION_STOPPED_DISK_AUDIT_PASS')
PY
