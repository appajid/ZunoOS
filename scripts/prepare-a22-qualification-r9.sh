#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 for n in dev proc sys;do mountpoint -q "$sdk/$n" || mount --bind /$n "$sdk/$n";done
 mkdir "$sdk/src-a22-fixture-r5" "$sdk/out-a22-fixture-r5"
 install -m444 tests/a22/probe-v5.cpp "$sdk/src-a22-fixture-r5/probe.cpp"
 chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack /src-a22-fixture-r5/probe.cpp -o /out-a22-fixture-r5/probe $(pkg-config --cflags --libs dbus-1) && strip /out-a22-fixture-r5/probe'
 d=build/a22-r8-$a
 install -m555 "$sdk/out-a22-fixture-r5/probe" "$d/tools-v9/probe"
 install -m555 tests/a22/agent-v8.sh "$d/tools-v9/agent.sh"
 chmod 644 "$d/tools-v9/SHA256SUMS";(cd "$d/tools-v9";sha256sum agent.sh probe > SHA256SUMS);chmod 444 "$d/tools-v9/SHA256SUMS"
 cp "$sdk/src-a22-fixture-r5/probe.cpp" evidence/a2.2-r9/$a-probe-source.cpp
 sha256sum "$sdk/out-a22-fixture-r5/probe" > evidence/a2.2-r9/$a-probe-binary.sha256
 L=$(losetup --find --show --partscan "$d/diagnostic-r2.img");r=$(mktemp -d)
 cleanup(){ if mountpoint -q "$r";then umount "$r";fi;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
 mount "${L}p3" "$r"
 cp "$d/observer-initrd.img" "$r/a22-observer-initrd";cmp "$d/observer-initrd.img" "$r/a22-observer-initrd"
 sed -i 's@initrd ($sysroot)/boot/zuno-initrd@initrd ($bootstate)/a22-observer-initrd@;/^linux /s/$/ zuno.qa=1/' "$r/grub/grub.cfg"
 sync -f "$r";cleanup;trap - EXIT
 echo 0 > evidence/a2.2-r9/$a-tools-ready.exit
done
bash scripts/stop-a22-compiler-r9.sh pre-runtime
