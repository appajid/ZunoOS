#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 mkdir "$sdk/src-a22-fixture-r1" "$sdk/out-a22-fixture-r1"
 install -m444 tests/a22/probe.cpp "$sdk/src-a22-fixture-r1/probe.cpp"
 chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack /src-a22-fixture-r1/probe.cpp -o /out-a22-fixture-r1/probe $(pkg-config --cflags --libs dbus-1) && strip /out-a22-fixture-r1/probe'
 d=build/a22-r2-$a;mkdir "$d/tools" "$d/bundles"
 install -m555 "$sdk/out-a22-fixture-r1/probe" "$d/tools/probe";install -m555 tests/a22/agent.sh "$d/tools/agent.sh"
 (cd "$d/tools";sha256sum agent.sh probe > SHA256SUMS);chmod 444 "$d/tools/SHA256SUMS"
 python3 scripts/build-a22-observer-r2.py "$a"
 until [ -f "evidence/a2.2-r2/$a-assembly.exit" ];do sleep 2;done
 L=$(losetup --find --show --partscan "$d/diagnostic.img");r=$(mktemp -d)
 cleanup(){ if mountpoint -q "$r";then umount "$r";fi;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
 mount "${L}p3" "$r"
 cp "$d/observer-initrd.img" "$r/a22-observer-initrd";cmp "$d/observer-initrd.img" "$r/a22-observer-initrd"
 sed -i 's@initrd ($sysroot)/boot/zuno-initrd@initrd ($bootstate)/a22-observer-initrd@;/^linux /s/$/ zuno.qa=1/' "$r/grub/grub.cfg"
 sync -f "$r";cleanup;trap - EXIT
 echo 0 > "evidence/a2.2-r2/$a-diagnostics-ready.exit"
done
echo A22_DIAGNOSTICS_READY
