#!/bin/sh
# Disposable stress clone only; never applied to retained master images.
set -eu
arch=$1;case "$arch" in arm64)disk=rootfs.ext4;;amd64)disk=zunoos-m8-thinkpad-bios.img;;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd);out="$repo/build/m10.4-startup-stress-$arch"
[ -f "$out/.stress-clone" ] && [ -f "$out/$disk" ] && [ ! -L "$out/$disk" ]
L=$(losetup --find --show --partscan "$out/$disk");part=$L;[ "$arch" != amd64 ] || part=${L}p1
root=$(mktemp -d);cleanup(){ mountpoint -q "$root" && umount "$root" || :;losetup -d "$L";rmdir "$root";};trap cleanup EXIT
mount "$part" "$root"
cat > "$root/usr/lib/zunoos/m104-delayed-weston-test" <<'WRAP'
#!/bin/sh
printf 'M104_TEST_ONLY_WESTON_DELAY_BEGIN\n'
sleep 20
exec /usr/bin/weston "$@"
WRAP
chmod 755 "$root/usr/lib/zunoos/m104-delayed-weston-test"
printf '[Service]\nExecStart=\nExecStart=/usr/lib/zunoos/m104-delayed-weston-test --config=/etc/xdg/weston/weston.ini --socket=wayland-0\n' > "$root/etc/systemd/system/zuno-session.service.d/m104-test-only.conf"
sync;umount "$root";e2fsck -fn "$part";cleanup;trap - EXIT
rm "$out/.stress-clone"
printf 'M104_STARTUP_STRESS_PREPARED arch=%s\n' "$arch"
