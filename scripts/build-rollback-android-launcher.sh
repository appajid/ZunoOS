#!/bin/bash
set -euo pipefail
arch=$1
work=$(mktemp -d)
mount -t tmpfs -o size=32M tmpfs "$work"
trap 'umount -R "$work"; rmdir "$work"' EXIT
mkdir "$work"/{original,upper,overlay,merged,check}
out=/alpha/$arch/candidate
mkdir -p "$out"
test ! -e "$out/root.squashfs"
mount -o ro,loop "/mnt/previous/$arch/root.squashfs" "$work/original"
chmod --reference="$work/original" "$work/upper"
chown --reference="$work/original" "$work/upper"
mount -t overlay overlay -o "lowerdir=$work/original,upperdir=$work/upper,workdir=$work/overlay" "$work/merged"
launcher=usr/lib/zunoos/start-android-settings
install -m755 /mnt/zuno/config/app-profiles/start-android-settings "$work/merged/$launcher"
exclusions=(--exclude=start-android-settings)
if [[ ${2:-} == with-systemui ]]; then
    android_pack=/alpha/$arch/android.squashfs
    pin=usr/lib/zunoos/android-pack.pin
    printf '%s %s\n' "$(sha256sum "$android_pack" | cut -d' ' -f1)" "$(stat -c %s "$android_pack")" > "$work/merged/$pin"
    exclusions+=(--exclude=android-pack.pin)
fi
mksquashfs "$work/merged" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mount -o ro,loop "$out/root.tmp" "$work/check"
cmp "/mnt/zuno/config/app-profiles/start-android-settings" "$work/check/$launcher"
if [[ ${2:-} == with-systemui ]]; then cmp "$work/merged/$pin" "$work/check/$pin"; fi
diff -qr --no-dereference "${exclusions[@]}" "$work/original" "$work/check"
for tree in original check; do
    (cd "$work/$tree" && find . -xdev -printf '%P\t%m\t%U\t%G\t%y\0' | LC_ALL=C sort -z) > "$work/$tree.meta"
done
cmp "$work/original.meta" "$work/check.meta"
test "$(cat "$work/check/usr/lib/zunoos/system-version")" = 1.3.1
umount "$work/check"
mv "$out/root.tmp" "$out/root.squashfs"
(cd "$out" && sha256sum root.squashfs > root.sha256)
echo "ANDROID_STARTUP_RECOVERY_ROOT_VERIFIED $arch"
