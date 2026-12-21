#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 d="$(readlink -f build/a32cleanup-r1-$a)/probe-parent-r1"
 mkdir -p "$sdk/build"
 mkdir "$d" "$sdk/build/a32cleanup-r1-$a"
 mount --bind "$d" "$sdk/build/a32cleanup-r1-$a"
 mount --bind /proc "$sdk/proc"
 trap 'umount "$sdk/proc";umount "$sdk/build/a32cleanup-r1-$a"' EXIT
 chroot "$sdk" env LD_PRELOAD=/out-a32cleanup-r1/cleanup-fsync-fault.so /out-a32cleanup-r1/cleanup-probe "/build/a32cleanup-r1-$a/probe" > "evidence/a3.2-cleanup-r1/$a-hook-probe.log" 2>&1
 umount "$sdk/proc";umount "$sdk/build/a32cleanup-r1-$a";trap - EXIT
 echo CLEANUP_NATIVE_HOOK_PROBE_PASS "$a"
done
