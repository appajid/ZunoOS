#!/bin/bash
set -euo pipefail
arch=$1
base=/mnt/previous/android
if [[ $arch == arm64 ]]; then base=/mnt/previous/android-native; fi
out=/alpha/stock/$arch
mkdir -p "$out"
tmp=$(mktemp -d)
trap 'umount "$tmp"; rmdir "$tmp"' EXIT
mount -t ext4 -o ro,noload,loop "$base/$arch/system.img" "$tmp"
apk=$(find "$tmp" -name '*SystemUI.apk')
test -f "$apk"
cp "$apk" "$out/SystemUI.apk"
printf '%s\n' "${apk#"$tmp"}" > "$out/path.txt"
find "$(dirname "$apk")" -type f -printf '%f %s\n' > "$out/files.txt"
sha256sum "$out/SystemUI.apk" > "$out/apk.sha256"
echo "SYSTEMUI_PACKAGE_EXPORTED $arch"
