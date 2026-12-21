#!/bin/bash
set -euo pipefail
cd /mnt/zuno
until [ -f evidence/a2.1-r4/input-clones-r6.json ];do sleep 2;done
for a in arm64 amd64;do
 d=build/a21-r6-$a
 install -m555 build/a21-r4-$a/tools/session-owner "$d/tools/owner-before"
 install -m555 tests/a2/agent.sh "$d/tools/agent.sh"
 (cd "$d/tools";sha256sum agent.sh lifetime-test session-owner session-tests owner-before pam-test.so > SHA256SUMS)
 chmod 555 "$d/tools/"*;chmod 444 "$d/tools/SHA256SUMS"
 python3 scripts/build-a21-observer-r6.py "$a"
 L=$(losetup --find --show --partscan "$d/case.img");r=$(mktemp -d)
 cleanup(){ if mountpoint -q "$r";then umount "$r";fi;losetup -d "$L";rmdir "$r"; }
 trap cleanup EXIT
 mount "${L}p3" "$r"
 cp "$d/observer-initrd.img" "$r/a21-observer-initrd";cmp "$d/observer-initrd.img" "$r/a21-observer-initrd"
 sed -i 's@initrd ($sysroot)/boot/zuno-initrd@initrd ($bootstate)/a21-observer-initrd@;/^linux /s/$/ zuno.qa=1/' "$r/grub/grub.cfg"
 grep -F 'initrd ($bootstate)/a21-observer-initrd' "$r/grub/grub.cfg" >/dev/null
 sync -f "$r";cleanup;trap - EXIT
 echo 0 > "evidence/a2.1-r4/$a-cases-ready.exit"
done
