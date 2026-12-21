#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
version=$(chroot "$sdk" dpkg-query -W '-f=${Version}' at-spi2-core)
[ "$version" = 2.56.2-1+deb13u2 ]
out="build/m10.10-final-$arch";stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
mkdir -p "$stage/DEBIAN" "$stage/usr/libexec" "$stage/usr/share/dbus-1/accessibility-services" "$stage/usr/share/doc/zuno-atspi-registry"
cp "$sdk/usr/libexec/at-spi2-registryd" "$stage/usr/libexec/"
printf '[D-BUS Service]\nName=org.a11y.atspi.Registry\nExec=/usr/libexec/at-spi2-registryd\n' > "$stage/usr/share/dbus-1/accessibility-services/org.a11y.atspi.Registry.service"
cp "$sdk/usr/share/doc/at-spi2-core/copyright" "$stage/usr/share/doc/zuno-atspi-registry/"
sha=$(sha256sum "$stage/usr/libexec/at-spi2-registryd" | cut -d' ' -f1)
printf 'Debian at-spi2-core %s %s; retained pinned SDK. Registry binary copied unchanged.\nSHA256=%s\nNo bus launcher, GNOME settings schemas or preferences service.\n' "$version" "$arch" "$sha" > "$stage/usr/share/doc/zuno-atspi-registry/provenance"
size=$(du -sk "$stage/usr" | cut -f1)
cat > "$stage/DEBIAN/control" <<END
Package: zuno-atspi-registry
Version: $version+zuno1
Architecture: $arch
Maintainer: ZunoOS Development
Installed-Size: $size
Depends: libc6 (>= 2.41), libdbus-1-3, libglib2.0-0t64, libsystemd0, libx11-6, libxtst6, libatspi2.0-0t64
Conflicts: at-spi2-core
Replaces: at-spi2-core
Description: Minimal ZunoOS AT-SPI registry from pinned Debian binary
 Retains the standard registry without an unused second bus launcher or GNOME
 preference service. Uses ZunoOS bounded private accessibility bus.
END
chmod 755 "$stage" "$stage/DEBIAN";chown -R 0:0 "$stage"
dpkg-deb --root-owner-group --build "$stage" "$out/zuno-atspi-registry.deb"
cp "$stage/usr/share/doc/zuno-atspi-registry/provenance" "$out/registry-provenance.txt"
sha256sum "$out/zuno-atspi-registry.deb"
