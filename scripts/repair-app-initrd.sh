#!/bin/bash
set -euo pipefail
arch=$1
base=/alpha/r5/$arch
out=/alpha/r6/$arch
ver=7.3.4-zuno-m12
mkdir -p "$out"
work=$(mktemp -d)
mount -t tmpfs -o size=1500M tmpfs "$work"
trap 'umount -R "$work"; rmdir "$work"' EXIT
mkdir "$work"/{lower,merged,upper,owork,ir}
mount -o loop,ro "$base/root.squashfs" "$work/lower"
mount -t overlay overlay -o "lowerdir=$work/lower,upperdir=$work/upper,workdir=$work/owork" "$work/merged"
r=$work/merged
ir=$work/ir
unmkinitramfs "$r/boot/zuno-initrd" "$ir"
core=$ir; if test -d "$ir/main"; then core=$ir/main; fi
modroot="$r/usr/lib/modules/$ver"
imod=$(find "$core" -type d -name "$ver" -print -quit)
test -d "$imod"
# Some early modules may have been builtin in the previous configuration.
# Resolve against the COMPLETE rebuilt module tree before indexing the initramfs.
{
    find "$imod" -type f -name '*.ko*' -printf '%f\n' | sed 's/\.ko.*//'
    printf '%s\n' virtio_pci virtio_blk virtio_console squashfs ext4 dm_crypt dm_mod xts 9pnet_virtio 9p
} | sort -u > "$work/names"
while read -r name; do
    modprobe --show-depends -d "$r" -S "$ver" "$name"
done < "$work/names" > "$out/module-closure.txt"
while read -r op path ignored; do
    test "$op" = insmod || continue
    rel=${path#*/modules/"$ver"/}
    if ! test -f "$modroot/$rel"; then echo "Missing dependency: $rel" >&2; exit 1; fi
    install -D -m644 "$modroot/$rel" "$imod/$rel"
done < "$out/module-closure.txt"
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
mksquashfs "$r" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mv "$out/root.tmp" "$out/root.squashfs"
(cd "$out" && sha256sum root.squashfs windows.squashfs android.squashfs > candidate.tmp && mv candidate.tmp candidate.sha256)
echo "APP_PROFILE_EARLY_BOOT_BUILT $arch"
