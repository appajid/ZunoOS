#!/bin/bash
set -euo pipefail
arch=$1
out=/alpha/$arch/revision-2
mkdir -p "$out"
case "$arch" in
    amd64) pin=f3314f1f375bbd28ddcc5aad4f4fbd9ee52c374833b1d6658a1bc6f7fd701884 ;;
    arm64) pin=daa1f147ccd78d1f52b4691f2adfb04eafaa5933587012e78512a81a39668c0a ;;
    *) exit 2 ;;
esac
src=/mnt/previous/$arch/root.squashfs
echo "$pin  $src" | sha256sum -c -
w=$(mktemp -d)
mount -t tmpfs -o size=512M tmpfs "$w"
trap 'umount -R "$w"; rmdir "$w"' EXIT
mkdir "$w"/{lower,upper,work,root,verify}
mount -o ro,loop "$src" "$w/lower"
find "$w/lower/usr/lib/zunoos" -maxdepth 1 | grep -E 'android|windows|apk'
ls "$w/lower/etc/systemd/system/" | grep -E 'android|windows|apk'
cat "$w/lower/usr/lib/zunoos/"{android,windows}-pack.pin || :
ls -la "$w/lower/etc/systemd/system/zuno-windows@.service.d" || :
repo=/mnt/zuno
sdk=/var/tmp/zuno-compiler.m4-$arch
chmod --reference="$w/lower" "$w/upper"
mount -t overlay overlay -o "lowerdir=$w/lower,upperdir=$w/upper,workdir=$w/work" "$w/root"
test "$(cat "$w/root/usr/lib/zunoos/system-version")" = 1.3.9
test ! -e "$out/root.squashfs"
mkdir "$sdk/tmp/a4-shell" "$sdk/tmp/a4-controls"
cp -R "$repo/hardware-native/." "$sdk/tmp/a4-shell/"
cp -R "$repo/controls/src" "$repo/controls/Cargo.toml" "$repo/controls/Cargo.lock" "$sdk/tmp/a4-controls/"
chroot "$sdk" sh -ec 'cd /tmp/a4-controls && cargo test --offline --locked && cargo build --release --offline --locked'
chroot "$sdk" sh -ec 'cd /tmp/a4-shell && sh build.sh . /tmp/a4-out'
lib="$w/root/usr/lib/zunoos"
install -m755 "$sdk/tmp/a4-out/zuno-settings" "$lib/zuno-shell"
install -m755 "$sdk/tmp/a4-controls/target/release/zuno-controls" "$lib/zuno-controls"
install -m755 "$repo/scripts/windows-desktop.sh" "$lib/windows-desktop"
install -m755 "$repo/config/app-profiles/android-app" "$lib/android-app"
mksquashfs "$w/root" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mount -o loop,ro "$out/root.tmp" "$w/verify"
for f in zuno-shell zuno-controls android-app windows-desktop; do cmp "$lib/$f" "$w/verify/usr/lib/zunoos/$f"; done
umount "$w/verify"
mv "$out/root.tmp" "$out/root.squashfs"
(cd "$out" && sha256sum root.squashfs > root.sha256)
echo "A4_UNINSTALL_ROOT_VERIFIED $arch"
