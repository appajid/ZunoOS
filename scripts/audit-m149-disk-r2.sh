#!/bin/bash
set -euo pipefail
export DM_DISABLE_UDEV=1
a=$1;c=$2;E=evidence/m14.9-r1;image=build/m149-r1-$a/$c.img
L=$(losetup --find --show --read-only --partscan "$image");b=$(mktemp -d);s=$(mktemp -d);map=zuno-m149-audit-$$
cleanup(){ mountpoint -q "$s" && umount "$s"||:;cryptsetup close "$map" 2>/dev/null||:;mountpoint -q "$b" && umount "$b"||:;losetup -d "$L";rmdir "$b" "$s";};trap cleanup EXIT
[ "$(blockdev --getro "$L")" = 1 ];cryptsetup isLuks "${L}p6"
printf 'M12WrongRecoveryFixture' | if cryptsetup open --test-passphrase --key-slot 1 --key-file - "${L}p6";then exit 1;else :;fi
printf 'M12UserUnlockPassword' | cryptsetup open --test-passphrase --key-slot 0 --key-file - "${L}p6"
printf 'M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef' | cryptsetup open --readonly --key-file - "${L}p6" "$map";dmsetup mknodes "$map";e2fsck -fn "/dev/mapper/$map";mount -o ro,noload "/dev/mapper/$map" "$s"
python3 scripts/audit-m149-state-r2.py "$s" "$a" "$c"
mount -o ro "${L}p3" "$b";cp "$b/grub/grub.cfg" "$E/$a-$c-final-grub.cfg";grub-editenv "$b/grub/grubenv" list > "$E/$a-$c-final-grubenv.txt"
cmp "$b/grub/grub.cfg" "$E/$a-$c-prepared-grub.cfg"
[ ! -e "$b/m147-observer-initrd" ];grep -Fq 'initrd ($sysroot)/boot/zuno-initrd' "$b/grub/grub.cfg";! grep -Eq 'zuno.qa|m147-observer|m13-initrd' "$b/grub/grub.cfg"
parted -sm "$image" unit B print > "$E/$a-$c-layout.txt"
