#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
src=/build-wine-m11-debian-layout
out=build/m11-wine-fix
mkdir -p "$out"
pkg=$(mktemp -d)
trap 'rm -rf "$pkg"' EXIT
mkdir -p "$pkg/DEBIAN" "$pkg/usr/lib/aarch64-linux-gnu/wine/aarch64-unix" "$pkg/usr/lib/aarch64-linux-gnu/wine/aarch64-windows" "$pkg/usr/share/doc/zuno-wine-arm64-unwind-fix"
cp "$sdk$src/dlls/ntdll/ntdll.so" "$pkg/usr/lib/aarch64-linux-gnu/wine/aarch64-unix/ntdll.so"
cp "$sdk$src/dlls/ntdll/aarch64-windows/ntdll.dll" "$pkg/usr/lib/aarch64-linux-gnu/wine/aarch64-windows/ntdll.dll"
chroot "$sdk" strip "$src/dlls/ntdll/ntdll.so" -o /tmp/m11-ntdll.so
cp "$sdk/tmp/m11-ntdll.so" "$pkg/usr/lib/aarch64-linux-gnu/wine/aarch64-unix/ntdll.so"
chroot "$sdk" llvm-strip-19 "$src/dlls/ntdll/aarch64-windows/ntdll.dll" -o /tmp/m11-ntdll.dll
cp "$sdk/tmp/m11-ntdll.dll" "$pkg/usr/lib/aarch64-linux-gnu/wine/aarch64-windows/ntdll.dll"
cat > "$pkg/DEBIAN/control" <<'CONTROL'
Package: zuno-wine-arm64-unwind-fix
Version: 10.0-2
Architecture: arm64
Maintainer: ZunoOS Development
Depends: libwine (= 10.0~repack-6)
Description: Optional Wine ARM64 upstream exception-unwind fixes
 Rebuilt Wine 10 ntdll with upstream PAC and BTI fixes, preserving branch protection.
CONTROL
cat > "$pkg/DEBIAN/preinst" <<'PRE'
#!/bin/sh
set -eu
for kind in unix windows;do
 ext=so;[ "$kind" != windows ] || ext=dll
 p=/usr/lib/aarch64-linux-gnu/wine/aarch64-$kind/ntdll.$ext
 dpkg-divert --package zuno-wine-arm64-unwind-fix --add --rename --divert "$p.debian-original" "$p"
done
PRE
cat > "$pkg/DEBIAN/postrm" <<'POST'
#!/bin/sh
set -eu
if [ "$1" = remove ] || [ "$1" = abort-install ];then
 for kind in unix windows;do
  ext=so;[ "$kind" != windows ] || ext=dll
  p=/usr/lib/aarch64-linux-gnu/wine/aarch64-$kind/ntdll.$ext
  dpkg-divert --package zuno-wine-arm64-unwind-fix --remove --rename --divert "$p.debian-original" "$p"
 done
fi
POST
chmod 755 "$pkg/DEBIAN/preinst" "$pkg/DEBIAN/postrm"
cp cache/m11/wine-arm-fix/*.patch "$pkg/usr/share/doc/zuno-wine-arm64-unwind-fix/"
cp /Volumes/'Macintosh HD2'/ZunoOS/work/m11-wine-source/wine-10.0~repack/COPYING.LIB "$pkg/usr/share/doc/zuno-wine-arm64-unwind-fix/copyright"
dpkg-deb --root-owner-group --build "$pkg" "$out/zuno-wine-arm64-unwind-fix-layout.deb"
sha256sum "$out/zuno-wine-arm64-unwind-fix-layout.deb"
