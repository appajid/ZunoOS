#!/bin/sh
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
round=${ZUNO_PRESERVE_ROUND:-round4}
case "$round" in round4|round5);;*)exit 64;;esac
a=$(mktemp -d);b=$(mktemp -d)
A=$(losetup --find --show --read-only "$repo/build/thinkpad-$round/rootfs.ext4")
B=$(losetup --find --show --read-only "$repo/build/thinkpad-$round/rootfs-fixed.ext4")
cleanup(){ umount "$a" "$b" 2>/dev/null || :;losetup -d "$A" "$B";rmdir "$a" "$b";};trap cleanup EXIT
mount -o ro,noload "$A" "$a";mount -o ro,noload "$B" "$b"
python3 "$repo/scripts/verify-preserved-user-data.py" "$a" "$b"
# Compare every existing regular file except the exact OS payload allowlist.
python3 - "$a" "$b" <<'PY'
from pathlib import Path
import hashlib,os,stat,sys
old,new=map(Path,sys.argv[1:]);allowed={'usr/lib/zunoos/zuno-wifi-recovery','usr/lib/zunoos/zuno-controls','usr/lib/zunoos/hardware-menu','usr/lib/zunoos/hardware-collect','usr/lib/zunoos/hardware-save'}
count=0
for folder,dirs,files in os.walk(old,followlinks=False):
 for name in dirs+files:
  p=Path(folder)/name;rel=str(p.relative_to(old));q=new/rel
  if rel in allowed:continue
  a=p.lstat();b=q.lstat();assert (a.st_mode,a.st_uid,a.st_gid)==(b.st_mode,b.st_uid,b.st_gid),rel
  if stat.S_ISREG(a.st_mode):
   with p.open('rb') as f,q.open('rb') as g:assert hashlib.file_digest(f,'sha256').digest()==hashlib.file_digest(g,'sha256').digest(),rel
   count+=1
  elif stat.S_ISLNK(a.st_mode):assert os.readlink(p)==os.readlink(q),rel
print('ALL_OTHER_EXISTING_FILES_UNCHANGED regular_files='+str(count))
PY
