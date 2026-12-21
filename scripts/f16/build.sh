#!/bin/bash
# Runs in the isolated builder, on a newly created QCOW child of confirmed F15 A.
set -euo pipefail
trap 'echo FAILED_LINE_$LINENO' ERR
test "$(cat /sys/block/vdb/serial)" = f16-preview
test "$(blkid -s PARTLABEL -o value /dev/vdb4)" = ZUNO_ROOT_A
test "$(sha256sum /dev/vdb4 | cut -d' ' -f1)" = "$1"
arch=arm64
version=1.3.18
mkdir -p /run/dpkg-test
mount -t tmpfs -o size=1G tmpfs /run/dpkg-test
cd /run/dpkg-test
mkdir lower upper merged work check
mount -t squashfs -o ro /dev/vdb4 lower
chmod --reference=lower upper
chown --reference=lower upper
mount -t overlay overlay -o "lowerdir=$PWD/lower,upperdir=$PWD/upper,workdir=$PWD/work" merged
test "$(blkid -s PARTLABEL -o value /dev/vdb5)" = ZUNO_ROOT_B
lib=merged/usr/lib/zunoos
test "$(cat "$lib/system-version")" = 1.3.17
test -x "$lib/fex-manage"
test -x "$lib/f15-editor"
grep -Fxq 'ReadOnlyPaths=-/state/zuno-windows/prefix' merged/etc/systemd/system/zuno-npp@.service
echo 'eef45980d5168d2cc976de6a1c9d066f04a89c4bb677dfff5d66b9dfcc8e5b67  /dev/vdb5' | sha256sum -c -
grep -qx 'F15 unsigned ARM64 development preview' "$lib/f15-preview"
grep -qx '99bcab9c465461ab9c6c7acf151308e93ad3efcea8c9ec26265f29b238ec3cba 244355072' "$lib/fex-wine.pin"
mv "$lib/f15-preview" "$lib/f16-preview"
echo 'F16 ARM64 QEMU candidate' >"$lib/f16-preview"
echo "$version" >"$lib/system-version"
sha256sum "$lib"/{zuno-shell,zuno-controls,fex-manage,fex-wine.pin,f15-editor}
mksquashfs merged /out/preview.squashfs -comp gzip -Xcompression-level 1 -processors 3 -noappend -no-progress > /dev/null
mount -o loop,ro /out/preview.squashfs check
diff -qr --no-dereference merged check
for tree in merged check; do
    (cd "$tree"; find . -xdev -printf '%P\t%m\t%U\t%G\t%y\0' | LC_ALL=C sort -z) > "$tree.meta"
done
cmp merged.meta check.meta
test "$(cat check/usr/lib/zunoos/system-version)" = "$version"
sha256sum /out/preview.squashfs
size=$(stat -c %s /out/preview.squashfs)
test "$size" -lt "$(blockdev --getsize64 /dev/vdb5)"
umount check merged lower
dd if=/out/preview.squashfs of=/dev/vdb5 bs=4M conv=notrunc,fsync status=none
cmp -n "$size" /out/preview.squashfs /dev/vdb5
sync
sha256sum /dev/vdb5 /dev/vdb4
bash /input/pack.sh "$arch" "$version"
