#!/bin/sh
set -eu
[ "$(cat evidence/m11/arm64-final-preparation.exit)" = 0 ]
[ "$(cat evidence/m11/wine-4k-package.exit)" = 0 ]
! find build/m11-final-arm64 -maxdepth 1 -name '*.qcow2' -print | grep -q .
L=$(losetup --find --show build/m11-final-arm64/rootfs.ext4);r=$(mktemp -d)
trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$L" "$r"
cp build/m11-wine-fix/zuno-wine-arm64-unwind-fix-4k.deb "$r/tmp/m11-wine-4k.deb"
chroot "$r" dpkg -i /tmp/m11-wine-4k.deb
rm "$r/tmp/m11-wine-4k.deb"
chroot "$r" dpkg --audit
python3 -c 'import sys,struct;from pathlib import Path;b=Path(sys.argv[1]).read_bytes();h=struct.unpack_from("<16sHHIQQQIHHHHHH",b);ph=[struct.unpack_from("<IIQQQQQQ",b,h[5]+i*h[9]) for i in range(h[10])];assert all(x[7]<=4096 for x in ph if x[0]==1)' "$r/usr/lib/aarch64-linux-gnu/wine/aarch64-unix/ntdll.so"
chroot "$r" /sbin/ldconfig -X;chroot "$r" /usr/lib/systemd/systemd-update-done
sync -f "$r";umount "$r";e2fsck -fn "$L"
