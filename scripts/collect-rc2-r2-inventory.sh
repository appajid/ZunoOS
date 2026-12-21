#!/bin/bash
set -euo pipefail
umask 077
arch=$1
case "$arch" in amd64|arm64) ;; *) exit 2 ;; esac
root="/mnt/previous/$arch/managed-alpha.squashfs"
out="/alpha/$arch"
mkdir "$out"
read -r expected _ < "/mnt/previous/$arch/expected-root.txt"
printf '%s  %s\n' "$expected" "$root" | sha256sum -c -
unsquashfs -cat "$root" var/lib/dpkg/status > "$out/dpkg-status"
unsquashfs -lls "$root" usr/share/doc | awk 'index($0,"/copyright")' > "$out/copyright-paths.txt"
unsquashfs -lls "$root" usr/share/zunoos > "$out/zunoos-asset-paths.txt"
printf '%s\n' "$expected" > "$out/root.sha256"
sync -f "$out"
echo "RC2_R2_PACKAGE_INVENTORY_READY $arch"
