#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
for pair in arm64:arm64 amd64:x86;do
 label=${pair%:*};arch=${pair#*:};out=/kernel734-out-$label
 [ ! -e "$sdk$out" ];mkdir "$sdk$out";cp "$sdk/zuno-kernel734/config-$label-baseline" "$sdk$out/.config"
 chroot "$sdk" make -C /zuno-kernel734 O="$out" ARCH="$arch" LLVM=-19 olddefconfig
 # Prune unused loadable drivers using the retained QEMU dependency closure.
 chroot "$sdk" make -C /zuno-kernel734 O="$out" ARCH="$arch" LLVM=-19 LSMOD=/zuno-kernel734/lsmod-$label.txt localmodconfig < /dev/null
 chroot "$sdk" /zuno-kernel734/scripts/config --file "$out/.config" --set-str LOCALVERSION '-zuno-m12' --disable LOCALVERSION_AUTO --disable RUST --disable WERROR --enable DEBUG_INFO_NONE --disable DEBUG_INFO --disable DEBUG_INFO_DWARF_TOOLCHAIN_DEFAULT --disable DEBUG_INFO_DWARF4 --disable DEBUG_INFO_DWARF5 --disable DEBUG_INFO_BTF --disable DEBUG_INFO_BTF_MODULES --disable DEBUG_INFO_SPLIT --set-str SYSTEM_TRUSTED_KEYS '' --set-str SYSTEM_REVOCATION_KEYS '' --set-str MODULE_SIG_KEY 'certs/signing_key.pem'
 chroot "$sdk" /zuno-kernel734/scripts/config --file "$out/.config" --enable MODULES --enable CGROUPS --enable MEMCG --enable CGROUP_PIDS --enable CPUSETS --enable NAMESPACES --enable USER_NS --enable PID_NS --enable NET_NS --enable IPC_NS --enable UTS_NS --enable SECCOMP --enable SECCOMP_FILTER --enable DEVTMPFS --enable BINFMT_ELF --enable BINFMT_SCRIPT --enable EFI --enable EFI_STUB --enable EFI_PARTITION --enable BLK_DEV_INITRD --enable RD_GZIP --enable EXT4_USE_FOR_EXT2 --enable SQUASHFS_ZLIB --enable STACKPROTECTOR_STRONG --enable STRICT_KERNEL_RWX --enable STRICT_MODULE_RWX
 for name in DM_CRYPT DM_VERITY BLK_DEV_LOOP NLS_CODEPAGE_437 NLS_ASCII NLS_UTF8 VFAT_FS CRYPTO_XTS EXT4_FS SQUASHFS VIRTIO_BLK VIRTIO_CONSOLE VIRTIO_PCI DRM_VIRTIO_GPU NET_9P_VIRTIO 9P_FS NET_9P USB_XHCI_HCD USB_XHCI_PCI USB_HID HID_GENERIC INPUT_EVDEV HW_RANDOM_VIRTIO;do
  chroot "$sdk" /zuno-kernel734/scripts/config --file "$out/.config" --module "$name"
 done
 [ "$label" != arm64 ] || chroot "$sdk" /zuno-kernel734/scripts/config --file "$out/.config" --enable ARM64_4K_PAGES --disable ARM64_16K_PAGES --disable ARM64_64K_PAGES
 chroot "$sdk" make -C /zuno-kernel734 O="$out" ARCH="$arch" LLVM=-19 olddefconfig
 chroot "$sdk" make -s -C /zuno-kernel734 O="$out" ARCH="$arch" LLVM=-19 syncconfig
 mkdir -p "build/kernel-7.3.4-$label"
 cp "$sdk$out/.config" "build/kernel-7.3.4-$label/config"
 chroot "$sdk" make -s -C /zuno-kernel734 O="$out" ARCH="$arch" LLVM=-19 kernelrelease > "build/kernel-7.3.4-$label/kernelrelease.txt"
 [ "$(cat "build/kernel-7.3.4-$label/kernelrelease.txt")" = 7.3.4-zuno-m12 ]
 chroot "$sdk" /zuno-kernel734/scripts/diffconfig /zuno-kernel734/config-$label-baseline "$out/.config" > "build/kernel-7.3.4-$label/config-diff.txt"
done
