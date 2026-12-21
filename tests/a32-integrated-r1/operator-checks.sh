#!/bin/sh
set -eu
trap 'status=$?; stty echo || :; echo A32_INTEGRATED_EXIT=$status' EXIT
umask 077
arch=$(cat /etc/zunoos/rescue-arch)
pin=$(cut -d' ' -f2 /etc/zunoos/install-source.pin)
test "$(findmnt -n -o FSTYPE /work)" = ext4
test "$(findmnt -n -o OPTIONS /payload | cut -d, -f1)" = ro
echo "A32_CANDIDATE_PIN $arch $pin"
grep -E '^(MemTotal|MemAvailable):' /proc/meminfo

# A stale pin must fail before creating anything, then the current pin must install.
if zuno-install install /payload/install-template.img /work/refused.img "$arch" "$1" --erase-new-virtual-disk > /run/stale-pin.log 2>&1; then
  exit 31
fi
cat /run/stale-pin.log
grep -q 'trusted installation pin mismatch' /run/stale-pin.log
test ! -e /work/refused.img
test ! -e /work/refused.img.partial
test ! -e /work/refused.luks-header
echo A32_STALE_PIN_REFUSED
zuno-provision /payload/install-template.img /work/installed.img "$arch" "$pin" --create-new-image
test ! -e /work/installed.img.partial
test "$(stat -c '%a' /work/installed.img)" = 600

loop=$(losetup --find --show --partscan /work/installed.img)
mkdir /run/boot-state /run/state
mount "${loop}p3" /run/boot-state
envfile=/run/boot-state/grub/grubenv
grub-editenv "$envfile" list | grep -x 'STATE_SCHEMA=1'
grub-editenv "$envfile" list | grep -x 'A_TRY=0'
cfg=$(sha256sum /run/boot-state/grub/grub.cfg | cut -d' ' -f1)
test "$cfg" = "$2"
cp "$envfile" /work/grubenv.backup
backup=$(sha256sum /work/grubenv.backup | cut -d' ' -f1)
grub-editenv "$envfile" set STATE_SCHEMA=99
grub-editenv "$envfile" list | grep -x 'STATE_SCHEMA=99'
cp /work/grubenv.backup "$envfile"
cmp /work/grubenv.backup "$envfile"
grub-editenv "$envfile" list | grep -x 'STATE_SCHEMA=1'
sync -f /run/boot-state
umount /run/boot-state
echo "A32_EXPLICIT_SCHEMA_RESTORED sha256=$backup"

stty -echo
printf 'A32 note disk unlock: '
IFS= read -r credential
stty echo
echo
printf '%s' "$credential" | cryptsetup open --key-file - "${loop}p6" a32-state
unset credential
dmsetup mknodes a32-state
mount /dev/mapper/a32-state /run/state
printf 'A3.2 saved note!' >/run/state/zuno-user/c2-persistence.txt
chown 996:988 /run/state/zuno-user/c2-persistence.txt
chmod 600 /run/state/zuno-user/c2-persistence.txt
sync -f /run/state
umount /run/state
cryptsetup close a32-state
losetup -d "$loop"

# Export to an explicitly attached, blank VM-only transport disk for desktop boot.
test "$(blockdev --getsize64 /dev/vdc)" = 2889875456
test "$(dd if=/dev/vdc bs=1M count=1 status=none | sha256sum | cut -d' ' -f1)" = \
  30e14955ebf1352266dc2ff8067e68104607e750abb9d3b36582b8af909fcb58
dd if=/work/installed.img of=/dev/vdc bs=4M conv=fsync status=none
sync
umount /work
echo A32_INTEGRATED_INSTALL_PASS
poweroff -f
