#!/bin/bash
set -euo pipefail
cd /mnt/zuno
E=evidence/a2.2-r4
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 mkdir "$sdk/src-a22-fixture-r2" "$sdk/out-a22-fixture-r2"
 install -m444 tests/a22/probe-v2.cpp "$sdk/src-a22-fixture-r2/probe.cpp"
 chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack /src-a22-fixture-r2/probe.cpp -o /out-a22-fixture-r2/probe $(pkg-config --cflags --libs dbus-1) && strip /out-a22-fixture-r2/probe'
 d=build/a22-r4-$a
 install -m555 "$sdk/out-a22-fixture-r2/probe" "$d/tools/probe"
 install -m555 tests/a22/agent-v3.sh "$d/tools/agent.sh"
 chmod 644 "$d/tools/SHA256SUMS";(cd "$d/tools";sha256sum agent.sh probe > SHA256SUMS);chmod 444 "$d/tools/SHA256SUMS"
 until [ -f "$E/$a-assembly.exit" ];do sleep 2;done
 L=$(losetup --find --show --partscan "$d/diagnostic.img");r=$(mktemp -d)
 cleanup(){ if mountpoint -q "$r";then umount "$r";fi;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
 mount "${L}p3" "$r"
 cp "$d/observer-initrd.img" "$r/a22-observer-initrd";cmp "$d/observer-initrd.img" "$r/a22-observer-initrd"
 sed -i 's@initrd ($sysroot)/boot/zuno-initrd@initrd ($bootstate)/a22-observer-initrd@;/^linux /s/$/ zuno.qa=1/' "$r/grub/grub.cfg"
 sync -f "$r";cleanup;trap - EXIT
 python3 scripts/audit-a22-root-r3.py "$a" > "$E/$a-root-audit.log" 2>&1
 echo 0 > "$E/$a-preflight.exit"
done
bash scripts/stop-a22-compiler-r3.sh pre-runtime
