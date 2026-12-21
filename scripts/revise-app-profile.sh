#!/bin/bash
set -euo pipefail
arch=$1
base=/alpha/$arch
out=/alpha/r2/$arch
mkdir -p "$out"
work=$(mktemp -d)
mount -t tmpfs -o size=2600M tmpfs "$work"
trap 'umount -R "$work"; rmdir "$work"' EXIT
mkdir "$work"/{lower,merged,upper,owork}
overlay_image() {
    mount -t squashfs -o loop,ro "$1" "$work/lower"
    mount -t overlay overlay -o "lowerdir=$work/lower,upperdir=$work/upper,workdir=$work/owork" "$work/merged"
}
close_layer() {
    umount "$work/merged" "$work/lower"
    # These are scratch trees within this job's private tmpfs.
    rm -rf "$work/upper" "$work/owork"
    mkdir "$work/upper" "$work/owork"
}
if [[ $arch = amd64 ]]; then
    overlay_image "$base/windows.squashfs"
    mkdir "$work/os"
    mount -o loop,ro "$base/root.squashfs" "$work/os"
    dll=usr/lib/x86_64-linux-gnu/wine/x86_64-windows/zlib1.dll
    install -m644 "$work/os/usr/x86_64-w64-mingw32/lib/zlib1.dll" "$work/merged/$dll"
    file "$work/merged/$dll"
    mksquashfs "$work/merged" "$out/windows.squashfs" -comp gzip -processors 2 -noappend -no-progress >/dev/null
    umount "$work/os"
    close_layer
else
    cp "$base/windows.squashfs" "$out/windows.squashfs"
fi
overlay_image "$base/root.squashfs"
r=$work/merged
printf '%s %s\n' "$(sha256sum "$out/windows.squashfs" | cut -d' ' -f1)" "$(stat -c %s "$out/windows.squashfs")" > "$r/usr/lib/zunoos/windows-pack.pin"
# Keep the original pack immutable. Apply the two reviewed Waydroid adaptations
# in the service's private mount namespace, using read-only files in the root.
mkdir "$work/android"
mount -o loop,ro "$base/android.squashfs" "$work/android"
python3 /mnt/zuno/config/app-profiles/adjust-waydroid.py "$work/android/usr/lib/waydroid" "$r/usr/lib/zunoos/android-adaptations"
install -m755 /mnt/zuno/config/app-profiles/start-android-settings "$r/usr/lib/zunoos/"
install -m644 /mnt/zuno/config/app-profiles/android-adaptations.conf "$r/etc/systemd/system/zuno-android-settings.service.d/adapt.conf" -D
mksquashfs "$r" "$out/root.squashfs" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
cp "$base/android.sha256" "$out/android-source.sha256"
sha256sum "$out/root.squashfs" "$out/windows.squashfs" > "$out/candidate.sha256"
echo "APP_PROFILE_R2_BUILT $arch"
