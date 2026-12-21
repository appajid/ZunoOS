#!/bin/bash
set -euo pipefail
export DM_DISABLE_UDEV=1
a=$1;E=evidence/m14.9-r1;D=build/m149-r1-$a
[ "$(cat "$E/$a-clones.exit")" = 0 ]
for c in candidate fallback;do
 L=$(losetup --find --show --partscan "$D/$c.img");b=$(mktemp -d);s=$(mktemp -d);map=zuno-m149-prep-$$
 cleanup(){ mountpoint -q "$s" && umount "$s"||:;cryptsetup close "$map" 2>/dev/null||:;mountpoint -q "$b" && umount "$b"||:;losetup -d "$L";rmdir "$b" "$s";};trap cleanup EXIT
 mount "${L}p3" "$b";cp "$b/grub/grub.cfg" "$E/$a-$c-before-grub.cfg";grub-editenv "$b/grub/grubenv" list > "$E/$a-$c-before-grubenv.txt"
 python3 - "$b" <<'PY'
from pathlib import Path
import sys
b=Path(sys.argv[1]);p=b/'grub/grub.cfg';s=p.read_text();assert s.count('initrd ($bootstate)/m147-observer-initrd')==1 and s.count(' zuno.qa=1')==1
s=s.replace('initrd ($bootstate)/m147-observer-initrd','initrd ($sysroot)/boot/zuno-initrd').replace(' zuno.qa=1','');p.write_text(s)
p=b/'m147-observer-initrd';assert p.is_file();p.unlink()
PY
 grub-editenv "$b/grub/grubenv" set 'ORDER=B A' A_OK=1 A_TRY=0 B_OK=1 B_TRY=0
 cp "$b/grub/grub.cfg" "$E/$a-$c-prepared-grub.cfg";grub-editenv "$b/grub/grubenv" list > "$E/$a-$c-prepared-grubenv.txt"
 printf 'M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef' | cryptsetup open --key-file - "${L}p6" "$map";dmsetup mknodes "$map";mount "/dev/mapper/$map" "$s"
 if [ -d "$s/qa-tools" ];then rmdir "$s/qa-tools";fi
 python3 - "$s" "$a" "$c" <<'PY'
import sys,json
from pathlib import Path
sys.path.insert(0,'scripts');from m149_state import snapshot
root,a,c=sys.argv[1:];r=snapshot(root);old='update' if c=='candidate' else 'badboot';baseline=json.loads(Path(f'evidence/m14.8-r1/{a}-{old}-state-audit.json').read_text())
for k in ['user_tree','machine_id','shadow_sha256']:assert r[k]==baseline[k],k
assert r['receipt_state']==('ready' if c=='candidate' else 'pending')
Path(f'evidence/m14.9-r1/{a}-{c}-before-state.json').write_text(json.dumps(r,indent=2)+'\n')
PY
 sync -f "$s";sync -f "$b";cleanup;trap - EXIT
done
echo 0 > "$E/$a-prepared.exit"
