#!/bin/sh
set -eu
# This script runs only in the custom-init compiler, without a udev daemon.
export DM_DISABLE_UDEV=1
arch=$1;case=$2
image=build/m14-r2-$arch/$case.img
[ -f "$image" ] && [ ! -L "$image" ]
L=$(losetup --find --show --read-only --partscan "$image");r=$(mktemp -d);b=$(mktemp -d);map=zuno-m12-audit-$$
cleanup(){ for p in "$r" "$b";do mountpoint -q "$p"&&umount "$p"||:;done;cryptsetup close "$map" 2>/dev/null||:;losetup -d "$L";rmdir "$r" "$b";};trap cleanup EXIT
[ "$(blockdev --getro "$L")" = 1 ]
cryptsetup isLuks ${L}p6
if blkid -p -s TYPE -o value ${L}p6|grep -qx ext4;then exit 1;fi
cryptsetup luksDump --dump-json-metadata ${L}p6 > evidence/m14.1/$arch-$case-luks-metadata.json
printf 'M12WrongRecoveryFixture' | if cryptsetup open --test-passphrase --key-slot 1 --key-file - ${L}p6;then exit 1;else :;fi
printf 'M12UserUnlockPassword' | cryptsetup open --test-passphrase --key-slot 0 --key-file - ${L}p6
printf 'M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef' | cryptsetup open --test-passphrase --key-slot 1 --key-file - ${L}p6
printf 'M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef' | cryptsetup open --readonly --key-file - ${L}p6 "$map"
dmsetup mknodes "$map"
e2fsck -fn /dev/mapper/$map
mount -o ro,noload /dev/mapper/$map "$r"
python3 scripts/audit-m14-r2-state.py "$r" "$arch" "$case"
mount -o ro ${L}p3 "$b"
cp "$b/grub/grub.cfg" evidence/m14.1/$arch-$case-grub.cfg
grep -Fq 'initrd ($sysroot)/boot/zuno-initrd' "$b/grub/grub.cfg"
! grep -q 'zuno.m13\|m13-initrd' "$b/grub/grub.cfg"
grub-editenv "$b/grub/grubenv" list > evidence/m14.1/$arch-$case-grubenv.txt
parted -sm "$image" unit B print > evidence/m14.1/$arch-$case-layout.txt
for n in 1 2 3 4 5 6;do blkid "${L}p$n" || :;done > evidence/m14.1/$arch-$case-identities.txt
