#!/bin/sh
# Change only diagnostic tools and the volume broker in a copy of the user's USB root.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] && [ "$#" = 1 ] || exit 64
image=$(realpath "$1");repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
printf '%s  %s\n' ba9852d3a39cc3dc0d0bfd4dc6ebac4cc10da4f1b0c2f3d02362b915be0a5fab "$image" | sha256sum -c -
L=$(losetup --find --show "$image");root=$(mktemp -d)
cleanup(){ mountpoint -q "$root" && umount "$root" || :;losetup -d "$L" || :;rmdir "$root" || :;};trap cleanup EXIT
mount "$L" "$root"
install -m755 "$repo/build/m8-amd64/zuno-controls" "$root/usr/lib/zunoos/zuno-controls"
for name in collect menu save audio-test;do install -m755 "$repo/scripts/hardware-$name.sh" "$root/usr/lib/zunoos/hardware-$name";done
umount "$root";e2fsck -fn "$L";cleanup;trap - EXIT
sha256sum "$image"
printf 'LIVE_ROOT_CODE_PATCH_PASSED; physical USB not touched\n'
