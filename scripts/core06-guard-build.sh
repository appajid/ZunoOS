#!/bin/bash
# For the disposable QEMU child only. Never mount the Personal partition.
set -euo pipefail
export LC_ALL=C
trap 'echo FAILED_LINE_$LINENO' ERR
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
test "$(cat /sys/block/vdb/serial)" = r3-guard-child
test "$(blkid -s LABEL -o value /dev/vdb3)" = ZUNOBOOT
modprobe squashfs
mkdir /run/guard
mount -t tmpfs -o size=700m tmpfs /run/guard
cd /run/guard
mkdir root boot
blockdev --setro /dev/vdb4
blockdev --setro /dev/vdb5
echo '@A_SHA@  /dev/vdb4' | sha256sum -c -
head -c @B_SIZE@ /dev/vdb5 | sha256sum | grep '^@B_SHA@  -$'
echo ROOT_INPUTS_OK
mount -t squashfs -o ro,nosuid,nodev,noexec /dev/vdb5 root
echo '@INIT@  root/boot/zuno-initrd' | sha256sum -c -
unmkinitramfs root/boot/zuno-initrd ir
ls -l root/boot/zuno-* ir/bin/sh
grep -nE 'roflag|checkfs|mount.*FSTYPE' ir/scripts/local
test ! -d ir/main
mount -t ext2 /dev/vdb3 boot
df -k boot
cfg=boot/grub/grub.cfg
grep -E '^linux |^initrd ' "$cfg"
grub-editenv boot/grub/grubenv list
test ! -e boot/zuno-guard-kernel
test ! -e boot/zuno-guard-initrd
cp root/boot/zuno-vmlinuz boot/zuno-guard-kernel
for pair in head:read sha256sum:hash; do
 tool=root/usr/bin/${pair%:*}
 dest=ir/scripts/zuno-${pair#*:}
 cp -L "$tool" "$dest"
 chmod 755 "$dest"
 cmp "$tool" "$dest"
done
umount root
mount -t squashfs -o ro,nosuid,nodev,noexec /dev/vdb4 root
echo '@INIT@  root/boot/zuno-initrd' | sha256sum -c -
cmp root/boot/zuno-vmlinuz boot/zuno-guard-kernel
umount root
base64 -d > ir/scripts/zuno-root-verify <<'SCRIPT'
@GUARD@
SCRIPT
chmod 755 ir/scripts/zuno-root-verify
echo '@SCRIPT_SHA@  ir/scripts/zuno-root-verify' | sha256sum -c -
python3 - <<'PATCH'
from pathlib import Path
p=Path('ir/scripts/local')
s=p.read_text()
call='checkfs "${ROOT}" root "${FSTYPE}"'
assert s.count(call)==1
replacement='''if ! /scripts/zuno-root-verify "$ROOT" "$FSTYPE" "$roflag"; then
        echo "ZUNO_ROOT BLOCKED before_mount=1" >/dev/console
        reboot -f
        while :; do sleep 1; done
    fi'''
p.write_text(s.replace(call,replacement))
p=Path('boot/grub/grub.cfg')
s=p.read_text()
for src,dst in [('($sysroot)/boot/zuno-vmlinuz','($bootstate)/zuno-guard-kernel'),('($sysroot)/boot/zuno-initrd','($bootstate)/zuno-guard-initrd')]:
    assert s.count(src)==1
    s=s.replace(src,dst)
p.write_text(s)
PATCH
(cd ir; find . -print0 | sort -z | cpio --quiet --reproducible -o -0 -H newc | gzip -n -6) > boot/zuno-guard-initrd
unmkinitramfs boot/zuno-guard-initrd verify
for f in scripts/local scripts/functions scripts/zuno-root-verify scripts/zuno-hash scripts/zuno-read;do cmp ir/$f verify/$f;done
sha256sum boot/zuno-guard-kernel boot/zuno-guard-initrd "$cfg" ir/scripts/local
stat -c 'GUARD_SIZE %s %n' boot/zuno-guard-kernel boot/zuno-guard-initrd
sync
umount boot
e2fsck -fn /dev/vdb3
echo GUARD_READY
