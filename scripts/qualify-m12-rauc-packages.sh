#!/bin/bash
set -euo pipefail
# The original package builds completed both ABIs, but its wrapper hit a trailing
# shell parse/read error after an in-flight edit. Preserve that nonzero result;
# independently qualify the completed packages and actual source test binaries.
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a;src=$sdk/src-rauc-m12-status-r2
 p=build/m12-rauc-$a/rauc_1.13-3+deb13u1+zuno1_$a.deb
 sha256sum -c build/m12-rauc-$a/package.sha256
 [ "$(dpkg-deb -f "$p" Version)" = 1.13-3+deb13u1+zuno1 ]
 [ "$(dpkg-deb -f "$p" Architecture)" = "$a" ]
 d=$(mktemp -d);dpkg-deb -x "$p" "$d"
 cmp "$d/usr/bin/rauc" "$src/debian/rauc/usr/bin/rauc"
 rm -rf "$d"
 chroot "$sdk" /src-rauc-m12-status-r2/m12-parser-test
 sha256sum "$p" "$src/src/dm.c" "$src/debian/rauc/usr/bin/rauc"
 echo M12_RAUC_COMPLETED_PACKAGE_QUALIFIED "$a"
done
