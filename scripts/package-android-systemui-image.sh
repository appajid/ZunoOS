#!/bin/bash
set -euo pipefail
arch=$1
out=/alpha/$arch
tmp=$(mktemp -d)
trap 'umount -R "$tmp"; rmdir "$tmp"' EXIT
mount -t tmpfs -o size=32M tmpfs "$tmp"
mkdir "$tmp"/{original,new_system,pack_check}
(cd "$out/image" && sha256sum -c system.sha256)
mount -o ro,noload,loop "$out/image/system.img" "$tmp/new_system"
(cd "$tmp/new_system/system/system_ext/priv-app/SystemUI" && sha256sum -c "$out/image/systemui.sha256")
umount "$tmp/new_system"
mount -o ro,loop "/mnt/previous/$arch/android.squashfs" "$tmp/original"
system=usr/share/waydroid-extra/images/system.img
mount --bind "$out/image/system.img" "$tmp/original/$system"
test ! -e "$out/android.squashfs"
mksquashfs "$tmp/original" "$out/android.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mount -o ro,loop "$out/android.tmp" "$tmp/pack_check"
cmp "$out/image/system.img" "$tmp/pack_check/$system"
diff -qr --no-dereference "$tmp/original" "$tmp/pack_check"
umount "$tmp/pack_check"
mv "$out/android.tmp" "$out/android.squashfs"
bash /mnt/zuno/scripts/build-rollback-android-launcher.sh "$arch" with-systemui
