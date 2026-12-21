#!/bin/sh
# Rescue console: rebuild a slot's boot record in an exported ZunoOS disk image.
# The slot must already hold exactly the system in the signed update file.
set -eu
[ "$#" = 3 ] || { echo 'usage: zuno-repair-boot IMAGE A|B UPDATE.raucb' >&2; exit 64; }
image=$1; slot=$2; bundle=$3
case "$slot" in A) part=4;; B) part=5;; *) echo 'Choose slot A or B' >&2; exit 64;; esac
[ -f "$image" ] && [ ! -L "$image" ] && [ -f "$bundle" ] || { echo 'Image and update must be regular files' >&2; exit 1; }
loop=; m=
cleanup() { [ -z "$m" ] || { umount "$m" 2>/dev/null || :; rmdir "$m" || :; }; [ -z "$loop" ] || losetup -d "$loop" || :; }
trap cleanup EXIT
loop=$(losetup --find --show --partscan "$image")
n=0; while [ ! -b "${loop}p6" ]; do n=$((n+1)); [ "$n" -lt 80 ] || { echo 'Partitions unavailable' >&2; exit 1; }; sleep 0.1; done
[ "$(blkid -s LABEL -o value "${loop}p3")" = ZUNOBOOT ] &&
[ "$(blkid -s PARTLABEL -o value "${loop}p$part")" = "ZUNO_ROOT_$slot" ] || { echo 'Not a ZunoOS disk image' >&2; exit 1; }
m=$(mktemp -d /run/zuno-repair-XXXXXX)
mount -t ext2 -o nosuid,nodev,noexec "${loop}p3" "$m"
[ -d "$m/slots" ] && [ ! -L "$m/slots" ] || { echo 'This image predates boot records' >&2; exit 1; }
# Keep the evidence. A saved copy never overwrites an earlier one.
if [ -f "$m/slots/$slot.rec" ]; then
 n=1; while [ -e "$image.$slot.rec.damaged-$n" ]; do n=$((n+1)); done
 cp "$m/slots/$slot.rec" "$image.$slot.rec.damaged-$n"
fi
zuno-bootcheck repair-record "$slot" "$bundle" "$m" "${loop}p$part"
# Failed attempts used up this slot's trial. It is verified now, so offer it first.
other=B; [ "$slot" = A ] || other=A
grub-editenv "$m/grub/grubenv" set "ORDER=$slot $other" "${slot}_OK=1" "${slot}_TRY=0"
sync -f "$m"
echo "ZUNO_RESCUE BOOT_RECORD_REPAIRED slot=$slot"
