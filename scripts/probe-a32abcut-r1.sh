#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 d="$(readlink -f build/a32abcut-r1-$a)/probe"
 mkdir "$d" "$sdk/build/a32abcut-r1-$a"
 mount --bind "$d" "$sdk/build/a32abcut-r1-$a"
 mount --bind /proc "$sdk/proc"
 mount -t tmpfs -o size=8M tmpfs "$sdk/run"
 trap 'umount "$sdk/run";umount "$sdk/proc";umount "$sdk/build/a32abcut-r1-$a"' EXIT
 chroot "$sdk" env ABCUT_PROBE=1 LD_PRELOAD=/out-a32abcut-r1/write-gate.so /out-a32abcut-r1/probe "/build/a32abcut-r1-$a" > "evidence/a3.2-abcut-r1/$a-probe.log" 2>&1
 umount "$sdk/run";umount "$sdk/proc";umount "$sdk/build/a32abcut-r1-$a";trap - EXIT
 echo ABCUT_NATIVE_GATE_PASS "$a"
done
