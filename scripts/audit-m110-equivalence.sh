#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64)disk=rootfs.ext4;;amd64)disk=zunoos-m8-thinkpad-bios.img;;*)exit 64;;esac
old=$(readlink -f "build/m10.10-r3-$arch/$disk");new=$(readlink -f "build/m10.10-r4-$arch/$disk")
A=$(losetup --find --show --partscan --read-only "$old");B=$(losetup --find --show --partscan --read-only "$new");ap=$A;bp=$B
[ "$arch" != amd64 ] || { ap=${A}p1;bp=${B}p1; }
a=$(mktemp -d);b=$(mktemp -d)
trap 'mountpoint -q "$a" && umount "$a" || :;mountpoint -q "$b" && umount "$b" || :;losetup -d "$A";losetup -d "$B";rmdir "$a" "$b"' EXIT
mount -o ro,noload "$ap" "$a";mount -o ro,noload "$bp" "$b"
python3 - "$a" "$b" "$arch" <<'PY'
import os,stat,hashlib,json,sys
from pathlib import Path
old,new,arch=map(str,sys.argv[1:])
def tree(root):
 out={}
 for base,ds,fs in os.walk(root,followlinks=False):
  for name in ds+fs:
   p=Path(base)/name;s=p.lstat();key=str(p.relative_to(root));v=[stat.S_IFMT(s.st_mode),stat.S_IMODE(s.st_mode),s.st_uid,s.st_gid]
   if stat.S_ISREG(s.st_mode):
    with p.open('rb') as f:v += [s.st_size,hashlib.file_digest(f,'sha256').hexdigest()]
   elif stat.S_ISLNK(s.st_mode):v += [os.readlink(p)]
   elif stat.S_ISCHR(s.st_mode) or stat.S_ISBLK(s.st_mode):v += [s.st_rdev]
   out[key]=v
 return out
a,b=tree(old),tree(new);assert a.keys()==b.keys(),'file set changed';diff=[p for p in a if a[p]!=b[p]];assert diff==['etc/systemd/system/zuno-unlock@.service'] or set(diff)=={'etc/systemd/system/zuno-unlock@.service'},diff
r={'result':'verified','arch':arch,'entries_compared':len(a),'comparison':'all regular-file bytes, file types, permissions, ownership, symlink/device targets; timestamps and filesystem journal metadata excluded','only_changed_path':diff,'regression_profile':'m10.10-r3-'+arch,'final_profile':'m10.10-r4-'+arch}
Path('evidence/m10.10/'+arch+'-r3-r4-equivalence.json').write_text(json.dumps(r,indent=2)+'\n');print('M110_R3_R4_EQUIVALENT_EXCEPT_AUTH_BUDGET',arch,len(a))
PY
