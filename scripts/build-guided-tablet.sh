#!/bin/bash
set -euo pipefail
arch=$1
repo=/mnt/zuno
src=/alpha/$arch/desktop
out=/alpha/$arch/tablet-r4
(cd "$src" && sha256sum -c root.sha256)
mkdir -p "$out"
test ! -e "$out/root.squashfs"
w=$(mktemp -d)
mount -t tmpfs -o size=32M tmpfs "$w"
trap 'umount -R "$w"; rmdir "$w"' EXIT
mkdir "$w"/{base,upper,overlay,root,check}
mount -o ro,loop "$src/root.squashfs" "$w/base"
mount -t overlay overlay -o "lowerdir=$w/base,upperdir=$w/upper,workdir=$w/overlay" "$w/root"
for name in android-app android-window-layout start-android-settings; do
    install -m755 "$repo/config/app-profiles/$name" "$w/root/usr/lib/zunoos/$name"
done
printf 'desktop\n' > "$w/root/usr/lib/zunoos/device-form-factor"
mksquashfs "$w/root" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mount -o ro,loop "$out/root.tmp" "$w/check"
for name in android-app android-window-layout start-android-settings; do cmp "$repo/config/app-profiles/$name" "$w/check/usr/lib/zunoos/$name"; done
test "$(cat "$w/check/usr/lib/zunoos/device-form-factor")" = desktop
umount "$w/check"
mv "$out/root.tmp" "$out/root.squashfs"
(cd "$out" && sha256sum root.squashfs >root.sha256)
echo "ZUNO_TABLET_IMAGE_VERIFIED $arch"
