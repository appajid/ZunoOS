#!/bin/bash
# Isolated builder. The only writable target is an exclusive QCOW child.
set -euo pipefail
export LC_ALL=C
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
test "$(cat /sys/block/vdb/serial)" = z19-preview
test "$(blkid -s PARTLABEL -o value /dev/vdb5)" = ZUNO_ROOT_B
test "$(blkid -s PARTLABEL -o value /dev/vdb4)" = ZUNO_ROOT_A
test "$(blockdev --getsize64 /dev/vdb5)" = 1073741824
echo '@BROOT@  /dev/vdb5' | sha256sum -c -
echo '@AROOT@  /dev/vdb4' | sha256sum -c -
modprobe loop
modprobe squashfs
modprobe overlay
mkdir /run/z19
mount -t tmpfs -o size=850m tmpfs /run/z19
cd /run/z19
mkdir lower merged upper work view zuno-update-health.service.d
echo '@SCRIPT@' | base64 -d >install-confirmation.sh
drop=zuno-update-health.service.d/20-rauc-ready.conf
echo '@CONFIG@' | base64 -d >"$drop"
echo "@DIGEST@  $drop" | sha256sum -c -
mount -t squashfs -o ro /dev/vdb5 lower
test "$(cat lower/usr/lib/zunoos/system-version)" = 1.3.16
chmod --reference=lower upper
chown --reference=lower upper
mount -t overlay overlay -o "lowerdir=$PWD/lower,upperdir=$PWD/upper,workdir=$PWD/work" merged
sh ./install-confirmation.sh merged
test "$(find upper -type f -printf '%P\n')" = "etc/systemd/system/$drop"
test -z "$(find upper ! -type f ! -type d -print -quit)"
mksquashfs merged preview.sq -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress > /dev/null
mount -o loop,ro preview.sq view
diff -qr --no-dereference merged view
for tree in view merged; do
    (cd "$tree"; find . -xdev -printf '%P\t%m\t%U\t%G\t%y\0' | LC_ALL=C sort -z) > "$tree.meta"
done
cmp view.meta merged.meta
cmp "view/etc/systemd/system/$drop" "$drop"
size=$(stat -c %s preview.sq)
test "$size" -lt 1073741824
echo "PREVIEW_BYTES=$size"
sha256sum preview.sq
umount view merged lower
dd if=preview.sq of=/dev/vdb5 bs=4M conv=notrunc,fsync status=none
cmp -n "$size" preview.sq /dev/vdb5
echo '@AROOT@  /dev/vdb4' | sha256sum -c -
echo PREVIEW_DISK_VERIFIED
sync
