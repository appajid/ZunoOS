#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 d="$(readlink -f build/a32-r2-$a)/publication-probe"
 mkdir "$d" "$sdk/a32-hd2-probe"
 mount --bind "$d" "$sdk/a32-hd2-probe"
 trap 'umount "$sdk/a32-hd2-probe"' EXIT
 chroot "$sdk" /usr/bin/env TMPDIR=/a32-hd2-probe sh -c 'cd /src-a32-r2/installer && cargo test --locked --offline publication_tests' > "evidence/a3.2-r2/$a-hd2-publication-probe.log" 2>&1
 umount "$sdk/a32-hd2-probe";trap - EXIT
 echo A32_HD2_PUBLICATION_PROBE_PASS "$a"
done
