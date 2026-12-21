#!/bin/bash
set -euo pipefail
export DM_DISABLE_UDEV=1
a=$1;E=evidence/m15.1-input-v1;D=build/m151-input-v4-$a
L=$(losetup --find --show --read-only --partscan "$D/desktop-test.img");r=$(mktemp -d);map=zuno-input-audit-$$
cleanup(){ mountpoint -q "$r" && umount "$r" || :;cryptsetup close "$map" 2>/dev/null || :;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
printf 'M12UserUnlockPassword' | cryptsetup open --readonly --key-file - "${L}p6" "$map"
dmsetup mknodes "$map";e2fsck -fn /dev/mapper/$map
mount -o ro,noload /dev/mapper/$map "$r"
python3 - "$r" "$a" <<'PY'
from pathlib import Path
import json,sys,stat,hashlib
r=Path(sys.argv[1]);a=sys.argv[2];p=r/'zuno-user/.keyboard-layout';st=p.lstat()
assert stat.S_ISREG(st.st_mode) and st.st_uid==996 and stat.S_IMODE(st.st_mode)==0o600 and st.st_nlink==1
assert p.read_bytes()==b'5'
assert (r/'zuno-user/.color-scheme').read_bytes()==b'1'
assert (r/'zuno-user/m12-private.txt').read_bytes()=='M12 encrypted persistence café\n'.encode()
expected=['kdk','क्क','క్క','க்க','ಕ್ಕ','ക്ക'];notes={}
for i,value in enumerate(expected):
 n=r/f'zuno-user/input-{i}.txt';ss=n.lstat();assert n.read_bytes()==value.encode() and ss.st_uid==996 and stat.S_IMODE(ss.st_mode)==0o600 and ss.st_nlink==1
 notes[n.name]={'utf8_text':value,'bytes':len(n.read_bytes()),'sha256':hashlib.sha256(n.read_bytes()).hexdigest(),'uid':ss.st_uid,'mode':'0600'}
n=r/'zuno-user/post-lock.txt';assert n.read_bytes()=='ക'.encode() and n.stat().st_uid==996 and stat.S_IMODE(n.stat().st_mode)==0o600
Path(f'evidence/m15.1-input-v1/{a}-private-state-audit.json').write_text(json.dumps({'result':'verified','read_only_decrypted_audit':True,'selection':5,'selected_layout':'Malayalam InScript','uid':st.st_uid,'gid':st.st_gid,'mode':'0600','preference_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'notes':notes,'post_lock_Malayalam_text_preserved':True,'inherited_private_note_preserved':True},indent=2)+'\n')
PY
