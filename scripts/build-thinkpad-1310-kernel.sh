#!/bin/bash
# Cross-build a separate E530 kernel from the Android-enabled QEMU configuration.
set -euo pipefail
sdk=/var/tmp/zuno-compiler.m4-arm64
source=/zuno-kernel734
out=/kernel734-out-amd64
cfg=/in/config
echo '8a96117a410125f79b49bb0fda90044fbdb266d2fec3036fed5fc1a6fe6c3471  /in/config' | sha256sum -c
cp "$cfg" "$sdk$out/.config"
mountpoint -q "$sdk/proc" || mount -t proc proc "$sdk/proc"
in_sdk() { chroot "$sdk" "$@"; }
configure() { in_sdk "$source/scripts/config" --file "$out/.config" "$@"; }
configure --set-str LOCALVERSION '-zuno-e530'
for opt in WLAN WLAN_VENDOR_INTEL NETDEVICES PCI INPUT SOUND SND_HDA_GENERIC_LEDS; do configure -e "$opt"; done
for opt in SCSI BLK_DEV_SD ATA SATA_AHCI USB_STORAGE USB_UAS USB_EHCI_HCD USB_EHCI_PCI USB_UHCI_HCD DRM_I915 CFG80211 MAC80211 RFKILL IWLWIFI IWLDVM R8169 SND_HDA_INTEL SND_HDA_CODEC_CONEXANT THINKPAD_ACPI; do configure -m "$opt"; done
make_kernel() { in_sdk make -s -C "$source" O="$out" ARCH=x86 LLVM=-19 "$@"; }
make_kernel olddefconfig
for opt in BLK_DEV_SD SATA_AHCI USB_STORAGE USB_EHCI_PCI USB_UHCI_HCD DRM_I915 CFG80211 MAC80211 IWLWIFI IWLDVM R8169 SND_HDA_INTEL ANDROID_BINDER_IPC; do
    grep -Eq "^CONFIG_$opt=[my]$" "$sdk$out/.config" || { echo "Missing required config $opt"; exit 1; }
done
grep -E '^CONFIG_SND_HDA_(CODEC|S(MALL|CODEC)).*CONEXANT=[my]$' "$sdk$out/.config"
make_kernel -j4 bzImage modules
release=$(make_kernel kernelrelease)
test "$release" = 7.3.4-zuno-e530
make_kernel INSTALL_MOD_PATH=/tmp/zuno-e530 INSTALL_MOD_STRIP=1 modules_install
tar -C "$sdk/tmp/zuno-e530" -czf /out/modules.tar.gz lib/modules
cp "$sdk$out/arch/x86/boot/bzImage" /out/vmlinuz
cp "$sdk$out/.config" /out/config
(cd /out && sha256sum config modules.tar.gz vmlinuz >SHA256SUMS)
echo THINKPAD_KERNEL_BUILT
