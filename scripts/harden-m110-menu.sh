#!/bin/sh
set -eu
out=$(readlink -f build/m10.10-candidate-arm64)
[ ! -f "$out/arm64-workflow.qcow2" ] && [ ! -f "$out/arm64-security.qcow2" ]
L=$(losetup --find --show "$out/rootfs.ext4");r=$(mktemp -d)
trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$L" "$r"
rm -f "$r/etc/systemd/system/multi-user.target.wants/zuno-hardware-menu.service"
ln -sf /dev/null "$r/etc/systemd/system/zuno-hardware-menu.service"
install -m755 tests/m10.10/agent.sh "$r/usr/lib/zunoos/m110-test-agent"
sync;umount "$r";e2fsck -fn "$L"
sha256sum "$out/rootfs.ext4" > "$out/image.sha256"
echo M110_DIAGNOSTIC_MENU_MASKED
