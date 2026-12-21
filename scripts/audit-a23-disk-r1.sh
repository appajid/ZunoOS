#!/bin/bash
set -euo pipefail
cd /mnt/zuno
export DM_DISABLE_UDEV=1
a=$1;case=$2
[[ "$a" = arm64 || "$a" = amd64 ]];[[ "$case" = installed || "$case" = normal || "$case" = diagnostic ]]
E=evidence/a2.3-r1
image=build/a23-r1-$a/$case.img
if [ "$case" = installed ];then image=build/a22-r8-$a/installed.img;fi
L=$(losetup --find --show --read-only --partscan "$image");r=$(mktemp -d);b=$(mktemp -d);map=zuno-a22-audit-$$
cleanup(){ for p in "$r" "$b";do if mountpoint -q "$p";then umount "$p";fi;done;cryptsetup close "$map" 2>/dev/null||:;losetup -d "$L";rmdir "$r" "$b";};trap cleanup EXIT
[ "$(blockdev --getro "$L")" = 1 ];cryptsetup isLuks "${L}p6"
cryptsetup luksDump --dump-json-metadata "${L}p6" > "$E/$a-$case-luks-metadata.json"
printf 'M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef' | cryptsetup open --readonly --key-file - "${L}p6" "$map"
dmsetup mknodes "$map"
e2fsck -fn "/dev/mapper/$map" > "$E/$a-$case-e2fsck.txt" 2>&1
mount -o ro,noload "/dev/mapper/$map" "$r"
python3 scripts/audit-a23-state-r1.py "$r" "$a" "$case"
mount -o ro "${L}p3" "$b"
grub-editenv "$b/grub/grubenv" list > "$E/$a-$case-grubenv.txt"
sfdisk --json "$L" > "$E/$a-$case-gpt.json"
