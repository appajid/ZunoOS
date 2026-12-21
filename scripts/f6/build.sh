#!/bin/bash
# Only for the disposable, networkless F6 builder and its dedicated QCOW child.
set -euo pipefail
trap 'echo BUILD_FAILED_LINE_$LINENO' ERR
test "$(cat /sys/block/vdb/serial)" = f6-preview
test "$(blkid -s PARTLABEL -o value /dev/vdb5)" = ZUNO_ROOT_B
test "$(sha256sum /dev/vdb5 | cut -d" " -f1)" = "$1"
mkdir -p /run/fex /state
mount -t tmpfs -o size=1G tmpfs /run/fex
mount -t tmpfs -o size=128M tmpfs /state
cd /run/fex
mkdir base wine extra combined lower upper merged work check
mount -t squashfs -o ro /dev/vdc wine
mount -t squashfs -o ro /dev/vdd base
bash /input/libs.sh
install -D -m755 /input/wineserver64 extra/usr/lib/wine/wineserver64
install -d extra/zuno/bin
install -m755 /input/FEX /input/FEXServer extra/zuno/bin/
install -m644 /input/{compact.sh,windows-desktop,zram.ko} extra/zuno/
mount -t overlay overlay -o "ro,lowerdir=$PWD/extra:$PWD/wine:/state/fex-libs" combined
pack=/out/zuno-fex-wine-1-arm64.squashfs
mksquashfs combined "$pack" -all-root -comp gzip -Xcompression-level 4 -processors 3 -noappend -no-progress > /dev/null
mount -t squashfs -o loop,ro "$pack" check
diff -qr --no-dereference combined check
cmp /input/wineserver64 check/usr/lib/wine/wineserver64
test -x check/usr/lib/wine/wine64
umount check combined wine base
sha256sum "$pack"
mount -t squashfs -o ro /dev/vdb5 lower
chmod --reference=lower upper
mount -t overlay overlay -o "lowerdir=$PWD/lower,upperdir=$PWD/upper,workdir=$PWD/work" merged
lib=merged/usr/lib/zunoos
test "$(cat "$lib/system-version")" = 1.3.16
if grep -Eq '^(zuno-windows:|[^:]*:[^:]*:992:)' merged/etc/passwd; then exit 71; fi
echo 'zuno-windows:!:992:65534:Windows applications:/state/zuno-windows:/usr/sbin/nologin' >>merged/etc/passwd
install -m755 /input/zuno-{controls,shell} "$lib/"
install -m755 /input/runtime "$lib/fex-runtime"
echo "$(sha256sum "$pack" | cut -d' ' -f1) $(stat -c %s "$pack")" >"$lib/fex-wine.pin"
echo 'F6 ARM64 development preview' >"$lib/f6-preview"
units=merged/etc/systemd/system
install -m644 /input/fex-windows@.service "$units/zuno-windows@.service"
install -m644 /input/zuno-fex.service "$units/"
mkdir -p "$units/zuno-session.service.d"
printf '[Unit]\nWants=zuno-fex.service\nAfter=zuno-fex.service\n[Service]\nReadWritePaths=-/run/zuno-7zip-inbox\n' > "$units/zuno-session.service.d/fex.conf"
mksquashfs merged /out/preview.squashfs -comp gzip -Xcompression-level 1 -processors 3 -noappend -no-progress > /dev/null
mount -o loop,ro /out/preview.squashfs check
diff -qr --no-dereference merged check
cmp "$lib/fex-wine.pin" check/usr/lib/zunoos/fex-wine.pin
sha256sum /out/preview.squashfs
size=$(stat -c %s /out/preview.squashfs)
test "$size" -lt "$(blockdev --getsize64 /dev/vdb5)"
umount check merged lower
dd if=/out/preview.squashfs of=/dev/vdb5 bs=4M conv=notrunc,fsync status=none
cmp -n "$size" /out/preview.squashfs /dev/vdb5
sync
sha256sum /dev/vdb5
