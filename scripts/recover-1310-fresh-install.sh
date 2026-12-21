#!/bin/sh
# Runs inside read-only QEMU rescue. All writes use private, disposable guest disks.
set -eu
work=/work
cd "$work"
test "$(findmnt -rn -o SOURCE "$work")" = /dev/vdb
test "$(blockdev --getro /dev/vda)" = 1
size=$(stat -c %s managed-alpha.img)
for drive in /dev/vdc /dev/vdd; do
    test "$(blockdev --getsize64 "$drive")" = "$size"
done
export_disk() {
    dd if="$1" of="$2" bs=4M conv=fsync status=none
    test "$(sha256sum "$1" | cut -c1-64)" = "$(sha256sum "$2" | cut -c1-64)"
}
export_disk managed-alpha.img /dev/vdc
echo ZUNO_FRESH_EXPORT_VERIFIED
zuno-rescue bind "$work/managed-alpha.img" "$work/managed-alpha.luks-header" "$work/new.binding"
pin=$(sha256sum new.binding | cut -c1-64)
offset=$(sed -n 's/^state_offset=//p' new.binding)
length=$(sed -n 's/^backup_bytes=//p' new.binding)
test "$length" -gt 0 && test "$offset" -gt 0 && test "$((offset+length))" -lt "$size"
test "$((offset%1048576))" = 0 && test "$((length%1048576))" = 0
# The pristine installation is already exported and verified before this fault.
mv managed-alpha.img damaged.img
dd if=/dev/zero of=damaged.img bs=1M seek=$((offset/1048576)) count=$((length/1048576)) conv=notrunc,fsync status=none
loop=$(losetup --find --show --partscan --read-only damaged.img)
udevadm settle
test -b "${loop}p6"
if cryptsetup isLuks "${loop}p6"; then exit 1; fi
losetup -d "$loop"
echo ZUNO_LUKS_HEADER_FAULT_CONFIRMED
before=$(sha256sum damaged.img | cut -c1-64)
zuno-rescue restore "$work/damaged.img" "$work/restored.img" "$work/managed-alpha.luks-header" "$work/new.binding" "$pin" --restore-new-copy
test "$(sha256sum damaged.img | cut -c1-64)" = "$before"
cmp -n "$offset" /dev/vdc restored.img
cmp -i "$((offset+length)):$((offset+length))" /dev/vdc restored.img
export_disk restored.img /dev/vdd
echo ZUNO_RESTORED_EXPORT_VERIFIED
