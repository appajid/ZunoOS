#!/bin/bash
set -euo pipefail
arch=$1
case "$arch" in amd64) karch=x86; image=arch/x86/boot/bzImage; target=bzImage;; arm64) karch=arm64; image=arch/arm64/boot/Image; target=Image;; *) exit 64;; esac
base=/alpha/r4/$arch
out=/alpha/r8/$arch
sdk=/var/tmp/zuno-compiler.m4-arm64
obj=/kernel734-out-$arch
pkg=/profile-modules-$arch
ver=7.3.4-zuno-m12
mkdir -p "$out" "$sdk$pkg"
mountpoint -q "$sdk/proc" || mount -t proc proc "$sdk/proc"
if ! cmp -s "$base/android-kernel/config" "$sdk$obj/.config"; then cp "$base/android-kernel/config" "$sdk$obj/.config"; fi
( cd /alpha/driver-sources && sha256sum -c SHA256SUMS )
cp /alpha/driver-sources/virtgpu_kms.c "$sdk/zuno-kernel734/drivers/gpu/drm/virtio/virtgpu_kms.c"
if [[ $arch = amd64 ]]; then cp /alpha/driver-sources/lpc_ich.c "$sdk/zuno-kernel734/drivers/mfd/lpc_ich.c"; fi
chroot "$sdk" make -s -C /zuno-kernel734 O="$obj" ARCH="$karch" LLVM=-19 -j3 "$target" modules
chroot "$sdk" make -s -C /zuno-kernel734 O="$obj" ARCH="$karch" LLVM=-19 INSTALL_MOD_PATH="$pkg" INSTALL_MOD_STRIP=1 modules_install
if [[ $arch = amd64 ]]; then
    # The RC2 suspend-enabled LPC driver is an external module in this profile.
    ext=/app-profile-lpc
    mkdir -p "$sdk$ext" "$sdk$pkg/lib/modules/$ver/updates/zuno-m13"
    cp /alpha/driver-sources/lpc_ich.c "$sdk$ext/"
    printf 'obj-m := lpc_ich.o\n' > "$sdk$ext/Makefile"
    chroot "$sdk" make -s -C /zuno-kernel734 O="$obj" ARCH=x86 LLVM=-19 M="$ext" modules
    chroot "$sdk" llvm-strip-19 --strip-debug "$ext/lpc_ich.ko"
    chroot "$sdk" "$obj/scripts/sign-file" sha256 "$obj/certs/signing_key.pem" "$obj/certs/signing_key.x509" "$ext/lpc_ich.ko"
    cp "$sdk$ext/lpc_ich.ko" "$sdk$pkg/lib/modules/$ver/updates/zuno-m13/"
fi
test "$(cat "$sdk$obj/include/config/kernel.release")" = "$ver"
work=$(mktemp -d)
mount -t tmpfs -o size=1800M tmpfs "$work"
trap 'umount -R "$work"; rmdir "$work"' EXIT
mkdir "$work"/{lower,merged,upper,owork}
mount -o loop,ro "$base/root.squashfs" "$work/lower"
mount -t overlay overlay -o "lowerdir=$work/lower,upperdir=$work/upper,workdir=$work/owork" "$work/merged"
r=$work/merged
modules=$r/usr/lib/modules/$ver
# Replace the staged tree as a unit. A module can become builtin between configurations.
# Keeping an obsolete .ko permits depmod to generate an incorrect dependency.
rm -rf "$modules"
mkdir -p "$modules"
cp -a "$sdk$pkg/lib/modules/$ver/." "$modules/"
rm -f "$modules/build" "$modules/source"
cp "$sdk$obj/$image" "$r/boot/vmlinuz-$ver"
ln -f "$r/boot/vmlinuz-$ver" "$r/boot/zuno-vmlinuz"
cp "$sdk$obj/.config" "$r/boot/config-$ver"
cp "$sdk$obj/System.map" "$r/boot/System.map-$ver"
chroot "$r" depmod "$ver"
# Keep the qualified initramfs scripts and the exact early driver shortlist.
ir="$work/ir"; mkdir "$ir"
unmkinitramfs "$r/boot/zuno-initrd" "$ir"
core=$ir; if test -d "$ir/main"; then core=$ir/main; fi
imod=$(find "$core" -type d -name "$ver" -print -quit)
test -n "$imod"
{
    find "$imod" -type f -name '*.ko*' -printf '%f\n' | sed 's/\.ko.*//'
    printf '%s\n' virtio_pci virtio_blk virtio_console squashfs ext4 dm_crypt dm_mod xts 9pnet_virtio 9p
} | sort -u > "$work/names"
while read -r name; do modprobe --show-depends -d "$r" -S "$ver" "$name"; done < "$work/names" > "$out/module-closure.txt"
rm -rf "$imod"
mkdir -p "$imod"
while read -r action path rest; do
    test "$action" = insmod || continue
    rel=${path#*/modules/"$ver"/}
    install -D -m644 "$modules/$rel" "$imod/$rel"
done < "$out/module-closure.txt"
cp "$modules"/modules.{builtin,builtin.modinfo,order} "$imod/"
depmod -b "$core" "$ver"
modprobe --show-depends -d "$core" -S "$ver" dm_crypt
archive=$work/initrd
: > "$archive"
if test -d "$ir/main"; then
    for early in "$ir"/early*; do
       test ! -d "$early" || (cd "$early" && find . -print0 | cpio --quiet -o --null -H newc) >> "$archive"
    done
fi
(cd "$core" && find . -print0 | cpio --quiet -o --null -H newc | gzip -5) >> "$archive"
install -m644 "$archive" "$r/boot/initrd.img-$ver"
ln -f "$r/boot/initrd.img-$ver" "$r/boot/zuno-initrd"
for platform in android windows; do ln -sf "../../r3/$arch/$platform.squashfs" "$out/$platform.squashfs"; done
sha256sum "$r/boot/zuno-vmlinuz" "$r/boot/zuno-initrd" > "$out/boot-files.sha256"
mksquashfs "$r" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mv "$out/root.tmp" "$out/root.squashfs"
(cd "$out" && sha256sum root.squashfs windows.squashfs android.squashfs > candidate.sha256)
echo "APP_PROFILE_MATCHED_MODULES $arch"
