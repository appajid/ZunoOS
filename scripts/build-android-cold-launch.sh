#!/bin/bash
set -euo pipefail
arch=$1
repo=/mnt/zuno
src=/mnt/previous/$arch/${2:-tablet-r4}
out=/alpha/$arch/${3:-cold-r2}
if [ -f "$src/root.sha256" ]; then
    (cd "$src" && sha256sum -c root.sha256)
else
    (cd "$src" && grep '  root.squashfs$' artifacts.sha256 | sha256sum -c -)
fi
mkdir -p "$out"
test ! -e "$out/root.squashfs"
w=$(mktemp -d)
mount -t tmpfs -o size=32M tmpfs "$w"
trap 'umount -R "$w"; rmdir "$w"' EXIT
mkdir "$w"/{base,upper,overlay,root,check}
mount -o ro,loop "$src/root.squashfs" "$w/base"
mount -t overlay overlay -o "lowerdir=$w/base,upperdir=$w/upper,workdir=$w/overlay" "$w/root"
helpers=(android-app start-android-settings)
if [ "${3:-}" = cold-r12 ]; then helpers+=(android-window-layout android-launch-readahead); fi
if [ "${3:-}" = cold-r11 ]; then
    helpers+=(prepare-android-art)
    lib="$w/root/usr/lib/zunoos"
    (cd "$lib" && sha256sum android-pack.verity) | cat - "$repo/config/app-profiles/prepare-android-art" "$repo/config/app-profiles/android-app" | sha256sum | cut -d' ' -f1 > "$lib/android-art-id"
    unit=etc/systemd/system/zuno-android-optimize.service
    install -m644 "$repo/config/app-profiles/zuno-android-optimize.service" "$w/root/$unit"
fi
if [ "${3:-}" = cold-r16 ]; then
    # Retain the complete qualified r15 desktop runtime.
    helpers=(prepare-android-art)
fi
if [ "${3:-}" = cold-r13 ] || [ "${3:-}" = cold-r16 ]; then
    if [ "${3:-}" = cold-r13 ]; then helpers+=(prepare-android-art); fi
    lib="$w/root/usr/lib/zunoos"
    install -m644 "$repo/config/app-profiles/android-art-boot-packages" "$lib/android-art-boot-packages"
    if [ "${3:-}" = cold-r16 ]; then
        cat "$repo/config/app-profiles/android-art-startup-services" >> "$lib/android-art-boot-packages"
    fi
    sha256sum "$lib/android-pack.verity" "$repo/config/app-profiles/prepare-android-art" "$lib/android-art-boot-packages" | awk '{print $1}' | sha256sum | cut -d' ' -f1 > "$lib/android-art-id"
fi
for name in "${helpers[@]}"; do
    install -m755 "$repo/config/app-profiles/$name" "$w/root/usr/lib/zunoos/$name"
done
mksquashfs "$w/root" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mount -o ro,loop "$out/root.tmp" "$w/check"
if [ "${3:-}" = cold-r11 ]; then cmp "$w/check/$unit" "$repo/config/app-profiles/zuno-android-optimize.service"; fi
if [ "${3:-}" = cold-r13 ]; then cmp "$w/check/usr/lib/zunoos/android-art-boot-packages" "$repo/config/app-profiles/android-art-boot-packages"; fi
if [ "${3:-}" = cold-r16 ]; then
    cat "$repo/config/app-profiles/android-art-boot-packages" "$repo/config/app-profiles/android-art-startup-services" | cmp - "$w/check/usr/lib/zunoos/android-art-boot-packages"
fi
for name in "${helpers[@]}"; do cmp "$repo/config/app-profiles/$name" "$w/check/usr/lib/zunoos/$name"; done
test "$(cat "$w/check/usr/lib/zunoos/device-form-factor")" = desktop
umount "$w/check"
mv "$out/root.tmp" "$out/root.squashfs"
(cd "$out" && sha256sum root.squashfs >root.sha256)
echo "ZUNO_COLD_IMAGE_VERIFIED $arch"
