#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 d="$(readlink -f build/a32pub-r2-$a)/probe-parent-r2"
 mkdir -p "$sdk/build"
 mkdir "$d" "$sdk/build/a32pub-r2-$a"
 mount --bind "$d" "$sdk/build/a32pub-r2-$a"
 mount --bind /proc "$sdk/proc"
 trap 'umount "$sdk/proc";umount "$sdk/build/a32pub-r2-$a"' EXIT
 chroot "$sdk" env LD_PRELOAD=/out-a32pub-r2/pub-fsync-fault.so /out-a32pub-r2/pub-probe "/build/a32pub-r2-$a/probe" > "evidence/a3.2-publish-r2/$a-hook-probe.log" 2>&1
 umount "$sdk/proc";umount "$sdk/build/a32pub-r2-$a";trap - EXIT
 echo PUB_NATIVE_HOOK_PROBE_PASS "$a"
done
