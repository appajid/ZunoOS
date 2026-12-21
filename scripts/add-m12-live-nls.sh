#!/bin/sh
set -eu
arch=$1;out=build/m12-r13-stage-$arch
L=$(losetup --find --show --partscan "$out/stage.img");p=$L;[ "$arch" != amd64 ]||p=${L}p1
source=build/m11-final-arm64/rootfs.ext4;[ "$arch" != amd64 ]||source=build/m11-quiet-amd64/zunoos-m8-thinkpad-bios.img
S=$(losetup --find --show --read-only --partscan "$source");sp=$S;[ "$arch" != amd64 ]||sp=${S}p1
r=$(mktemp -d);s=$(mktemp -d)
trap 'for x in "$r" "$s";do mountpoint -q "$x"&&umount "$x"||:;done;losetup -d "$L" "$S";rmdir "$r" "$s"' EXIT
mount "$p" "$r";mount -o ro,noload "$sp" "$s"
python3 - "$r" "$s" "$arch" <<'PY'
from pathlib import Path
import sys,subprocess,shutil,hashlib,json
r,s=map(Path,sys.argv[1:3]);a=sys.argv[3];k=next((r/'lib/modules').iterdir()).name;rows=[]
for n in ['nls_cp437','nls_ascii','nls_utf8']:
 text=subprocess.check_output(['chroot',str(s),'modprobe','--show-depends','--set-version',k,n],text=True)
 for line in text.splitlines():
  if line.startswith('insmod '):
   rel=line.split()[1].lstrip('/');p=r/rel;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(s/rel,p);rows.append({'file':rel,'source':str(s/rel),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
subprocess.run(['chroot',str(r),'depmod','-a',k],check=True)
Path(f'evidence/m12/{a}-live-nls-provenance.json').write_text(json.dumps({'scope':'live installer only; existing kernel package files restored','files':rows,'bytes':sum(x['bytes'] for x in rows)},indent=2)+'\n')
PY
sync -f "$r";umount "$r" "$s"
