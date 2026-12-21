#!/bin/bash
# Runs in the isolated builder, on a newly created QCOW child of confirmed B.
set -euo pipefail
test "$(cat /sys/block/vdb/serial)" = f8-preview
test "$(blkid -s PARTLABEL -o value /dev/vdb5)" = ZUNO_ROOT_B
test "$(sha256sum /dev/vdb5 | cut -d' ' -f1)" = "$1"
arch=arm64
version=1.3.17
mkdir -p /run/dpkg-test
mount -t tmpfs -o size=1G tmpfs /run/dpkg-test
cd /run/dpkg-test
mkdir lower upper merged work check
mount -t squashfs -o ro /dev/vdb5 lower
chmod --reference=lower upper
chown --reference=lower upper
mount -t overlay overlay -o "lowerdir=$PWD/lower,upperdir=$PWD/upper,workdir=$PWD/work" merged
test "$(blkid -s PARTLABEL -o value /dev/vdb4)" = ZUNO_ROOT_A
lib=merged/usr/lib/zunoos
test "$(cat "$lib/system-version")" = 1.3.16
test -x "$lib/fex-manage"
grep -qx 'F7 ARM64 development preview' "$lib/f7-preview"
grep -qx '99bcab9c465461ab9c6c7acf151308e93ad3efcea8c9ec26265f29b238ec3cba 244355072' "$lib/fex-wine.pin"
mv "$lib/f7-preview" "$lib/f8-preview"
echo 'F8 ARM64 development preview' >"$lib/f8-preview"
echo "$version" >"$lib/system-version"
sha256sum "$lib"/{zuno-shell,zuno-controls,fex-manage,fex-wine.pin}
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
test "$size" -lt "$(blockdev --getsize64 /dev/vdb4)"
umount check merged lower
dd if=/out/preview.squashfs of=/dev/vdb4 bs=4M conv=notrunc,fsync status=none
cmp -n "$size" /out/preview.squashfs /dev/vdb4
sync
sha256sum /dev/vdb4 /dev/vdb5
bash /input/pack.sh "$arch" "$version"
