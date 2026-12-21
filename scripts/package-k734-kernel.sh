#!/bin/bash
set -euo pipefail
label=$1;arch=arm64;[ "$label" != amd64 ]||arch=x86
sdk=/var/tmp/zuno-compiler.m4-arm64;out=/kernel734-out-$label
ver=$(cat "$sdk$out/include/config/kernel.release");[ "$ver" = 7.3.4-zuno-m12 ]
cp "build/kernel-7.3.4-$label/kernelrelease.txt" "build/kernel-7.3.4-$label/kernelrelease-before-build.txt"
printf '%s\n' "$ver" > "build/kernel-7.3.4-$label/kernelrelease.txt"
pkg=/kernel734-package-$label
[ ! -e "$sdk$pkg" ];mkdir -p "$sdk$pkg/usr/lib" "$sdk$pkg/boot" "$sdk$pkg/DEBIAN" "$sdk$pkg/usr/share/doc/zuno-kernel-qemu"
chroot "$sdk" make -C /zuno-kernel734 O="$out" ARCH="$arch" LLVM=-19 INSTALL_MOD_PATH="$pkg" INSTALL_MOD_STRIP=1 modules_install
if [ -d "$sdk$pkg/lib/modules" ];then mv "$sdk$pkg/lib/modules" "$sdk$pkg/usr/lib/";rmdir "$sdk$pkg/lib";fi
rm -f "$sdk$pkg/usr/lib/modules/$ver/build" "$sdk$pkg/usr/lib/modules/$ver/source"
image=arch/arm64/boot/Image;[ "$label" != amd64 ]||image=arch/x86/boot/bzImage
cp "$sdk$out/$image" "$sdk$pkg/boot/vmlinuz-$ver"
cp "$sdk$out/.config" "$sdk$pkg/boot/config-$ver"
cp "$sdk$out/System.map" "$sdk$pkg/boot/System.map-$ver"
cat > "$sdk$pkg/usr/share/doc/zuno-kernel-qemu/README" <<'EOF'
ZunoOS Linux 7.3.4 QEMU qualification kernel. Upstream kernel.org signed source;
config and module closure recorded in the kernel-7.3.4 build evidence. This is
a development, single-virtio x86-64/ARM64 profile, not physical certification.
Module-signing private keys are not included. Secure Boot remains unverified.
EOF
size=$(du -sk "$sdk$pkg"|cut -f1)
cat > "$sdk$pkg/DEBIAN/control" <<EOF
Package: zuno-kernel-qemu
Version: 7.3.4-1
Architecture: $label
Maintainer: ZunoOS development <build@zunoos.invalid>
Depends: initramfs-tools, kmod, linux-base
Provides: linux-image
Installed-Size: $size
Description: ZunoOS Linux 7.3.4 QEMU qualification kernel
 Native-only development kernel for disposable virtual-disk qualification.
EOF
# Initramfs generation is explicit in the audited image assembly after hook setup.
mkdir -p "build/kernel-7.3.4-$label"
dpkg-deb --root-owner-group --build "$sdk$pkg" "build/kernel-7.3.4-$label/zuno-kernel-qemu_7.3.4-1_$label.deb"
sha256sum "build/kernel-7.3.4-$label/"*.deb > "build/kernel-7.3.4-$label/package.sha256"
cp "$sdk$out/$image" "build/kernel-7.3.4-$label/vmlinuz"
cp "$sdk$out/Module.symvers" "build/kernel-7.3.4-$label/Module.symvers"
echo K734_PACKAGE_BUILT "$label"
