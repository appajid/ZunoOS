#!/bin/bash
# Runs only inside the isolated assembly VM, with a disposable rescue overlay.
set -euo pipefail
release=7.3.4-zuno-e530
(cd /in && sha256sum -c SHA256SUMS)
dev=/dev/vdb3
test "$(blkid -s LABEL -o value "$dev")" = C2ROOT
test "$(blockdev --getro "$dev")" = 0
workspace=$(mktemp -d)
root=$workspace/rescue
mkdir -p "$root" "$workspace/ir" "$workspace/modules"
mount "$dev" "$root"
trap 'umount "$root"' EXIT
unmkinitramfs "$root/boot/initrd.img" "$workspace/ir"
core=$workspace/ir
test ! -d "$core/main" || core=$core/main
tar -C "$workspace/modules" -xzf /in/modules.tar.gz
src=$workspace/modules/lib/modules/$release
test -d "$src/kernel"
depmod -b "$workspace/modules" "$release"
closure() {
  local target=$1
  shift
  mkdir -p "$target/lib/modules/$release"
  for name do
    modprobe -d "$workspace/modules" -S "$release" --show-depends "$name"
  done >"$workspace/closure"
  while read -r op file rest; do
    test "$op" = insmod || continue
    rel=${file#*/lib/modules/}
    install -Dm644 "$file" "$target/lib/modules/$rel"
  done <"$workspace/closure"
  for name in modules.order modules.builtin modules.builtin.modinfo; do
    test ! -f "$src/$name" || cp "$src/$name" "$target/lib/modules/$release/"
  done
  depmod -b "$target" "$release"
}
boot=(xhci_pci ehci_pci uhci_hcd usb_storage sd_mod ext4 virtio_blk virtio_pci)
closure "$core" "${boot[@]}"
mkdir -p "$core/conf"
printf '%s\n' "${boot[@]}" >>"$core/conf/modules"
for old in "$core"/lib/modules/*; do
 test "${old##*/}" = "$release" || { test -d "$old" && rm -r -- "$old"; }
done
archive=$workspace/initrd
: > "$archive"
if test -d "$workspace/ir/main"; then
 for early in "$workspace/ir"/early*; do
  test ! -d "$early" || (cd "$early" && find . -print0 | cpio --quiet -o --null -H newc) >> "$archive"
 done
fi
(cd "$core" && find . -print0 | cpio --quiet -o --null -H newc | gzip -5) >> "$archive"
# Only replace files on this disposable, validated C2ROOT overlay.
install -m644 "$archive" "$root/boot/initrd.img"
install -m644 /in/vmlinuz "$root/boot/vmlinuz"
closure "$root" "${boot[@]}" loop dm_crypt xts vfat nls_cp437 nls_ascii nls_utf8
install -m755 /src/init.sh "$root/usr/sbin/zuno-rescue-init"
# The rescue volume is intentionally read-only. Suppress initramfs repair attempts.
sed -i '/linux \/boot\/vmlinuz /s/ ro rootfstype=/ ro fastboot fsck.mode=skip rootfstype=/' "$root/boot/grub/grub.cfg"
grep 'fastboot fsck.mode=skip' "$root/boot/grub/grub.cfg"
sync
echo USB_ENGINEERING_MEDIA_BUILT
