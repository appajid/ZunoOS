#!/bin/bash
# Disposable clean R2 child only. Export the patched A root for future installer qualification.
set -euo pipefail
trap 'echo FAILED_LINE_$LINENO' ERR
export LC_ALL=C
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
test "$(cat /sys/block/vdb/serial)" = memory-child
test "$(cat /sys/block/vdc/serial)" = updater-tar
d=/dev/vdb4
test "$(blkid -s PARTLABEL -o value "$d")" = ZUNO_ROOT_A
test "$(blockdev --getsize64 "$d")" = 1073741824
echo '@BASE@  /dev/vdb4' | sha256sum -c -
echo '@OTHER@  /dev/vdb5' | sha256sum -c -
modprobe loop
modprobe overlay
modprobe squashfs
mkdir -p /run/slotmem /out
mount -t tmpfs -o size=512m tmpfs /run/slotmem
mount -t 9p -o trans=virtio out /out
cd /run/slotmem
tar -xf /dev/vdc zuno-update install.sh
echo '@NEW@  zuno-update' | sha256sum -c -
echo '@HELPER@  install.sh' | sha256sum -c -
mkdir lower upper work merged view
mount -t squashfs -o ro "$d" lower
u=usr/lib/zunoos/zuno-update
test "$(cat lower/usr/lib/zunoos/system-version)" = 1.3.10
echo "@OLD@  lower/$u" | sha256sum -c -
chmod --reference=lower upper
chown --reference=lower upper
mount -t overlay overlay -o "lowerdir=$PWD/lower,upperdir=$PWD/upper,workdir=$PWD/work" merged
sh install.sh merged zuno-update
test "$(find upper ! -type d -printf '%P\n')" = "$u"
mksquashfs merged /out/trial.squashfs -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mount -o loop,ro /out/trial.squashfs view
diff -qr --no-dereference merged view
for tree in view lower; do
    (cd "$tree"; find . -xdev -printf '%P\t%m\t%U\t%G\t%y\0' | sort -z) > "$tree.meta"
done
cmp lower.meta view.meta
cmp "view/$u" zuno-update
size=$(stat -c %s /out/trial.squashfs)
test "$size" -lt 1073741824
sha256sum /out/trial.squashfs
umount view merged lower
dd if=/out/trial.squashfs of="$d" bs=4M conv=notrunc,fsync status=none
dd if=/dev/zero of="$d" bs=1M seek="$size" count="$((1073741824-size))" oflag=seek_bytes iflag=count_bytes conv=notrunc,fsync status=none
cmp -n "$size" /out/trial.squashfs "$d"
echo '@OTHER@  /dev/vdb5' | sha256sum -c -
sync
echo UPDATER_ONLY_ROOT_OK
