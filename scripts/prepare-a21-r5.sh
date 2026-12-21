#!/bin/bash
set -euo pipefail
cd /mnt/zuno
until [ -f evidence/a2.1-r3/input-clones-r5.json ];do sleep 2;done
for a in arm64 amd64;do
 d=build/a21-r5-$a
 install -m555 build/a21-r4-$a/tools/session-owner "$d/tools/owner-before"
 install -m555 tests/a2/agent.sh "$d/tools/agent.sh"
 (cd "$d/tools";sha256sum agent.sh lifetime-test session-owner session-tests owner-before pam-test.so > SHA256SUMS)
 chmod 555 "$d/tools/"*;chmod 444 "$d/tools/SHA256SUMS"
 python3 scripts/build-a21-sidecar-r4.py "$a"
 L=$(losetup --find --show --partscan "$d/case.img")
 r=$(mktemp -d);mount "${L}p3" "$r"
 cp "$d/observer-initrd.img" "$r/a21-observer-initrd"
 sed -i 's@initrd ($sysroot)/boot/zuno-initrd@initrd ($bootstate)/a21-observer-initrd@;/^linux /s/$/ zuno.qa=1/' "$r/grub/grub.cfg"
 sync -f "$r";umount "$r";rmdir "$r";losetup -d "$L"
 echo 0 > "evidence/a2.1-r3/$a-cases-ready.exit"
done
