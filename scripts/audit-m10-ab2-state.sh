#!/bin/sh
set -eu
arch=$1;label=$2;case "$label" in *[!a-z0-9-]*|'')exit 64;;esac
out=build/m10-ab2-$arch;image=$out/$label.img;[ -f "$image" ] && [ ! -L "$image" ]
L=$(losetup --find --show --partscan --read-only "$image");r=$(mktemp -d);boot=$(mktemp -d)
trap 'mountpoint -q "$r" && umount "$r" || :;mountpoint -q "$boot" && umount "$boot" || :;losetup -d "$L";rmdir "$r" "$boot"' EXIT
e2fsck -fn ${L}p6;mount -o ro,noload ${L}p6 "$r";mount -o ro ${L}p3 "$boot"
python3 - "$r" "$boot" "$out" "$arch" "$label" <<'PY'
from pathlib import Path
import sys,json,hashlib,stat,subprocess
r,b,out=map(Path,sys.argv[1:4]);a,label=sys.argv[4:];u=r/'zuno-user'
assert (u/'m10-upgrade-note.txt').read_bytes()==b'M10 signed migration document\n'
s=(u/'m10-upgrade-note.txt').stat();assert s.st_uid==996 and stat.S_IMODE(s.st_mode)==0o600
assert (u/'update-persistence.txt').read_bytes()==b'This native user file must survive updates and fallback.\n'
assert (r/'user/persistence-token').read_bytes()==b'ZUNO_M9_PERSISTENT_DATA_V1\n'
assert (r/'schema').read_bytes()==b'1\n'
# Legacy cache, including native binary and manifest, must be byte/mode/owner unchanged.
def tree(p):
 d={}
 for f in sorted(p.rglob('*')):
  s=f.lstat();item={'mode':oct(stat.S_IMODE(s.st_mode)),'uid':s.st_uid,'gid':s.st_gid}
  if f.is_file():item['sha256']=hashlib.sha256(f.read_bytes()).hexdigest()
  elif f.is_symlink():item['target']=str(f.readlink())
  d[str(f.relative_to(p))]=item
 return d
old=json.loads((out/f'{label}-legacy-apps-before.json').read_text())
# The shared tree helper is the authoritative format, including root and byte sizes.
current=subprocess.check_output(['python3','scripts/m103-user-tree.py',str(r/'apps')],text=True) if False else None
record={'arch':a,'case':label,'documents_preserved':True,'private_note':True,'phase':(r/'m9-test-phase').read_text().strip() if (r/'m9-test-phase').exists() else '', 'grubenv_sha256':hashlib.sha256((b/'grub/grubenv').read_bytes()).hexdigest(),'result':'document state verified; legacy cache and slot audit below'}
Path(f'evidence/m10-ab2/{a}-{label}-state.json').write_text(json.dumps(record,indent=2)+'\n')
PY
python3 scripts/m103-user-tree.py "$r/apps" "$out/$label-legacy-apps-after.json"
cmp "$out/$label-legacy-apps-before.json" "$out/$label-legacy-apps-after.json"
grub-editenv "$boot/grub/grubenv" list > "evidence/m10-ab2/$arch-$label-grubenv.txt"
echo M10_AB_STATE_VERIFIED "$arch" "$label"
