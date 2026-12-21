#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
workspace='/Volumes/Macintosh HD2/ZunoOS/work/m11-wine-source'
[ ! -e "$workspace" ];mkdir "$workspace";mkdir -p "$sdk/mnt/m11-wine";mount --bind "$workspace" "$sdk/mnt/m11-wine"
mkdir -p "$sdk/run/systemd/resolve";printf 'nameserver 10.0.2.3\n' > "$sdk/etc/resolv.conf"
cat > "$sdk/etc/apt/sources.list.d/m11-source.list" <<'SRC'
deb-src [check-valid-until=no signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] http://snapshot.debian.org/archive/debian/20261111T120000Z/ trixie main
SRC
chroot "$sdk" apt-get update
chroot "$sdk" apt-get install -y --no-install-recommends --no-upgrade dpkg-dev flex bison clang-19 lld-19
chroot "$sdk" sh -c 'cd /mnt/m11-wine && apt-get source --download-only wine=10.0~repack-6'
chroot "$sdk" sh -c 'cd /mnt/m11-wine && dpkg-source -x wine_10.0~repack-6.dsc'
(cd "$workspace" && sha256sum *.dsc *.tar.*) > evidence/m11/wine-debian-source-sha256.txt
printf 'M11_WINE_SOURCE_AND_BUILD_TOOLS_READY\n'
