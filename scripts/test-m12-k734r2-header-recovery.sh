#!/bin/sh
# Restore an intentionally destroyed header on a fresh disposable regular-file clone.
set -eu
# Compiler custom init has no udev service.
export DM_DISABLE_UDEV=1
arch=$1;d=build/m12-k734r2-$arch;image=$d/header-recovery.img
[ -f "$image" ] && [ ! -L "$image" ]
L=$(losetup --find --show --partscan "$image");r=$(mktemp -d);map=zuno-m12-header-$$
cleanup(){ mountpoint -q "$r"&&umount "$r"||:;cryptsetup close "$map" 2>/dev/null||:;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
[ "$(stat -c %s "$d/installed.luks-header")" = 16777216 ]
dd if=/dev/zero of=${L}p6 bs=1M count=16 conv=fsync status=none
if cryptsetup isLuks ${L}p6;then exit 1;fi
cryptsetup luksHeaderRestore ${L}p6 --header-backup-file "$d/installed.luks-header" --batch-mode
printf 'M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef'|cryptsetup open --readonly --key-file - ${L}p6 "$map"
dmsetup mknodes "$map"
e2fsck -fn /dev/mapper/$map;mount -o ro,noload /dev/mapper/$map "$r"
python3 scripts/audit-m12-k734r2-state.py "$r" "$arch" header-recovery
umount "$r";cryptsetup close "$map";echo M12_DESTROYED_HEADER_RECOVERY_PASS
