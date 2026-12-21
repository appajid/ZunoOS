#!/bin/bash
set -euo pipefail
umask 077
arch=$1
case "$arch" in amd64|arm64) ;; *) exit 2;; esac
out="/alpha/$arch"
root="/mnt/previous/$arch/managed-alpha.squashfs"
test ! -e "$out/rescue-work.img"
truncate -s 8G "$out/rescue-work.img"
mkfs.ext4 -q -F -m0 -L ZUNOWORK "$out/rescue-work.img"
unsquashfs -cat "$root" var/lib/dpkg/status > "$out/dpkg-status"
unsquashfs -lls "$root" usr/share/doc | awk 'index($0,"/copyright")' > "$out/copyright-paths.txt"
unsquashfs -lls "$root" usr/share/zunoos > "$out/zunoos-asset-paths.txt"
sync -f "$out"
echo "ALPHA_PACKAGE_QA_PREPARED $arch"
