#!/bin/bash
set -euo pipefail
arch=$1
case "$arch" in amd64|arm64) ;; *) exit 2;; esac
base="/alpha/$arch"
loop=$(losetup --find --show --partscan "$base/managed-rescue.img")
directory=$(mktemp -d)
cleanup() {
    if mountpoint -q "$directory"; then umount "$directory"; fi
    losetup -d "$loop"
    rmdir "$directory"
}
trap cleanup EXIT
mount "${loop}p3" "$directory"
{ printf 'ZUNO_RESCUE_PIN_V1\n'; cat "$directory/etc/zunoos/install-source.pin"; } | \
    cmp "$base/rescue-template-pin.txt" -
test ! -e "$directory/etc/zunoos/install-source.pin.cms"
install -m644 "$base/rescue-template-pin.cms" "$directory/etc/zunoos/install-source.pin.cms"
sync -f "$directory"
echo "ALPHA_RESCUE_SEALED $arch"
