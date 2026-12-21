#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64; do
 d=build/c1-r2-$a
 l=$(losetup --find --show --partscan --read-only "$d/install-stage.img")
 t=$(mktemp -d)
 part=$l; [ "$a" != amd64 ] || part=${l}p1
 mount -o ro "$part" "$t"
 echo ARCH=$a
 du -x -m -d1 "$t" | sort -n
 cat "$t/etc/os-release" | head -4
 ls "$t/usr/lib/grub"
 du -m "$t/boot" "$t/lib/modules"
 umount "$t"; rmdir "$t"; losetup -d "$l"
done
