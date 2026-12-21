#!/bin/bash
# Test children only. Never used when building a package.
set -euo pipefail
export LC_ALL=C
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
mkdir /run/faults
mount -t tmpfs -o size=768m tmpfs /run/faults
cd /run/faults
mkdir root
for pair in b:damaged c:missing d:incomplete e:status8 f:status4; do
 letter=${pair%:*}
 mode=${pair#*:}
 dev=/dev/vd${letter}3
 test "$(cat /sys/block/vd$letter/serial)" = "child-$mode"
 test "$(blockdev --getro "$dev")" = 0
 test "$(blkid -s LABEL -o value "$dev")" = C2ROOT
 if findmnt -rn -S "$dev"; then exit 11; fi
 echo "FAULT_CHILD $mode"
 if [ "$mode" = damaged ]; then
    free=$(dumpe2fs -h "$dev" 2>/dev/null | awk '/^Free inodes:/{print $3}')
    test "$free" -gt 1
    debugfs -w -R "set_super_value free_inodes_count $((free-1))" "$dev"
    sync
    rc=0
    e2fsck -fn "$dev" > damage.log 2>&1 || rc=$?
    cat damage.log
    grep -F 'Free inodes count wrong' damage.log
    echo DAMAGE_EXIT=$rc
    continue
 fi
 mount -t ext4 "$dev" root
 f=root/boot/initrd.img
 echo "@INIT@  $f"|sha256sum -c
 if [ "$mode" = missing ]; then
    unmkinitramfs "$f" ir
    test "$(readlink ir/sbin)" = usr/sbin
    test "$(readlink ir/usr/sbin/fsck.ext4)" = e2fsck
    echo '@GUARD@  ir/scripts/zuno-rescue-root-check' | sha256sum -c
    (cd ir; find . ! -path './usr/sbin/fsck.ext4' -print0 | sort -z | cpio --quiet --reproducible -o -0 -H newc | gzip -n -3) > omit.img
    unmkinitramfs omit.img absent
    test ! -e absent/usr/sbin/fsck.ext4 && test ! -L absent/usr/sbin/fsck.ext4 || exit 17
    cmp absent/scripts/zuno-rescue-root-check ir/scripts/zuno-rescue-root-check
    cat omit.img >"$f"
 else
    mkdir -p "$mode/usr/sbin"
    tool=$mode/usr/sbin/fsck.ext4
    if [ "$mode" = incomplete ]; then
      printf '#!/bin/sh\necho "e2fsck 1.47.2 (1-Jan-2025)"\necho "Pass 1: Checking inodes, blocks, and sizes"\nexit 0\n' >"$tool"
    else
      printf '#!/bin/sh\necho "FAULT_INJECTED_%s"\nexit %s\n' "$mode" "${mode#status}" >"$tool"
    fi
    chmod 755 "$tool"
    bytes=$(stat -c %s "$f")
    pad=$(( (4 - bytes % 4) % 4 ))
    if [ "$pad" != 0 ]; then head -c "$pad" /dev/zero >>"$f"; fi
    (cd "$mode"; printf 'usr/sbin/fsck.ext4\n' | cpio --quiet -o -H newc) >>"$f"
 fi
 sync
 umount root
done
echo FAULT_COPIES_READY
