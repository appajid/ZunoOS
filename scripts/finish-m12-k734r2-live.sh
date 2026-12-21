#!/bin/sh
set -eu
arch=$1;out=build/m12-k734r2-stage-$arch
L=$(losetup --find --show --partscan "$out/stage.img");p=$L;[ "$arch" != amd64 ]||p=${L}p1
r=$(mktemp -d);trap 'mountpoint -q "$r" && umount "$r"||:;losetup -d "$L";rmdir "$r"' EXIT
mount "$p" "$r"
install -m755 "build/m12-bin-$arch/zuno-install" "$r/usr/lib/zunoos/zuno-install"
install -m755 tests/m12/install-fixture.sh "$r/usr/lib/zunoos/m12-install-fixture"
printf 'm12-k734r2-%s\n' "$arch" > "$r/etc/zunoos-m12-profile"
printf '%s\n' "$arch" > "$r/etc/zunoos-m12-arch"
printf '%s %s\n' "$arch" "$(cut -d' ' -f1 build/m12-k734r2-$arch/base-image.sha256)" > "$r/etc/zunoos/install-source.pin"
chmod 444 "$r/etc/zunoos/install-source.pin"
cp "$r/boot/zuno-vmlinuz" "$out/vmlinuz";cp "$r/boot/zuno-initrd" "$out/initrd.img"
sync -f "$r";umount "$r";e2fsck -fn "$p"
