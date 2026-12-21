#!/bin/bash
set -euo pipefail
cd /mnt/zuno
E=evidence/a2.2-r7
for a in arm64 amd64;do
 d=build/a22-r7-$a
 install -m555 /var/tmp/zuno-compiler.m4-$a/out-a22-fixture-r2/probe "$d/tools/probe"
 install -m555 tests/a22/agent-v5.sh "$d/tools/agent.sh"
 chmod 644 "$d/tools/SHA256SUMS";(cd "$d/tools";sha256sum agent.sh probe > SHA256SUMS);chmod 444 "$d/tools/SHA256SUMS"
 until [ -f "$E/$a-assembly.exit" ];do sleep 2;done
 L=$(losetup --find --show --partscan "$d/diagnostic.img");r=$(mktemp -d)
 cleanup(){ if mountpoint -q "$r";then umount "$r";fi;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
 mount "${L}p3" "$r"
 cp "$d/observer-initrd.img" "$r/a22-observer-initrd";cmp "$d/observer-initrd.img" "$r/a22-observer-initrd"
 sed -i 's@initrd ($sysroot)/boot/zuno-initrd@initrd ($bootstate)/a22-observer-initrd@;/^linux /s/$/ zuno.qa=1/' "$r/grub/grub.cfg"
 sync -f "$r";cleanup;trap - EXIT
 echo 0 > "$E/$a-preflight.exit"
done
bash scripts/stop-a22-compiler-r7.sh pre-runtime
