#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 d=$(readlink -f build/a332-r1-$a);sdk=/var/tmp/zuno-compiler.m4-$a
 mount --bind "$d/public-policy" "$sdk/usr/lib/zunoos/a332";mount --bind "$d/bundles" "$sdk/state/inbox";mount --bind /proc "$sdk/proc";mount --bind /dev "$sdk/dev";mount --bind /sys "$sdk/sys";mount -t tmpfs -o size=32M tmpfs "$sdk/run"
 trap 'umount "$sdk/run";umount "$sdk/sys";umount "$sdk/dev";umount "$sdk/proc";umount "$sdk/state/inbox";umount "$sdk/usr/lib/zunoos/a332"' EXIT
 cp tests/a332-r1/matrix.py "$sdk/tmp/a332-matrix.py"
 chroot "$sdk" env A332_EXE=/out-a333-r1/zuno-trust-qa python3 /tmp/a332-matrix.py --native > "evidence/a3.3.3-r1/$a-regression-matrix.log" 2>&1
 cp "$sdk/run/a332-results.json" "evidence/a3.3.3-r1/$a-regression-matrix.json"
 umount "$sdk/run";umount "$sdk/sys";umount "$sdk/dev";umount "$sdk/proc";umount "$sdk/state/inbox";umount "$sdk/usr/lib/zunoos/a332";trap - EXIT
 echo A332_NATIVE_MATRIX_PASS "$a"
done
