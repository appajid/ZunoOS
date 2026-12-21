#!/bin/sh
set -eu
arch=$1;repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
source="$repo/build/desktop-diag7-$arch/rootfs.ext4"
[ "$arch" != amd64 ] || source="$repo/build/desktop-diag7-amd64/zunoos-m8-thinkpad-bios.img"
S=$(losetup --find --show --partscan --read-only "$source");T=$(losetup --find --show --partscan "$repo/build/m9-stage-$arch/stage.img");sp=$S;tp=$T
if [ "$arch" = amd64 ];then sp=${S}p1;tp=${T}p1;fi
s=$(mktemp -d);t=$(mktemp -d)
cleanup(){ umount "$s" "$t" 2>/dev/null || :;losetup -d "$S" "$T";rmdir "$s" "$t";};trap cleanup EXIT
mount -o ro,noload "$sp" "$s";mount "$tp" "$t"
k=$(basename "$s"/lib/modules/*)
for module in 9p autofs4;do
 for path in $(chroot "$s" modprobe --show-depends --set-version "$k" "$module" | awk '$1=="insmod"{print $2}');do cp -a "$s/$path" "$t/$path";done
done
chroot "$t" depmod -a "$k"
printf 'RESTORED_M9_FILESYSTEM_MODULES arch=%s\n' "$arch"
