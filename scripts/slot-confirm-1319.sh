#!/bin/bash
# Called only with a new Seagate child and an empty artifact directory.
set -euo pipefail
export LC_ALL=C
trap 'echo FAILED_LINE_$LINENO' ERR
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
test "$(cat /sys/block/vdb/serial)" = slot1319
test "$(blkid -s PARTLABEL -o value /dev/vdb5)" = ZUNO_ROOT_B
test "$(blkid -s PARTLABEL -o value /dev/vdb4)" = ZUNO_ROOT_A
test "$(blockdev --getsize64 /dev/vdb4)" = 1073741824
echo '@BROOT@  /dev/vdb5' | sha256sum -c -
echo '@AROOT@  /dev/vdb4' | sha256sum -c -
head -c @B_BYTES@ /dev/vdb5 | sha256sum | grep '^@B_HASH@ '
modprobe loop
modprobe squashfs
modprobe overlay
mkdir -p /run/dpkg-test /out
mount -t tmpfs -o size=1300m tmpfs /run/dpkg-test
mount -t 9p -o trans=virtio out /out
cd /run/dpkg-test
mkdir lower merged upper work view zuno-update-health.service.d
echo '@SCRIPT@' | base64 -d >install-confirmation.sh
drop=zuno-update-health.service.d/20-rauc-ready.conf
echo '@CONFIG@' | base64 -d >"$drop"
echo "@DIGEST@  $drop" | sha256sum -c -
mount -t squashfs -o ro /dev/vdb5 lower
ver=usr/lib/zunoos/system-version
test "$(cat lower/$ver)" = 1.3.16
test ! -L lower/$ver
chmod --reference=lower upper
chown --reference=lower upper
mount -t overlay overlay -o "lowerdir=$PWD/lower,upperdir=$PWD/upper,workdir=$PWD/work" merged
sh ./install-confirmation.sh merged
echo 1.3.19 >merged/$ver
test "$(find upper -type f -printf '%P\n' | sort)" = "$(printf '%s\n' "etc/systemd/system/$drop" "$ver")"
test -z "$(find upper ! -type f ! -type d -print -quit)"
mksquashfs merged /out/preview.squashfs -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mount -o loop,ro /out/preview.squashfs view
diff -qr --no-dereference merged view
for tree in view merged; do
    (cd "$tree"; find . -xdev -printf '%P\t%m\t%U\t%G\t%y\0' | sort -z) > "$tree.meta"
done
cmp view.meta merged.meta
cmp "view/etc/systemd/system/$drop" "$drop"
test "$(cat view/$ver)" = 1.3.19
sha256sum /out/preview.squashfs
size=$(stat -c %s /out/preview.squashfs)
test "$size" -lt 1073741824
umount view merged lower
# Zero the unused tail only on the newly created, serial-checked test child.
dd if=/out/preview.squashfs of=/dev/vdb4 bs=4M conv=notrunc,fsync status=none
dd if=/dev/zero of=/dev/vdb4 bs=1M seek="$size" count="$((1073741824-size))" oflag=seek_bytes iflag=count_bytes conv=notrunc,fsync status=none
cmp -n "$size" /out/preview.squashfs /dev/vdb4
sha256sum /dev/vdb4
echo '@BROOT@  /dev/vdb5' | sha256sum -c -
mkdir /run/boot
p=$(blkid -t LABEL=ZUNOBOOT -o device /dev/vdb*)
test -b "$p"
mount "$p" /run/boot
envfile=/run/boot/grub/grubenv
grub-editenv "$envfile" list | grep -Fx 'ORDER=B A'
grub-editenv "$envfile" list | grep -Fx 'B_OK=1'
grub-editenv "$envfile" set 'ORDER=A B' A_TRY=0 A_OK=1 B_TRY=0
grub-editenv "$envfile" list
umount /run/boot
echo '@PACK@' | base64 -d > pack.sh
bash pack.sh @ARCH@ 1.3.19
sync
unsquashfs -cat /out/construction.raucb rootfs.squashfs | sha256sum | grep "^$(sha256sum /out/preview.squashfs | cut -c1-64) "
echo SLOT1319_READY
