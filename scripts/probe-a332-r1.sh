#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 d=$(readlink -f build/a332-r1-$a);sdk=/var/tmp/zuno-compiler.m4-$a
 mkdir "$d/public-policy"
 cp build/a332-public-r2/* "$d/public-policy/"
 cat > "$d/public-policy/rauc.conf" <<EOF
[system]
compatible=zunoos-a332-$a-beta-update
bootloader=grub
grubenv=/boot-state/grub/grubenv
mountprefix=/run/rauc
data-directory=/state/rauc
bundle-formats=verity
min-bundle-version=1.0.0
[keyring]
path=/usr/lib/zunoos/a332/fresh-keyring.pem
check-purpose=codesign
check-crl=true
allow-partial-chain=false
use-bundle-signing-time=false
[slot.rootfs.0]
device=/dev/disk/by-partlabel/ZUNO_ROOT_A
type=raw
bootname=A
[slot.rootfs.1]
device=/dev/disk/by-partlabel/ZUNO_ROOT_B
type=raw
bootname=B
EOF
 mkdir -p "$sdk/usr/lib/zunoos/a332" "$sdk/state/inbox" "$sdk/sys" "$sdk/dev"
 mount --bind "$d/public-policy" "$sdk/usr/lib/zunoos/a332"
 mount --bind "$d/bundles" "$sdk/state/inbox"
 mount --bind /proc "$sdk/proc";mount --bind /dev "$sdk/dev";mount --bind /sys "$sdk/sys";mount -t tmpfs -o size=32M tmpfs "$sdk/run"
 trap 'umount "$sdk/run";umount "$sdk/sys";umount "$sdk/dev";umount "$sdk/proc";umount "$sdk/state/inbox";umount "$sdk/usr/lib/zunoos/a332"' EXIT
 chroot "$sdk" /out-a332-r2/zuno-trust-qa index good > "evidence/a3.3.2-r1/$a-index-preflight.log" 2>&1
 chroot "$sdk" /usr/bin/rauc -c /usr/lib/zunoos/a332/rauc.conf info --output-format=json-2 /state/inbox/bundles/good.raucb > "evidence/a3.3.2-r1/$a-rauc-info.json" 2> "evidence/a3.3.2-r1/$a-rauc-info.log"
 chroot "$sdk" /out-a332-r2/zuno-trust-qa bundle good > "evidence/a3.3.2-r1/$a-bundle-preflight.log" 2>&1
 umount "$sdk/run";umount "$sdk/sys";umount "$sdk/dev";umount "$sdk/proc";umount "$sdk/state/inbox";umount "$sdk/usr/lib/zunoos/a332";trap - EXIT
 echo A332_PREFLIGHT_PASS "$a"
done
