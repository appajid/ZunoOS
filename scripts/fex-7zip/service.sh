#!/bin/bash
# QA harness inside a disposable ARM64 guest only.
set -euo pipefail
cd /run/fex
case "$1" in
  setup)
    test "$(uname -m)" = aarch64
    test "$(getconf PAGESIZE)" = 4096
    ! getent passwd 992 || exit 1
    uname -mr
    getconf PAGESIZE
    test "$(cat /sys/block/vdb/serial)" = fex-windows
    mount -t squashfs -o ro,nodev,nosuid /dev/vdb pack
    if [ "$2" = install ]; then
        test "$(cat /sys/block/vdc/serial)" = fex-root
        test ! -e /state/fex
        mount -t squashfs -o ro,nodev,nosuid /dev/vdc base
        bash media/libs.sh
        umount base
    else
        test ! -e /dev/vdc
        (cd /state/fex-libs && sha256sum --quiet -c /state/fex-libs.sha256)
    fi
    mount -t overlay overlay -o ro,lowerdir=$PWD/pack:/state/fex-libs root
    mkdir bin merged
    mount -t overlay overlay -o ro,lowerdir=/usr:$PWD/pack/usr merged
    mount -t tmpfs -o size=10M,nosuid,nodev tmpfs bin
    cp media/FEX media/FEXServer bin/
    chmod 755 bin/*
    install -d -o 992 -g 65534 -m700 /state/fex user
    touch user/wayland-0
    mount --bind /run/zuno/wayland-0 user/wayland-0
    grep MemAvailable /proc/meminfo
    exit 0 ;;
  launch) mode=(--unit=zuno-fex-gui) ;;
  install|verify|uninstall) mode=(--pipe --wait) ;;
  *) exit 2 ;;
esac
exec systemd-run "${mode[@]}" -p WorkingDirectory=/run/fex -p PrivateNetwork=yes \
    -p NoNewPrivileges=yes -p PrivateTmp=yes -p PrivateDevices=yes \
    -p ProtectSystem=strict -p ProtectHome=yes -p MemoryMax=768M -p UMask=0077 \
    -p ReadWritePaths="/state/fex /run/fex/user" -p BindReadOnlyPaths=/run/fex/merged:/usr \
    -p InaccessiblePaths="/state/zuno-user /state/identity /state/zuno-documents" \
    /usr/bin/setpriv --reuid=992 --regid=65534 --groups=zuno-app --no-new-privs /usr/bin/env -i \
    HOME=/state/fex USER=fex PATH=/run/fex/bin:/usr/bin:/bin XDG_RUNTIME_DIR=/run/fex/user \
    WAYLAND_DISPLAY=wayland-0 FEX_ROOTFS=/run/fex/root FEX_DISABLEL2CACHE=1 FEX_DYNAMICL1CACHE=1 \
    WINEPREFIX=/state/fex/prefix WINEARCH=win64 WINEDLLOVERRIDES=mscoree,mshtml,winemenubuilder.exe=d \
    WINEDEBUG=fixme-all LANG=C.UTF-8 /bin/sh media/app.sh "$1"

