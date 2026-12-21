#!/bin/bash
# Extract the small set required by the x64 Wine/Wayland 7-Zip profile.
set -euo pipefail
base=/run/fex/base
dest=/state/fex-libs
test ! -e "$dest"
mkdir "$dest"
cd "$base"
cp -a --parents bin usr/bin/dash usr/bin/sh lib lib64 usr/lib64 usr/bin/uname "$dest/"
cd usr/lib/x86_64-linux-gnu
mkdir -p "$dest/usr/lib/x86_64-linux-gnu"
for lib in ld-linux-x86-64 libc libm libdl libpthread librt libresolv libnss_files libgcc_s libstdc++ libz liblzma libzstd libbz2 libbrotlicommon libbrotlidec libcap libdbus-1 libexpat libffi libfontconfig libfreetype libpng16 libsystemd libudev libunwind libusb-1.0 libvulkan libwayland-client libwayland-egl libwayland-cursor libxkbcommon libxkbregistry libxml2 libX11 libXau libXdmcp libXext libxcb; do
    cp -a "$lib".so.* "$dest/usr/lib/x86_64-linux-gnu/"
done
cd "$dest"
du -sk .
find . -type f -print0 | sort -z | xargs -0 sha256sum > /state/fex-libs.sha256
sha256sum /state/fex-libs.sha256

