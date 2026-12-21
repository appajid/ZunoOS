#!/bin/sh
set -eu
arch=$1;kind=$2
case "$arch:$kind" in arm64:wide|arm64:double|amd64:wide|amd64:double);;*)exit 64;;esac
out=$(readlink -f "build/m10.10-release-display-$kind-$arch")
L=$(losetup --find --show --partscan --read-only "$out/render-audit.img");p=$L;[ "$arch" != amd64 ] || p=${L}p1
r=$(mktemp -d);trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
e2fsck -fn "$p";mount -o ro,noload "$p" "$r"
python3 - "$r" "$arch" "$kind" "$out" <<'PY'
from pathlib import Path
import sys,json,hashlib,stat
r,a,k,out=Path(sys.argv[1]),sys.argv[2],sys.argv[3],Path(sys.argv[4]);u=r/'var/lib/zuno-user'
f=u/'display.txt';assert f.read_bytes()=='Display é'.encode();s=f.stat();assert s.st_uid==996 and stat.S_IMODE(s.st_mode)==0o600
baseline=json.loads((Path(f'build/m10.10-release-{a}')/'closure-user-before.json').read_text())
for name,row in baseline.items():
 if row['type']==stat.S_IFREG:
  f=u/name;s=f.stat();assert hashlib.sha256(f.read_bytes()).hexdigest()==row['sha256'] and s.st_uid==row['uid'] and stat.S_IMODE(s.st_mode)==row['mode'],name
assert (r/'etc/xdg/weston/weston.ini').read_bytes()==(out/'weston.ini').read_bytes()
for target,src in [('usr/lib/zunoos/zuno-shell','zuno-settings'),('usr/lib/zunoos/settings/zuno-settings','zuno-settings'),('usr/lib/zunoos/libzuno-accessibility.so','libzuno-accessibility.so')]:
 assert (r/target).read_bytes()==Path(f'build/m10.10-final-{a}/{src}').read_bytes(),target
result={'result':'verified','arch':a,'display':k,'saved_compose_text_bytes':10,'private_mode':'0600','owner_uid':996,'all_seed_document_contents_uid_modes_preserved':True,'display_config_and_native_payload_exact':True,'filesystem':'read-only audit after full virtual-byte export comparison','physical_arm64':'pending'}
Path(f'evidence/m10-release/{a}-display-render-{k}-state-audit.json').write_text(json.dumps(result,indent=2)+'\n');print('M110_DISPLAY_STATE_AUDIT_PASS',a,k)
PY
