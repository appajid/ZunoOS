#!/bin/sh
# QEMU rescue guest, with an exclusive ext4 workspace and a blank export disk.
set -eu
cd /work
source=/work/managed-alpha.img
header=/work/managed-alpha.luks-header
expected_bytes=$1
expected_state=$2
test "$(stat -c %s "$source")" = "$expected_bytes"
test "$(cat /sys/block/vdc/serial)" = storage-export
test "$(blockdev --getsize64 /dev/vdc)" = "$expected_bytes"
mkdir /run/storage-state
loop_image() {
    loop=$(losetup --find --show --partscan "$1")
    udevadm settle
    test "$(blockdev --getsize64 "${loop}p6")" = "$expected_state"
}
loop_image "$source"
printf 'STORAGE_TEST_UNLOCK\n'
IFS= read -r unlock
printf %s "$unlock" | cryptsetup open --key-file - "${loop}p6" trial-state
unset unlock
mount /dev/mapper/trial-state /run/storage-state
free=$(df -kP /run/storage-state | awk 'NR==2 {print $4}')
test "$free" -gt "$((expected_state / 1024 * 85 / 100))"
printf 'STORAGE_AVAILABLE_KIB=%s\n' "$free"
printf 'ZunoOS storage recovery %s %s\n' "$(uname -m)" "$expected_state" >/run/storage-state/zuno-user/storage-proof.txt
saved=$(sha256sum /run/storage-state/zuno-user/storage-proof.txt | cut -c1-64)
umount /run/storage-state
cryptsetup close trial-state
losetup -d "$loop"
udevadm settle
truncate -s "$((expected_bytes+512))" /work/unsupported.img
if zuno-rescue bind /work/unsupported.img "$header" /work/unsupported.binding; then exit 1; fi
test ! -e /work/unsupported.binding
echo STORAGE_UNSUPPORTED_SIZE_REFUSED
binding=/work/storage.binding
zuno-rescue bind "$source" "$header" "$binding"
pin=$(sha256sum "$binding" | cut -c1-64)
test "$(sed -n 's/^state_bytes=//p' "$binding")" = "$expected_state"
offset=$(sed -n 's/^state_offset=//p' "$binding")
count=$(sed -n 's/^backup_bytes=//p' "$binding")
test "$offset" -gt 0 && test "$count" -ge 16384
test "$((offset%1048576))" = 0 && test "$((count%1048576))" = 0
mv "$source" /work/damaged.img
dd if=/dev/zero of=/work/damaged.img bs=1M seek=$((offset/1048576)) count=$((count/1048576)) conv=notrunc,fsync status=none
loop_image /work/damaged.img
if cryptsetup isLuks "${loop}p6"; then exit 1; fi
losetup -d "$loop"
echo STORAGE_HEADER_FAULT_CONFIRMED
if zuno-rescue restore /work/damaged.img /work/wrong.img "$header" "$binding" invalid --restore-new-copy; then exit 1; fi
test ! -e /work/wrong.img && test ! -e /work/wrong.img.partial
zuno-rescue restore /work/damaged.img /work/restored.img "$header" "$binding" "$pin" --restore-new-copy
cmp -n "$offset" damaged.img restored.img
cmp -i "$((offset+count)):$((offset+count))" damaged.img restored.img
loop_image /work/restored.img
echo STORAGE_RECOVERY_UNLOCK
IFS= read -r recovery
printf %s "$recovery" | cryptsetup open --readonly --key-file - "${loop}p6" repaired
unset recovery
mount -o ro,noload /dev/mapper/repaired /run/storage-state
echo "$saved  /run/storage-state/zuno-user/storage-proof.txt" | sha256sum -c
echo "STORAGE_SENTINEL_SHA256=$saved"
umount /run/storage-state
cryptsetup close repaired
losetup -d "$loop"
dd if=restored.img of=/dev/vdc bs=4M conv=sparse,fsync,notrunc status=none
cmp restored.img /dev/vdc
echo STORAGE_RECOVERY_PASSED
