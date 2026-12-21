#!/bin/bash
set -euo pipefail
test "$1" = amd64
repo=/mnt/zuno
out=/alpha/amd64
sdk=/var/tmp/zuno-compiler.m4-amd64
src=/mnt/previous/amd64/candidate/root.squashfs
echo "2c6508d1d6a09b0e2c227e23482fb9743e00df0aa3d32ed644332915b3f2955b  $src" | sha256sum -c -
w=$(mktemp -d)
mount -t tmpfs -o size=256M tmpfs "$w"
trap 'umount -R "$w"; rmdir "$w"' EXIT
mkdir "$w"/{base,upper,overlay,root,check}
mount -o ro,loop "$src" "$w/base"
mount -t overlay overlay -o "lowerdir=$w/base,upperdir=$w/upper,workdir=$w/overlay" "$w/root"
root=$w/root
cp -R "$repo/hardware-native" "$sdk/src-guided-shell"
cp -R "$repo/controls" "$sdk/src-guided-controls"
chroot "$sdk" sh -ec 'cd /src-guided-controls && cargo test --offline --locked && cargo build --release --offline --locked'
chroot "$sdk" sh -ec 'cd /src-guided-shell && sh build.sh . /out-guided-shell'
install -m755 "$sdk/out-guided-shell/zuno-settings" "$root/usr/lib/zunoos/zuno-shell"
install -m755 "$sdk/src-guided-controls/target/release/zuno-controls" "$root/usr/lib/zunoos/zuno-controls"
install -m755 "$repo/scripts/windows-desktop.sh" "$root/usr/lib/zunoos/windows-desktop"
units="$root/etc/systemd/system"
install -m644 "$repo/config/hardware/zuno-windows@.service" "$units/"
mkdir -p "$units/zuno-windows@.service.d" "$units/zuno-session.service.d" "$root/var/lib/zuno-windows" "$root/usr/share/zunoos/windows"
install -m644 "$repo/config/app-profiles/7zip.conf" "$units/zuno-windows@.service.d/guided.conf"
printf '[Service]\nReadWritePaths=/run/zuno-7zip-inbox\n' > "$units/zuno-session.service.d/guided.conf"
printf 'd /run/zuno-7zip-inbox 0711 zuno root -\nd /state/zuno-windows 0700 zuno-windows zuno-windows -\n' > "$root/usr/lib/tmpfiles.d/zuno-guided-7zip.conf"
(cd /alpha/fixtures && echo '9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec  7z2606-x64.exe' | sha256sum -c -)
install -m644 /alpha/fixtures/7z2606-x64.exe "$root/usr/share/zunoos/windows/"
test ! -e "$out/root.squashfs"
mksquashfs "$root" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mount -o ro,loop "$out/root.tmp" "$w/check"
cmp "$sdk/out-guided-shell/zuno-settings" "$w/check/usr/lib/zunoos/zuno-shell"
cmp "$repo/scripts/windows-desktop.sh" "$w/check/usr/lib/zunoos/windows-desktop"
cmp /alpha/fixtures/7z2606-x64.exe "$w/check/usr/share/zunoos/windows/7z2606-x64.exe"
umount "$w/check"
mv "$out/root.tmp" "$out/root.squashfs"
(cd "$out" && sha256sum root.squashfs > root.sha256)
echo ZUNO_GUIDED_IMAGE_VERIFIED
