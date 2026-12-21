#!/bin/bash
set -euo pipefail
a=$1;case "$a" in arm64|amd64);;*)exit 64;;esac
D=build/m142-r2-$a;P=$D/package-root;test ! -e "$P";mkdir -p "$P/DEBIAN" "$P/usr/lib/modules/7.3.4-zuno-m12/updates/zuno" "$P/usr/share/zunoos/integration" "$P/etc/systemd/system" "$P/etc/systemd/journald.conf.d" "$P/etc/sysctl.d"
install -m644 build/m13-gpu-r2-$a/virtio-gpu.ko "$P/usr/lib/modules/7.3.4-zuno-m12/updates/zuno/"
install -m644 build/m13-gpu-r2-$a/virtgpu-build-id "$P/usr/share/zunoos/integration/"
if [ "$a" = amd64 ];then
 install -m644 build/m13-lpc-r3-amd64/lpc_ich.ko "$P/usr/lib/modules/7.3.4-zuno-m12/updates/zuno/"
 install -m644 build/m13-lpc-r3-amd64/lpc-build-id "$P/usr/share/zunoos/integration/"
fi
mkdir -p "$P/usr/lib/zunoos"
install -m755 "$D/zuno-update" "$P/usr/lib/zunoos/zuno-update"
install -m644 config/hardware/zuno-resume-native.service "$P/etc/systemd/system/zuno-resume.service"
install -m644 config/hardware/zuno-journal-budget.conf "$P/etc/systemd/journald.conf.d/m9.conf"
install -m644 config/hardware/zuno-memory-budget.conf "$P/etc/sysctl.d/90-zuno-memory-budget.conf"
printf 'Package: zuno-platform-fixes\nVersion: 0.14.2+qa2\nArchitecture: %s\nMaintainer: ZunoOS Development\nDepends: kmod, initramfs-tools\nDescription: ZunoOS bounded QEMU native platform integration\n Development-trust virtual profile; physical hardware unqualified.\n' "$a" > "$P/DEBIAN/control"
cat > "$P/DEBIAN/postinst" <<'POST'
#!/bin/sh
set -eu
[ "${1:-}" = configure ] || exit 0
k=7.3.4-zuno-m12
test -d /lib/modules/$k
depmod -a "$k"
for m in virtio_gpu lpc_ich;do
 [ "$m" != lpc_ich ] || [ "$(dpkg --print-architecture)" = amd64 ] || continue
 grep -qx "$m" /etc/initramfs-tools/modules || printf '\n%s\n' "$m" >> /etc/initramfs-tools/modules
done
update-initramfs -u -k "$k"
test -f /boot/initrd.img-$k
rm -f /boot/zuno-initrd
ln /boot/initrd.img-$k /boot/zuno-initrd
POST
chmod 755 "$P/DEBIAN/postinst"
(cd "$P";find etc -type f | sed 's@^@/@') > "$P/DEBIAN/conffiles"
dpkg-deb --root-owner-group --build "$P" "$D/zuno-platform-fixes_0.14.2+qa2_$a.deb"
dpkg-deb --contents "$D/zuno-platform-fixes_0.14.2+qa2_$a.deb" > evidence/m14.2-r2/$a-package-contents.txt
sha256sum "$D/zuno-platform-fixes_0.14.2+qa2_$a.deb" > "$D/package.sha256"
