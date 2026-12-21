#!/bin/bash
set -euo pipefail
export DM_DISABLE_UDEV=1
a=$1;E=evidence/m15.1-wallpaper-library-v1;D=build/m151-wallpaper-library-v1-$a
L=$(losetup --find --show --read-only --partscan "$D/desktop-test.img");r=$(mktemp -d);map=zuno-wallpaper-audit-$$
cleanup(){ mountpoint -q "$r" && umount "$r" || :;cryptsetup close "$map" 2>/dev/null || :;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
printf 'M12UserUnlockPassword' | cryptsetup open --readonly --key-file - "${L}p6" "$map"
dmsetup mknodes "$map";e2fsck -fn /dev/mapper/$map
mount -o ro,noload /dev/mapper/$map "$r"
python3 - "$r" "$a" <<'PY'
from pathlib import Path
import json,sys,stat,hashlib
r=Path(sys.argv[1]);a=sys.argv[2];p=r/'zuno-user/.wallpaper';st=p.lstat()
assert stat.S_ISREG(st.st_mode) and st.st_uid==996 and stat.S_IMODE(st.st_mode)==0o600 and st.st_nlink==1
assert p.read_bytes()==b'9'
assert (r/'zuno-user/.color-scheme').read_bytes()==b'1'
assert (r/'zuno-user/m12-private.txt').read_bytes()=='M12 encrypted persistence café\n'.encode()
Path(f'evidence/m15.1-wallpaper-library-v1/{a}-private-state-audit.json').write_text(json.dumps({'result':'verified','read_only_decrypted_audit':True,'selection':9,'selected_wallpaper':'Taj Mahal','uid':st.st_uid,'gid':st.st_gid,'mode':'0600','preference_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'inherited_private_note_preserved':True},indent=2)+'\n')
PY
