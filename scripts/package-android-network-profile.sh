#!/bin/bash
set -euo pipefail
arch=$1
base=/alpha/r3/$arch
out=/alpha/r4/$arch
work=$(mktemp -d)
mount -t tmpfs -o size=1024M tmpfs "$work"
trap 'umount -R "$work"; rmdir "$work"' EXIT
mkdir "$work"/{lower,upper,owork,merged}
mount -o loop,ro "$base/root.squashfs" "$work/lower"
mount -t overlay overlay -o "lowerdir=$work/lower,upperdir=$work/upper,workdir=$work/owork" "$work/merged"
r=$work/merged
sdk=/var/tmp/zuno-compiler.m4-$arch
mkdir -p "$sdk/src-desktop-profile-controls"
cp -R /mnt/zuno/controls/. "$sdk/src-desktop-profile-controls/"
chroot "$sdk" sh -ec 'cd /src-desktop-profile-controls && cargo test --offline --locked && cargo build --release --offline --locked'
install -m755 "$sdk/src-desktop-profile-controls/target/release/zuno-controls" "$r/usr/lib/zunoos/"
install -m644 "$out/android-kernel/vmlinuz" "$r/boot/vmlinuz-7.3.4-zuno-m12"
ln -f "$r/boot/vmlinuz-7.3.4-zuno-m12" "$r/boot/zuno-vmlinuz"
for platform in windows android; do ln -sf "../../r3/$arch/$platform.squashfs" "$out/$platform.squashfs"; done
mksquashfs "$r" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mv "$out/root.tmp" "$out/root.squashfs"
(cd "$out" && sha256sum root.squashfs windows.squashfs android.squashfs > candidate.sha256)
echo "ANDROID_NETWORK_ROOT_BUILT $arch"
