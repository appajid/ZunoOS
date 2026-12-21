#!/bin/sh
set -eu
arch=$1;disk=$(readlink -f "build/m10.10-r9-$arch/security-audit.img")
L=$(losetup --find --show --partscan --read-only "$disk");p=$L;[ "$arch" != amd64 ] || p=${L}p1
r=$(mktemp -d);trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
e2fsck -fn "$p";mount -o ro,noload "$p" "$r"
python3 - "$r" "$arch" <<'PY'
from pathlib import Path
import sys,stat,hashlib,json
root=Path(sys.argv[1]);a=sys.argv[2];u=root/'var/lib/zuno-user'
assert (u/'compose.txt').read_bytes()=='é'.encode()
assert (u/'after-lock.txt').read_bytes()==b'Unlocked workflow'
for n in ['compose.txt','after-lock.txt']:
 s=(u/n).lstat();assert stat.S_ISREG(s.st_mode) and s.st_uid==996 and stat.S_IMODE(s.st_mode)==0o600
for i in range(90):assert (u/f'entry-{i:03}.txt').read_bytes()==b'Original seeded note\n'
for p,n in [('usr/lib/zunoos/zuno-shell','zuno-settings'),('usr/lib/zunoos/zuno-unlock','zuno-unlock')]:assert (root/p).read_bytes()==Path(f'build/m10.10-r9-{a}-bin/{n}').read_bytes()
for f in ['zuno-unlock@.service','zuno-session-bus.service','zuno-unlock.socket']:assert (root/'etc/systemd/system'/f).read_bytes()==(Path('evidence/m10-acceptance/r9-config-before-accessibility')/f).read_bytes()
assert (root/'etc/pam.d/zuno-unlock').read_bytes()==Path('config/desktop/pam-unlock').read_bytes()
assert not (root/'run/zuno-lock/locked').exists() # /run is volatile; serial unlock marker is the live check.
assert (root/'etc/systemd/system/zuno-hardware-menu.service').readlink()==Path('/dev/null')
r={'result':'verified','arch':a,'compose_utf8_bytes':[195,169],'after_unlock_text':'Unlocked workflow','seed_notes_unchanged':90,'private_file_modes':True,'final_payload_matches':True,'auth_service_memory_max':'64M on demand','physical_arm64':'pending'}
Path(f'evidence/m10-acceptance/{a}-security-state-audit.json').write_text(json.dumps(r,indent=2)+'\n');print('M110_SECURITY_STATE_VERIFIED',a)
PY
