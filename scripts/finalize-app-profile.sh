#!/bin/bash
set -euo pipefail
arch=$1
repo=/mnt/zuno
base=/alpha/r2/$arch
out=/alpha/r3/$arch
work=$(mktemp -d)
mount -t tmpfs -o size=1500M tmpfs "$work"
trap 'umount -R "$work"; rmdir "$work"' EXIT
mkdir "$work"/{lower,upper,owork,merged}
mount -t squashfs -o loop,ro "$base/root.squashfs" "$work/lower"
mount -t overlay overlay -o "lowerdir=$work/lower,upperdir=$work/upper,workdir=$work/owork" "$work/merged"
r=$work/merged
sdk=/var/tmp/zuno-compiler.m4-$arch
if [[ $arch = amd64 ]]; then
    mkdir -p "$sdk/src-desktop-app-profile"
    cp -R "$repo/compatibility/." "$sdk/src-desktop-app-profile/"
    chroot "$sdk" sh -ec 'cd /src-desktop-app-profile && cargo test --offline --locked && cargo build --offline --release --locked'
    install -m755 "$sdk/src-desktop-app-profile/target/release/zuno-compat" "$r/usr/lib/zunoos/"
fi
install -m755 "$repo/config/app-profiles/start-android-settings" "$r/usr/lib/zunoos/"
install -m644 "$repo/config/app-profiles/zuno-android-settings.service" "$r/etc/systemd/system/"
rm -f "$r/etc/systemd/system/zuno-android-settings.service.d/adapt.conf"
cp "$base/windows.squashfs" "$out/windows.squashfs"
for platform in android windows; do
    pack="$out/$platform.squashfs"
    test -s "$pack"
    printf '%s %s\n' "$(sha256sum "$pack" | cut -d' ' -f1)" "$(stat -c %s "$pack")" > "$r/usr/lib/zunoos/$platform-pack.pin"
done
mksquashfs "$r" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mv "$out/root.tmp" "$out/root.squashfs"
(cd "$out" && sha256sum root.squashfs windows.squashfs android.squashfs > candidate.sha256)
echo "APP_PROFILE_FINAL_BUILT $arch"
