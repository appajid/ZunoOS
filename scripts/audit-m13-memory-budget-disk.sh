#!/bin/sh
set -eu
export DM_DISABLE_UDEV=1
a=$1;E=evidence/m13-r20;D=build/m13-r20-$a
[ "$(cat "$E/$a-runtime.exit")" = 0 ]
L=$(losetup --find --show --read-only --partscan "$D/runtime.img");r=$(mktemp -d);b=$(mktemp -d);map=zuno-m13-audit-$$
cleanup(){ for p in "$r" "$b";do mountpoint -q "$p"&&umount "$p"||:;done;cryptsetup close "$map" 2>/dev/null||:;losetup -d "$L";rmdir "$r" "$b";};trap cleanup EXIT
[ "$(blockdev --getro "$L")" = 1 ]
printf 'M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef' | cryptsetup open --readonly --key-file - ${L}p6 "$map"
dmsetup mknodes "$map"
e2fsck -fn /dev/mapper/$map
mount -o ro,noload /dev/mapper/$map "$r"
python3 scripts/audit-m13-memory-budget-state.py "$r" "$a"
e2fsck -fn ${L}p3
mount -o ro ${L}p3 "$b"
grub-editenv "$b/grub/grubenv" list > "$E/$a-grubenv.txt"
sha256sum "$b/m13-initrd.img" > "$E/$a-initrd-readback.txt"
cp "$b/grub/grub.cfg" "$E/$a-grub.cfg"
echo M13_DISK_AUDIT_PASS "$a"
