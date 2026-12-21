#!/bin/sh
set -eu
out=build/m11-translation-thin-layer
[ ! -e "$out" ];mkdir "$out"
image=$out/foreign-amd64.ext4
truncate -s 1536M "$image"
mkfs.ext4 -q -F -m0 -L ZUNOWINX64 "$image"
S=$(losetup --find --show --read-only --partscan build/m11-probe-amd64/zunoos-m8-thinkpad-bios.img)
D=$(losetup --find --show "$image");s=$(mktemp -d);d=$(mktemp -d)
cleanup(){ mountpoint -q "$d" && umount "$d" || :;mountpoint -q "$s" && umount "$s" || :;losetup -d "$D";losetup -d "$S";rmdir "$s" "$d";};trap cleanup EXIT
# Only a compiler loop for this newly created regular-file image, never a physical disk.
q=/sys/block/${D##*/}/queue/wbt_lat_usec;old=$(cat "$q");printf '%s %s\n' "$q" "$old" > evidence/m11/thin-layer-loop-tuning.txt;echo 0 > "$q"
mount -o ro,noload "${S}p1" "$s";mount "$D" "$d"
python3 scripts/m11-thin-layer.py "$s" "$d" evidence/m11/thin-layer-build.json
sync -f "$d";umount "$d";e2fsck -fn "$D"
