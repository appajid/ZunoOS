#!/bin/bash
# Build a separate unsigned engineering root from a fingerprinted RC2 R2 input.
set -euo pipefail
arch=$1
case "$arch" in
  amd64) digest=a3c421c884bb8d393d7e48325fce3971e71081e329c5c440bfaeb02d9fedc88f ;;
  arm64) digest=c5458d9ad29051378bef5d47abc157ff6eada69c5aa4b4714ae6f7c9fabf0182 ;;
  *) exit 2 ;;
esac
src=/mnt/previous/$arch/managed-alpha.squashfs
out=/alpha/$arch
mkdir "$out"
printf '%s  %s\n' "$digest" "$src" | sha256sum -c -
work=$(mktemp -d)
mount -t tmpfs -o size=2400M tmpfs "$work"
trap 'umount "$work"; rmdir "$work"' EXIT
unsquashfs -no-progress -processors 2 -d "$work/root" "$src" >/dev/null
drop=etc/systemd/system/zuno-session.service.d/zzz-rc2-display.conf
launcher=usr/lib/zunoos/start-weston
test ! -e "$work/root/$drop" && test ! -e "$work/root/$launcher"
grep -Fx 'ExecStart=/usr/bin/weston --config=/etc/xdg/weston/weston.ini --socket=wayland-0 --shell=/usr/lib/zunoos/compositor/desktop-shell.so --modules=/usr/lib/zunoos/compositor/keyboard.so' "$work/root"/etc/systemd/system/zuno-session.service.d/*.conf
install -m755 /mnt/zuno/config/desktop-display/start-weston "$work/root/$launcher"
install -m644 /mnt/zuno/config/desktop-display/compositor.conf "$work/root/$drop"
mksquashfs "$work/root" "$out/desktop-fix.squashfs" -comp gzip -Xcompression-level 1 -b 131072 -processors 2 -noappend -no-progress >/dev/null
sha256sum "$out/desktop-fix.squashfs" > "$out/root.sha256"
printf 'RC2_DESKTOP_ENGINEERING_BUILT %s\n' "$arch"
