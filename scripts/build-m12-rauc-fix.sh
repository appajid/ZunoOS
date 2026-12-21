#!/bin/bash
set -euo pipefail
for a in arm64 amd64;do
 dep=evidence/m12/rauc-$a-build-deps.exit;[ "$a" != amd64 ]||dep=evidence/m12/rauc-amd64-build-deps-r2.exit
 until [ -f "$dep" ];do sleep 2;done
 [ "$(cat "$dep")" = 0 ]
 sdk=/var/tmp/zuno-compiler.m4-$a
 src=$sdk/src-rauc-m12-status-r2;[ ! -e "$src" ]
 cp -a /var/tmp/zuno-compiler.m4-arm64/tmp/rauc-1.13 "$src"
 for p in updates/rauc-kernel-status/*.patch;do cp "$p" "$src/$(basename "$p")"; chroot "$sdk" sh -c 'cd /src-rauc-m12-status-r2 && patch --fuzz=0 -p1' < "$p";done
 # Preserve Debian hardening and existing feature/dependency policy; test the
 # source parser separately and exercise real signed updates in each new guest.
 { printf 'rauc (1.13-3+deb13u1+zuno1) trixie; urgency=medium\n\n  * Backport upstream dm-verity status compatibility for Linux 6.19 and later.\n\n -- ZunoOS development <build@zunoos.invalid>  Mon, 16 Nov 2026 00:00:00 +0530\n\n';cat "$src/debian/changelog"; } > "$src/debian/changelog.new"
 mv "$src/debian/changelog.new" "$src/debian/changelog"
 cp updates/rauc-kernel-status/parser-test.c "$src/m12-parser-test.c"
 chroot "$sdk" sh -c 'cd /src-rauc-m12-status-r2 && cc -O2 -Wall -Wextra -Iinclude $(pkg-config --cflags gio-2.0) m12-parser-test.c $(pkg-config --libs gio-2.0) -o m12-parser-test && ./m12-parser-test && DEB_BUILD_OPTIONS="nocheck parallel=2" dpkg-buildpackage -b -uc -us -Pnocheck'
 mkdir -p "build/m12-rauc-$a"
 cp "$sdk"/rauc_1.13-3+deb13u1+zuno1_"$a".deb "build/m12-rauc-$a/"
 sha256sum "build/m12-rauc-$a/"*.deb > "build/m12-rauc-$a/package.sha256"
 echo 0 > "evidence/m12/rauc-$a-build.exit"
 echo M12_RAUC_STATUS_BACKPORT_BUILT "$a"
done
