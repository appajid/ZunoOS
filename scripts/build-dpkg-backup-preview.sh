#!/bin/bash
# Runs in the isolated builder, on a newly created QCOW child of confirmed B.
set -euo pipefail
test "$(cat /sys/block/vdb/serial)" = dpkg-preview
test "$(blkid -s PARTLABEL -o value /dev/vdb5)" = ZUNO_ROOT_B
test "$(sha256sum /dev/vdb5 | cut -d' ' -f1)" = "$1"
arch=$2
version=$3
mkdir -p /run/dpkg-test
mount -t tmpfs -o size=1G tmpfs /run/dpkg-test
cd /run/dpkg-test
mkdir lower upper merged work check
mount -t squashfs -o ro /dev/vdb5 lower
chmod --reference=lower upper
chown --reference=lower upper
mount -t overlay overlay -o "lowerdir=$PWD/lower,upperdir=$PWD/upper,workdir=$PWD/work" merged
if [ "$version" = 1.3.16 ]; then
    test "$(cat lower/usr/lib/zunoos/system-version)" = 1.3.15
    echo "dcad5ae22ecb534b6562d40415b8ea592d3abd3835220b576a8a8420c3b1a8aa  lower/usr/lib/zunoos/android-app" | sha256sum -c
    echo "ea9fe28ce93fb6d41b189a4ae3f67496695c58d82a6dcb930221d6e5a0925b40  /input/android-app" | sha256sum -c
    install -o root -g root -m0755 /input/android-app merged/usr/lib/zunoos/android-app
    cmp /input/android-app merged/usr/lib/zunoos/android-app
    sha256sum merged/usr/lib/zunoos/{android-app,start-android-settings}
elif [ "$version" = 1.3.15 ]; then
    test "$(cat lower/usr/lib/zunoos/system-version)" = 1.3.14
    echo "0e74de2127e33efaa9a4b8f0d201358aca0a12696a2119e8acafd187c669b82c  lower/usr/lib/zunoos/android-app" | sha256sum -c
    for name in android-app start-android-settings; do
        test -f "lower/usr/lib/zunoos/$name"
        install -o root -g root -m0755 "/input/$name" "merged/usr/lib/zunoos/$name"
        cmp "/input/$name" "merged/usr/lib/zunoos/$name"
        sha256sum "merged/usr/lib/zunoos/$name"
    done
elif [ "$version" = 1.3.14 ]; then
    test "$(cat lower/usr/lib/zunoos/system-version)" = 1.3.13
    test -f lower/usr/lib/zunoos/zuno-shell
    install -o root -g root -m 0755 /input/zuno-shell merged/usr/lib/zunoos/zuno-shell
    cmp /input/zuno-shell merged/usr/lib/zunoos/zuno-shell
else
    test "$(cat lower/usr/lib/zunoos/system-version)" = 1.3.12
    sh /input/install.sh "$PWD/merged"
fi
if [ "$version" != 1.3.12 ]; then
    printf '%s\n' "$version" >merged/usr/lib/zunoos/system-version
fi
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
if [ "$version" != 1.3.12 ]; then
    bash /input/pack.sh "$arch" "$version"
fi
