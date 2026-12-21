#!/bin/bash
# Temporary integration overlay for an isolated ARM64 boot of 1.3.16.
set -Eeuo pipefail
trap 'echo F5_SETUP_FAILED "$LINENO"' ERR
cd /run/fex
umask 022
test "$(uname -m)" = aarch64
test "$(getconf PAGESIZE)" = 4096
# Mirror the dedicated, non-login account normally added at image build time.
if ! getent passwd zuno-windows >/dev/null; then
    ! getent passwd 992 || exit 1
    cp /etc/passwd /run/fex/passwd
    printf 'zuno-windows:!:992:65534:Windows applications:/state/zuno-windows:/usr/sbin/nologin\n' >> /run/fex/passwd
    mount --bind /run/fex/passwd /etc/passwd
    mount -o remount,bind,ro /etc/passwd
fi
test "$(id -u zuno-windows)" = 992
test -x /usr/lib/zunoos/zuno-session-resources
test "$(cat /sys/block/vdb/serial)" = fex-windows
mount -t squashfs -o ro,nodev,nosuid /dev/vdb pack
if ! test -d /state/fex-libs; then
    test "$(cat /sys/block/vdc/serial)" = fex-root
    mount -t squashfs -o ro,nodev,nosuid /dev/vdc base
    bash media/libs.sh
    umount base
fi
(cd /state/fex-libs && sha256sum --quiet -c /state/fex-libs.sha256)
mkdir fix merged bin /run/zuno-fex
mount -t tmpfs -o size=1M,nosuid,nodev tmpfs fix
install -D -m 0555 media/wineserver64 fix/usr/lib/wine/wineserver64
mount -t overlay overlay -o ro,lowerdir=$PWD/fix:$PWD/pack:/state/fex-libs root
mount -t overlay overlay -o ro,lowerdir=$PWD/fix/usr:/usr:$PWD/pack/usr merged
mount -t tmpfs -o size=10M,nosuid,nodev tmpfs bin
install -m 0555 media/FEX media/FEXServer bin/
bash media/memory.sh setup zstd
install -d -o zuno -g root -m0711 /run/zuno-7zip-inbox
install -d -o 992 -g 65534 -m0700 /state/zuno-windows
install -m 0444 media/windows-desktop media/compact.sh /run/zuno-fex/
install -m 0644 media/fex-windows@.service /run/systemd/system/zuno-windows@.service
mkdir -p /run/systemd/system/zuno-session.service.d
printf '[Service]\nReadWritePaths=/run/zuno-7zip-inbox\n' >/run/systemd/system/zuno-session.service.d/f5.conf
for f in zuno-shell zuno-controls; do
    install -m 0555 "media/$f" "/run/zuno-fex/$f"
    mount --bind "/run/zuno-fex/$f" "/usr/lib/zunoos/$f"
    mount -o remount,bind,ro,exec "/usr/lib/zunoos/$f"
    sha256sum "/usr/lib/zunoos/$f"
done
systemctl daemon-reload
test -x root/usr/lib/wine/wine64
touch /run/zuno-fex/ready
systemctl restart zuno-controls.service
systemctl restart zuno-session.service
echo F5_SETUP_COMPLETE
