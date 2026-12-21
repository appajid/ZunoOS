#!/bin/bash
set -euo pipefail
arch=$1
case "$arch" in amd64|arm64) ;; *) exit 64;; esac
repo=/mnt/zuno
out=/alpha/$arch/desktop
mkdir -p "$out"
sdk=/var/tmp/zuno-compiler.m4-$arch
src=/mnt/previous/$arch/candidate/root.squashfs
expected=0577f4b687b68c3f5804dd9e53f0698ade901bb0f6cde9df93e7391df297155e
if [ "$arch" = amd64 ]; then src=/mnt/7zip/amd64/root.squashfs; expected=a5927aeef8f80802e7a2f7cd6406df6ceeddf8b5f27a50ae6c75c249ec39314b; fi
echo "$expected  $src" | sha256sum -c -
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
units="$root/etc/systemd/system"
install -m644 "$repo/config/app-profiles/zuno-apk@.service" "$units/"
for asset in android-app android-window-layout; do install -m755 "$repo/config/app-profiles/$asset" "$root/usr/lib/zunoos/$asset"; done
printf 'desktop\n' > "$root/usr/lib/zunoos/device-form-factor"
install -m755 "$repo/config/app-profiles/start-android-settings" "$root/usr/lib/zunoos/start-android-settings"
mkdir -p "$units/zuno-session.service.d"
printf '[Service]\nReadWritePaths=/run/zuno-apk-inbox\n' > "$units/zuno-session.service.d/apk.conf"
printf 'd /run/zuno-apk-inbox 0700 zuno zuno -\n' > "$root/usr/lib/tmpfiles.d/zuno-guided-apk.conf"
test ! -e "$out/root.squashfs"
mksquashfs "$root" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mount -o ro,loop "$out/root.tmp" "$w/check"
cmp "$sdk/out-guided-shell/zuno-settings" "$w/check/usr/lib/zunoos/zuno-shell"
cmp "$repo/config/app-profiles/android-app" "$w/check/usr/lib/zunoos/android-app"
umount "$w/check"
mv "$out/root.tmp" "$out/root.squashfs"
(cd "$out" && sha256sum root.squashfs > root.sha256)
echo ZUNO_GUIDED_IMAGE_VERIFIED
